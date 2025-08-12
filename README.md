# Handwritten & Printed Text Reader (v2)

A Flask app that extracts English text from images and PDFs using EasyOCR and Tesseract.
Features:
- Deskew (auto-rotate) images
- Multi-page PDF -> images
- EasyOCR + Tesseract combined output
- Language selection, GPU toggle, confidence threshold
- User registration + history (SQLite)
- Download extracted .txt

## Setup

1. Clone project and create virtualenv:

```
python -m venv venv
source venv/bin/activate   # windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. Install system dependencies:
- Tesseract OCR:
  - Ubuntu: `sudo apt install tesseract-ocr`
  - macOS (brew): `brew install tesseract`
  - Windows: install from https://github.com/tesseract-ocr/tesseract and add to PATH
- Poppler (for pdf2image):
  - Ubuntu: `sudo apt install poppler-utils`
  - macOS: `brew install poppler`
  - Windows: download poppler binary and add to PATH

3. (Optional) If Tesseract not on PATH, set in `app.py`:
```py
import pytesseract
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

4. Run:

   ```
   python app.py
   ```

   Open [http://127.0.0.1:5000](http://127.0.0.1:5000)

## Notes

* EasyOCR loads model files; first run may be slower.
* Handwriting OCR is still imperfect — try clear, well-lit images or crop lines.
* For large production use, consider background jobs (Celery) and more robust storage.
