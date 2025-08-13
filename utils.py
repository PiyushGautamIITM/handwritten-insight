import os
import cv2
import numpy as np
from pdf2image import convert_from_path
from PIL import Image
import pytesseract
import easyocr
from config import Config
from pathlib import Path

UPLOAD_DIR = Config.UPLOAD_FOLDER
os.makedirs(UPLOAD_DIR, exist_ok=True)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
ALLOWED = Config.ALLOWED_EXT

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED

def deskew_image_cv(path):
    """Load image, detect skew angle and rotate to deskew. Returns new path."""
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return path
    # threshold to binary
    blur = cv2.GaussianBlur(img, (5,5), 0)
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(th < 255))
    if coords.size == 0:
        return path
    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    (h, w) = img.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    new_path = str(Path(path).with_name(Path(path).stem + "_rot.png"))
    cv2.imwrite(new_path, rotated)
    return new_path

def pdf_to_images(pdf_path):
    """Convert PDF pages to image files; returns list of image paths."""
    pages = convert_from_path(pdf_path,poppler_path="C:\\Users\\91827\\OneDrive\\Documents\\github repo\\handwritten-text-reader-v2\\bin")
    out = []
    base = str(Path(pdf_path).with_suffix(""))
    for i, page in enumerate(pages, start=1):
        ppath = f"{base}_page{i}.png"
        page.save(ppath, "PNG")
        out.append(ppath)
    return out

def ocr_with_easyocr(image_path, lang="eng", gpu=False, conf_thresh=0.3):
    reader = easyocr.Reader(['en'], gpu=gpu)  # initialize
    results = reader.readtext(image_path)  # list of (bbox, text, conf)
    texts = []
    confidences = []
    for bbox, txt, conf in results:
        if conf >= conf_thresh:
            texts.append(txt)
            confidences.append(conf)
    return "\n".join(texts), (sum(confidences)/len(confidences) if confidences else 0.0), results

def preprocess_for_tesseract(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        return None
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return th

def ocr_with_tesseract(image_path, lang="eng"):
    pre = preprocess_for_tesseract(image_path)
    if pre is not None:
        text = pytesseract.image_to_string(pre, lang='eng')
    else:
        text = pytesseract.image_to_string(Image.open(image_path), lang='eng')
    return text
