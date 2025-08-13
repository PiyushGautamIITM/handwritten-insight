import os
from flask import Flask, render_template, request, redirect, url_for, send_file, flash
from config import Config
from models import db, User, OCRJob
from utils import allowed_file, UPLOAD_DIR, deskew_image_cv, pdf_to_images, ocr_with_easyocr, ocr_with_tesseract
from werkzeug.utils import secure_filename
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from pathlib import Path
import uuid

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        if not username or not password:
            flash("Provide username and password", "danger")
            return redirect(url_for("register"))
        if User.query.filter_by(username=username).first():
            flash("Username exists", "danger")
            return redirect(url_for("register"))
        u = User(username=username)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        flash("Registered. Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        u = User.query.filter_by(username=username).first()
        if u and u.check_password(password):
            login_user(u)
            flash("Logged in", "success")
            return redirect(url_for("home"))
        flash("Invalid credentials", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out", "info")
    return redirect(url_for("home"))

@app.route("/upload", methods=["POST"])
@login_required
def upload():
    if "file" not in request.files:
        flash("No file part", "danger")
        return redirect(url_for("home"))
    file = request.files["file"]
    if file.filename == "":
        flash("No file selected", "danger")
        return redirect(url_for("home"))
    if not allowed_file(file.filename):
        flash("File type not allowed", "danger")
        return redirect(url_for("home"))

    lang = request.form.get("lang", "en")
    gpu_flag = True if request.form.get("gpu") == "on" else False
    conf_thresh = float(request.form.get("conf_thresh", 0.3))

    filename = secure_filename(file.filename)
    unique = f"{uuid.uuid4().hex}_{filename}"
    saved_path = os.path.join(app.config["UPLOAD_FOLDER"], unique)
    file.save(saved_path)

    ext = filename.rsplit(".",1)[1].lower()
    image_paths = []
    if ext == "pdf":
        try:
            image_paths = pdf_to_images(saved_path)
        except Exception as e:
            flash("PDF conversion failed: " + str(e), "danger")
            return redirect(url_for("home"))
    else:
        rotated = deskew_image_cv(saved_path)
        image_paths = [rotated]

    combined_texts = []
    total_conf = 0.0
    conf_count = 0
    for img_path in image_paths:
        easy_text, avg_conf, _ = ocr_with_easyocr(img_path, lang='eng', gpu=gpu_flag, conf_thresh=conf_thresh)
        tess_text = ocr_with_tesseract(img_path, lang='eng')
        comb = f"=== EasyOCR ===\n{easy_text}\n\n=== Tesseract ===\n{tess_text}\n\n"
        combined_texts.append(comb)
        if avg_conf:
            total_conf += avg_conf
            conf_count += 1

    full_text = "\n".join(combined_texts)
    txt_name = Path(saved_path).with_suffix(".txt").name
    txt_path = os.path.join(app.config["UPLOAD_FOLDER"], txt_name)
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(full_text)

    avg_conf_overall = (total_conf / conf_count) if conf_count else 0.0

    job = OCRJob(filename=unique, txtfile=Path(txt_path).name, user_id=current_user.id,
                 lang='eng', gpu=gpu_flag, confidence=avg_conf_overall)
    db.session.add(job)
    db.session.commit()

    flash("OCR completed", "success")
    return redirect(url_for("view_job", job_id=job.id))

@app.route("/history")
@login_required
def history():
    jobs = OCRJob.query.filter_by(user_id=current_user.id).order_by(OCRJob.created_at.desc()).all()
    return render_template("history.html", jobs=jobs)

@app.route("/job/<int:job_id>")
@login_required
def view_job(job_id):
    job = OCRJob.query.get_or_404(job_id)
    if job.user_id != current_user.id:
        flash("Access denied", "danger")
        return redirect(url_for("history"))
    txt_path = os.path.join(app.config["UPLOAD_FOLDER"], job.txtfile)
    text = ""
    if os.path.exists(txt_path):
        with open(txt_path, "r", encoding="utf-8") as f:
            text = f.read()
    return render_template("view_job.html", job=job, text=text)

@app.route("/download/<int:job_id>")
@login_required
def download(job_id):
    job = OCRJob.query.get_or_404(job_id)
    if job.user_id != current_user.id:
        flash("Access denied", "danger")
        return redirect(url_for("history"))
    path = os.path.join(app.config["UPLOAD_FOLDER"], job.txtfile)
    if not os.path.exists(path):
        flash("File missing", "danger")
        return redirect(url_for("history"))
    return send_file(path, as_attachment=True)

if __name__ == "__main__":
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    # If tesseract binary not in PATH, set here:
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    print("Starting OCR app...")
    app.run(debug=True)
