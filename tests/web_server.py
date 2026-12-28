"""Only for browser tests. Never point this test server at the real library."""
from pathlib import Path
import sys
import os

import pymupdf
import uvicorn

from backend.main import create_app
from core.vector_store import Store

if __name__ == "__main__":
    root = Path(sys.argv[1])
    if root.name.startswith("desk-check-") and not any(root.iterdir()):
        with pymupdf.open() as pdf:
            pdf.new_page()
            pdf.new_page().insert_text((50, 60), "The university library opens at 9 am.")
            pdf.save(root / "Hours.pdf")
        uvicorn.run(create_app(Store(root)), host="127.0.0.1", port=int(os.getenv("DESK_TEST_PORT", "8591")))
    else:
        raise RuntimeError("Expected an empty temporary test directory.")
