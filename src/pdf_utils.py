"""~/AbyssAI/src/pdf_utils.py — extract PDF text, overlapping chunks + confidential information sources."""
from pathlib import Path
from typing import List, Dict, Any
from src.config import CHUNK_SIZE, CHUNK_STRIDE


def pdf_to_text(path: Path) -> str:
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