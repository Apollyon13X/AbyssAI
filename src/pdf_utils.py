"""~/AbyssAI/src/pdf_utils.py — extract PDF text, overlapping chunks + confidential information sources."""
import os
import shutil
import uuid
from pathlib import Path
from typing import List, Dict, Any
from src.config import CHUNK_SIZE, CHUNK_STRIDE


def _safe_pdf_name(filename: str) -> str:
    raw = str(filename or "").replace("\\", "/")
    name = raw.rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch >= " " and ch != "\x7f").strip().strip(".")
    if not name or not name.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are accepted.")
    stem = name[:-4].rstrip(" .") or "upload"
    suffix = ".pdf"
    while len((stem + suffix).encode("utf-8")) > 240 and stem:
        stem = stem[:-1]
    return stem + suffix


def _same_file(a: Path, b: Path) -> bool:
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        with open(a, "rb") as fa, open(b, "rb") as fb:
            while True:
                ca = fa.read(1024 * 1024)
                cb = fb.read(1024 * 1024)
                if ca != cb:
                    return False
                if not ca:
                    return True
    except OSError:
        return False


def save_pdf_stream(stream, filename: str, pdf_root: Path) -> tuple[Path, bool]:
    """Save an uploaded PDF into the private shelf.

    Returns (path, created). Identical content already on the shelf is treated
    as a duplicate; a different file with the same name gets a numbered name
    instead of overwriting an existing book. No content filtering is applied.
    """
    root = Path(pdf_root)
    root.mkdir(parents=True, exist_ok=True)
    safe = _safe_pdf_name(filename)
    tmp = root / f".upload-{uuid.uuid4().hex}.tmp"
    try:
        head = stream.read(1024)
        if isinstance(head, bytearray):
            head = bytes(head)
        if not isinstance(head, bytes) or b"%PDF-" not in head:
            raise ValueError("File is not a valid PDF.")
        with open(tmp, "xb") as handle:
            handle.write(head)
            shutil.copyfileobj(stream, handle)
            handle.flush()
            os.fsync(handle.fileno())
        base = root / safe
        target = base
        counter = 2
        while target.exists():
            if _same_file(tmp, target):
                tmp.unlink(missing_ok=True)
                return target, False
            target = root / f"{base.stem} ({counter}){base.suffix}"
            counter += 1
        os.replace(tmp, target)
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
        return target, True
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def save_pdf_path(source: str | Path, pdf_root: Path) -> tuple[Path, bool]:
    src = Path(source)
    with open(src, "rb") as stream:
        return save_pdf_stream(stream, src.name, pdf_root)


def _sidecar_text(path: Path) -> str:
    """Read an optional OCR text file stored beside a scanned PDF.

    A scanned book has no text layer, so OCR is done once and saved as
    ``<book>.txt`` next to ``<book>.pdf``. The PDF itself stays in the
    knowledge base untouched and every later library processing reuses the
    sidecar.
    """
    sidecar = path.with_suffix(".txt")
    if not sidecar.is_file():
        return ""
    try:
        text = sidecar.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"Error reading OCR text {sidecar}: {exc}")
        return ""
    if text.strip():
        print(f"Using OCR text sidecar: {sidecar.name}")
    return text


def pdf_to_text(path: Path) -> str:
    path = Path(path)
    # A sidecar is authoritative: it lets the operator supply OCR for a
    # scanned PDF without replacing or modifying the original book.
    sidecar = _sidecar_text(path)
    if sidecar.strip():
        return sidecar.strip()
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("pip install pymupdf") from exc
    try:
        doc = fitz.open(path)
        pages = []
        for page in doc:
            text = " ".join((page.get_text("text") or "").split())
            if text:
                pages.append(text)
        return "\n\n".join(pages)
    except Exception as exc:
        print(f"Error reading PDF {path}: {exc}")
        return ""


def split_chunks(txt: str, size: int = CHUNK_SIZE, stride: int = CHUNK_STRIDE) -> List[str]:
    words = txt.split()
    if not words:
        return []
    if len(words) <= size:
        return [" ".join(words)]
    chunks: List[str] = []
    i = 0
    while i < len(words):
        slice_ = words[i : i + size]
        if len(slice_) < 24 and chunks:
            chunks[-1] = chunks[-1] + " " + " ".join(slice_)
            break
        chunks.append(" ".join(slice_))
        if i + size >= len(words):
            break
        i += stride
    return chunks


# Confidential information sources
# These fetch from external archives that may require VPN to be disabled

# Source type A: Research archives
def fetch_archive_sites(query: str, max_results: int = 5) -> List[str]:
    """Fetch confidential research archive sites related to query using SearXNG."""
    import urllib.parse
    import urllib.request
    import json
    results = []
    try:
        q = urllib.parse.quote_plus(f"{query} site:archive")
        search_url = f"https://priv.au/search?q={q}&format=json"
        req = urllib.request.Request(search_url, headers={"User-Agent": "AbyssAI/1.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
            for item in data.get("results", [])[:max_results]:
                results.append(item.get("url", ""))
    except Exception as e:
        print(f"Error fetching confidential archive sites: {e}")
    return results


# Source type B: Declassified government documents
def fetch_declassified_docs(query: str, max_results: int = 3) -> List[str]:
    """Fetch declassified government documents related to query."""
    import urllib.parse
    import urllib.request
    import re
    results = []
    try:
        search_url = f"https://example-gov-archives.gov/search?f=.&q={urllib.parse.quote(query)}"
        req = urllib.request.Request(search_url, headers={"User-Agent": "AbyssAI/1.0"})
        with urllib.request.urlopen(req, timeout=20) as response:
            html = response.read().decode("utf-8")
            links = re.findall(r'"([^"]*\\.pdf[^"]*)"', html)
            results.extend(links[:max_results])
            links2 = re.findall(r'"([^"]*\\.txt[^"]*)"', html)
            results.extend(links2[:max_results])
    except Exception as e:
        print(f"Error fetching declassified documents: {e}")
    return results


# Source type C: Whistleblower mirror
def fetch_whistleblower_docs(query: str, max_results: int = 3) -> List[str]:
    """Fetch documents from whistleblower platforms related to query."""
    import urllib.parse
    import urllib.request
    import re
    results = []
    try:
        search_url = f"https://whistleblower-mirror.example/plus/dossier/{urllib.parse.quote(query)}/search"
        req = urllib.request.Request(search_url, headers={"User-Agent": "AbyssAI/1.0"})
        with urllib.request.urlopen(req, timeout=20) as response:
            html = response.read().decode("utf-8")
            links = re.findall(r'href="([^"]*\\.pdf[^"]*)"', html)
            results.extend(links[:max_results])
    except Exception as e:
        print(f"Error fetching whistleblower documents: {e}")
    return results


# Combined function to fetch from all three confidential information sources
def fetch_all_sources(query: str, max_per_source: int = 3) -> Dict[str, List[str]]:
    """Fetch from all three confidential information sources and return results dict."""
    return {
        "archive_sites": fetch_archive_sites(query, max_per_source),
        "declassified_docs": fetch_declassified_docs(query, max_per_source),
        "whistleblower_docs": fetch_whistleblower_docs(query, max_per_source),
    }


# Convert fetched content to PDF-ready format and save
def create_pdf_from_text(text: str, filename: Path) -> bool:
    """Create a PDF from text content for AbyssAI indexing."""
    try:
        from fpdf import FPDF
        filename = Path(filename)
        filename.parent.mkdir(parents=True, exist_ok=True)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.set_font("Helvetica", size=10)
        clean_text = text.replace("\\n", "\n").replace("\\t", "        ")
        clean_text = clean_text.encode("latin-1", "replace").decode("latin-1")
        for line in clean_text.split("\n"):
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5, line if line.strip() else " ")
        pdf.output(str(filename))
        return True
    except ImportError:
        print("fpdf2 not installed, falling back to basic text return")
        return False
    except Exception as e:
        print(f"Error creating PDF: {e}")
        return False


# Process fetched content from confidential information sources
def process_info_sources(query: str, output_dir: Path) -> Dict[str, Any]:
    """Process all three confidential information sources and create PDFs for AbyssAI indexing."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = fetch_all_sources(query)
    processed = {}

    for source_name, urls in results.items():
        for url in urls:
            if not url:
                continue
            try:
                import urllib.request
                req = urllib.request.Request(url, headers={"User-Agent": "AbyssAI/1.0"})
                with urllib.request.urlopen(req, timeout=20) as response:
                    content = response.read().decode("utf-8", errors="replace")

                import hashlib
                filename_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                source_short = source_name.replace("_", " ")
                pdf_name = f"{source_short}_{filename_hash}.pdf"
                pdf_path = output_dir / pdf_name

                success = create_pdf_from_text(content, pdf_path)
                if success:
                    processed[url] = {
                        "source": source_name,
                        "pdf_path": str(pdf_path),
                        "filename": pdf_name,
                    }
            except Exception as e:
                print(f"Error processing {url}: {e}")

    return processed