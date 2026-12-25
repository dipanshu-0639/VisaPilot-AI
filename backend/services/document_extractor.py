"""Local extraction using the existing Phase 2 OCR engine for scans."""
from pathlib import Path
import pymupdf

IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def read_scan(pixels):
    import numpy as np
    from passport_ocr import run_ocr
    rgb = np.frombuffer(pixels.samples, dtype=np.uint8).reshape(
        pixels.height, pixels.width, 3)
    return "\n".join(r["text"] for r in run_ocr(rgb[:, :, ::-1].copy()))


def extract_text(path):
    path = Path(path)
    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("File exceeds prototype limit")
    ext = path.suffix.lower()
    if ext in IMAGES:
        from passport_ocr import extract_passport_text
        return "\n".join(r["text"] for r in extract_passport_text(path))
    if ext != ".pdf":
        raise ValueError("Unsupported format")
    parts = []
    with pymupdf.open(str(path)) as pdf:
        if pdf.needs_pass or not 1 <= len(pdf) <= 25:
            raise ValueError("Locked PDF or unsupported page count")
        for page in pdf:
            text = page.get_text("text", sort=True)
            if len(text.strip()) < 20:
                zoom = min(2.5, 2200 / max(page.rect.width, page.rect.height))
                text = read_scan(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom),
                                                  colorspace=pymupdf.csRGB, alpha=False))
            parts.append(text)
    return "\n".join(parts)
