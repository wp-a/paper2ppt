"""Source acquisition, page-indexed extraction and explicit figure provenance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

MAX_DOWNLOAD = 80 * 1024 * 1024


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_pdf(value: str, destination: Path) -> Path:
    local = Path(value).expanduser()
    if local.is_file():
        if local.suffix.lower() != ".pdf":
            raise ValueError("论文和补充材料目前需要 PDF 文件")
        return local.resolve()
    identifier = value.strip()
    if re.fullmatch(r"(?:arXiv:)?\d{4}\.\d{4,5}(?:v\d+)?", identifier, re.I):
        identifier = "https://arxiv.org/pdf/" + re.sub("(?i)^arxiv:", "", identifier)
    elif identifier.startswith("10."):
        identifier = "https://doi.org/" + identifier
    parsed = urlparse(identifier)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise ValueError("找不到论文。请选择本地 PDF，或输入 DOI、arXiv 标识、论文网页或 PDF 地址")
    if parsed.hostname in {"arxiv.org", "www.arxiv.org"} and parsed.path.startswith("/abs/"):
        identifier = identifier.replace("/abs/", "/pdf/", 1)
    request = Request(identifier, headers={"User-Agent": "Paper2PPT/0.2 (+https://github.com/wp-a/paper2ppt)"})
    with urlopen(request, timeout=60) as response:
        final_url = response.url
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("文件超过 80 MB，请下载后从本地选择")
    if not data.startswith(b"%PDF-"):
        html = data.decode("utf-8", errors="replace")
        from html.parser import HTMLParser
        class PDFMetadata(HTMLParser):
            def __init__(self):
                super().__init__()
                self.urls = []
            def handle_starttag(self, tag, attrs):
                values = dict(attrs)
                if tag == "meta" and (values.get("name") or "").lower() == "citation_pdf_url" and values.get("content"):
                    self.urls.append(values["content"])
        metadata = PDFMetadata()
        metadata.feed(html)
        candidates = metadata.urls
        if candidates:
            from urllib.parse import urljoin
            target = urljoin(final_url, candidates[0])
            if target != identifier and urlparse(target).scheme in {"http", "https"}:
                with urlopen(Request(target, headers={"User-Agent": "Paper2PPT/0.2"}), timeout=60) as response:
                    data = response.read(MAX_DOWNLOAD + 1)
        if not data.startswith(b"%PDF-") or len(data) > MAX_DOWNLOAD:
            raise ValueError("该页面没有可直接读取的开放 PDF。请提供本地 PDF 或开放全文地址，不会绕过登录和付费限制")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination.resolve()


def extract_documents(paths: list[Path], directory: Path) -> dict:
    import pymupdf
    pages, documents = [], []
    for index, path in enumerate(paths):
        doc_id = "paper" if index == 0 else f"supplement-{index}"
        raw = path.read_bytes()
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            metadata = {key: value for key, value in (doc.metadata or {}).items() if value}
            documents.append({"id": doc_id, "file_name": path.name, "sha256": hashlib.sha256(raw).hexdigest(), "page_count": len(doc), "metadata": metadata})
            for n, page in enumerate(doc, 1):
                text = page.get_text("text")
                pages.append({"page": len(pages) + 1, "document": doc_id, "document_page": n, "text": text, "links": [link["uri"] for link in page.get_links() if link.get("uri")]})
    if not any(page["text"].strip() for page in pages):
        raise ValueError("PDF 没有可提取文字，请先提供 OCR 后的 PDF。当前程序不把扫描件当作已读取全文")
    result = {"schema_version": 1, "source": documents[0], "documents": documents, "pages": pages, "empty_text_pages": [p["page"] for p in pages if not p["text"].strip()]}
    write_json(directory / "source_index.json", result)
    return result


def inspect_reference(path: Path, directory: Path) -> dict:
    """Return reference structure separately from paper evidence. No factual reuse."""
    from PIL import Image
    result = {"file_name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "pages": [], "images": []}
    directory.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(path) as doc:
            count = min(len(doc), 8)
            indices = sorted({round(i * (len(doc) - 1) / max(1, count - 1)) for i in range(count)})
            for index in indices:
                target = directory / f"reference-{index + 1}.png"
                doc[index].get_pixmap(matrix=pymupdf.Matrix(.7, .7)).save(target)
                result["pages"].append(doc[index].get_text()[:2000])
                result["images"].append(str(target))
    elif path.suffix.lower() == ".pptx":
        from pptx import Presentation
        presentation = Presentation(path)
        for slide in list(presentation.slides)[:16]:
            result["pages"].append("\n".join(s.text for s in slide.shapes if s.has_text_frame)[:2500])
        result["note"] = "Extracted text order only. For visual matching also provide screenshots or a PDF export."
    elif path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
        target = directory / "reference.png"
        with Image.open(path) as image:
            image.thumbnail((1500, 1500))
            image.convert("RGB").save(target)
        result["images"].append(str(target))
    else:
        raise ValueError("参考文件支持 PDF、PPTX、PNG、JPEG、WebP")
    return result


def extract_assets(plan: dict, documents: dict[str, Path], output: Path) -> list[dict]:
    import pymupdf
    records = []
    for index, slide in enumerate(plan["slides"], 1):
        figure = slide.get("figure")
        if not figure:
            continue
        doc_id = figure.get("document", "paper")
        page_no = figure["page"]
        with pymupdf.open(documents[doc_id]) as doc:
            page = doc[page_no - 1]
            region = figure.get("crop", [0, 0, 1, 1])
            x0, y0, x1, y1 = region
            if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                raise ValueError(f"第 {index} 页图片裁剪范围不合法")
            rect = pymupdf.Rect(x0 * page.rect.width, y0 * page.rect.height, x1 * page.rect.width, y1 * page.rect.height)
            filename = f"figure-{index:02d}.png"
            target = output / "assets" / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=rect).save(target)
            slide["_asset"] = f"assets/{filename}"
            records.append({"asset": filename, "slide": index, "document": doc_id, "page": page_no, "figure": figure.get("label", "page crop"), "crop": region, "method": "PDF raster crop", "claim": slide.get("claim"), "crop_review_required": True})
    return records
