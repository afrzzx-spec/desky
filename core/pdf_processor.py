from pathlib import Path
import pymupdf
from config.settings import AppError


def pages(name, data):
    if (not name or Path(name).name != name or ":" in name or "/" in name
            or "\\" in name or not name.lower().endswith(".pdf")
            or b"%PDF-" not in data[:1024]):
        raise AppError("Choose a valid, non-empty PDF file with a plain filename.")
    found = False
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise AppError("This PDF is locked. Upload an unlocked copy.")
            for number, page in enumerate(pdf, 1):
                text = page.get_text("text", sort=True).strip()
                if text:
                    found = True
                    yield name, number, text
    except AppError:
        raise
    except Exception as exc:
        raise AppError("Could not read this PDF. Try opening and re-exporting it.") from exc
    if not found:
        raise AppError("No readable text found. Blank or scanned PDFs require OCR, which is unavailable.")
