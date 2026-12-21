"""Filesystem health checks, including the read-only snapshot-boot case."""
from __future__ import annotations

import errno
import os
import tempfile
from pathlib import Path


def _is_read_only_mount(path: Path) -> bool:
    try:
        return bool(os.statvfs(path).f_flag & os.ST_RDONLY)
    except OSError:
        return False


def check_path(path: str | Path, probe: bool = False) -> dict:
    """Describe whether a path is on a read-only mount and can be written."""
    target = Path(path)
    result = {
        "path": str(target),
        "exists": target.exists(),
        "read_only": False,
        "writable": False,
        "error": "",
    }
    if not result["exists"]:
        result["error"] = "path does not exist"
        return result

    result["read_only"] = _is_read_only_mount(target)
    if result["read_only"]:
        result["error"] = "filesystem is mounted read-only"
        return result

    if probe:
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".abyss_write_probe_", dir=str(target))
            os.close(fd)
            result["writable"] = True
        except OSError as exc:
            result["error"] = str(exc)
            if exc.errno == errno.EROFS:
                result["read_only"] = True
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
    else:
        result["writable"] = os.access(target, os.W_OK)

    return result


def read_only_guidance() -> str:
    return (
        "Storage is read-only. This usually means the machine booted a btrfs "
        "snapshot instead of the writable @ subvolume. Indexing and research "
        "saves will fail. Reboot into the normal @ boot entry "
        "(rootflags=subvol=@), or run 'sudo snapper rollback <N>' and reboot. "
        "See README: Read-only boot recovery."
    )


def storage_status(app_root: str | Path, index_path: str | Path, pdf_root: str | Path) -> dict:
    """Check the app root, index directory, and PDF root for writability."""
    app = check_path(app_root, probe=True)
    index_dir = check_path(Path(index_path).parent, probe=True)
    pdfs = check_path(pdf_root, probe=False)

    read_only = bool(app["read_only"] or index_dir["read_only"] or pdfs["read_only"])
    writable = bool(app["writable"] and index_dir["writable"])
    warnings: list[str] = []

    if read_only:
        warnings.append(read_only_guidance())
    elif not writable:
        warnings.append(
            "The application directory is not writable; indexing and research "
            "saves will fail. Check ownership and permissions."
        )
    if not pdfs["exists"]:
        warnings.append(f"PDF library directory does not exist: {pdfs['path']}")

    return {
        "read_only": read_only,
        "writable": writable,
        "warning": " ".join(warnings),
        "paths": {"app_root": app, "index_dir": index_dir, "pdf_root": pdfs},
    }
