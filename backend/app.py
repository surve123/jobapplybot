# -*- coding: utf-8 -*-
"""
app.py -- Flask REST API for JobApplyBot (PostgreSQL + APScheduler)
"""
from __future__ import annotations
import csv
import io
import sys, io as _io
sys.stdout = _io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = _io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
import os
import smtplib
import logging
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from flask import Flask, jsonify, request
from flask_cors import CORS
import jwt
from functools import wraps

# ── path setup ────────────────────────────────────────────────────────────────
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))   # for models, scheduler
sys.path.insert(0, BASE_DIR)                    # for config

try:
    import config
except ImportError:
    raise ImportError("config.py not found in project root.")

TEMPLATE_FILE = os.path.join(BASE_DIR, "email_template.txt")

# ── Flask + DB setup ──────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

app.config["SECRET_KEY"] = "jobapplybot-super-secret-key-2026"
DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:root@localhost:5432/jobapplybot"
)
# Render/Neon databases often prefix with postgres://, but SQLAlchemy requires postgresql://
if DB_URL.startswith("postgres://"):
    DB_URL = DB_URL.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"]        = DB_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


from models import db, Application, User
db.init_app(app)

with app.app_context():
    db.create_all()
    print("[OK] Database tables ready.")

# ── Token Authentication Decorator ──────────────────────────────────────────
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
        
        if not token:
            return jsonify({"error": "Authentication token is missing."}), 401
        
        try:
            data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
            current_user = User.query.get(data["user_id"])
            if not current_user:
                return jsonify({"error": "Invalid user account."}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Session token expired."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid session token."}), 401
        
        return f(current_user, *args, **kwargs)
    return decorated

# ── Start background scheduler ────────────────────────────────────────────────
from scheduler import start_scheduler, do_send, load_template_file
_scheduler = start_scheduler(app, config, TEMPLATE_FILE, interval_seconds=60)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("app")




# ─────────────────────────────────────────────────────────────────────────────
#  API — AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists."}), 400
    
    try:
        user = User(username=username)
        user.set_password(password)
        
        # Prepopulate with standard template defaults
        file_sub, file_body = load_template_file()
        user.email_subject = file_sub or "Application for {job_title} Position"
        user.email_body    = file_body or ""
        user.signature     = config.SIGNATURE
        
        db.session.add(user)
        db.session.commit()
        return jsonify({"message": "User registered successfully."}), 201
    except Exception as exc:
        return jsonify({"error": f"Failed to register user: {exc}"}), 500


@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400
    
    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid username or password."}), 401
    
    import datetime as dt
    token = jwt.encode({
        "user_id": user.id,
        "exp": dt.datetime.utcnow() + dt.timedelta(days=7)
    }, app.config["SECRET_KEY"], algorithm="HS256")
    
    if isinstance(token, bytes):
        token = token.decode("utf-8")
        
    return jsonify({
        "token": token,
        "user": user.to_dict()
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — APPLICATIONS (CRUD)
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/applications", methods=["GET"])
@token_required
def api_get_applications(current_user):
    apps = Application.query.filter_by(user_id=current_user.id).order_by(Application.id).all()
    return jsonify([a.to_dict() for a in apps]), 200


@app.route("/api/applications/<int:app_id>", methods=["GET"])
@token_required
def api_get_application(current_user, app_id):
    row = Application.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    return jsonify(row.to_dict()), 200


@app.route("/api/applications", methods=["POST"])
@token_required
def api_add_application(current_user):
    data = request.get_json() or {}
    required = ["company_name", "hr_email", "job_title"]
    for f in required:
        if not data.get(f, "").strip():
            return jsonify({"error": f"'{f}' is required."}), 400

    row = Application(
        user_id      = current_user.id,
        company_name = data["company_name"].strip(),
        hr_name      = data.get("hr_name",    "Hiring Manager").strip(),
        hr_email     = data["hr_email"].strip(),
        job_title    = data["job_title"].strip(),
        skills       = data.get("skills",      "").strip(),
        portal       = data.get("portal",      "").strip(),
        job_link     = data.get("job_link",    "").strip(),
        apply_date   = data.get("apply_date",  "").strip(),
        apply_time   = data.get("apply_time",  "09:00").strip(),
        status       = "pending",
        notes        = data.get("notes",       "").strip(),
    )
    db.session.add(row)
    db.session.commit()
    return jsonify({"message": "Application added.", "application": row.to_dict()}), 201


@app.route("/api/applications/<int:app_id>", methods=["PUT"])
@token_required
def api_update_application(current_user, app_id):
    row  = Application.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    data = request.get_json() or {}
    fields = ["company_name","hr_name","hr_email","job_title","skills",
              "portal","job_link","apply_date","apply_time","status","notes"]
    for f in fields:
        if f in data:
            setattr(row, f, (data[f] or "").strip())
    db.session.commit()
    return jsonify({"message": "Updated.", "application": row.to_dict()}), 200


@app.route("/api/applications/<int:app_id>", methods=["DELETE"])
@token_required
def api_delete_application(current_user, app_id):
    row = Application.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    db.session.delete(row)
    db.session.commit()
    return jsonify({"message": "Deleted."}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — CSV IMPORT
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/upload-csv", methods=["POST"])
@token_required
def api_upload_csv(current_user):
    if "csv" not in request.files:
        return jsonify({"error": "No file uploaded. Use field name 'csv'."}), 400

    csv_file = request.files["csv"]
    if not csv_file.filename:
        return jsonify({"error": "No file selected."}), 400

    try:
        content  = csv_file.read().decode("utf-8-sig")  # handles BOM
        reader   = csv.DictReader(io.StringIO(content))
        raw_rows = [r for r in reader if any((v or "").strip() for v in r.values())]
    except Exception as exc:
        return jsonify({"error": f"Could not parse CSV: {exc}"}), 400

    imported = 0
    skipped  = 0
    errors   = []

    for raw in raw_rows:
        try:
            hr_email = (raw.get("HR Email") or raw.get("hr_email") or "").strip()
            if not hr_email:
                skipped += 1
                continue
            row = Application.from_csv_row(raw, current_user.id)
            db.session.add(row)
            imported += 1
        except Exception as exc:
            errors.append(str(exc))
            skipped += 1

    db.session.commit()
    return jsonify({
        "message": f"Imported {imported} row(s). Skipped {skipped}.",
        "imported": imported,
        "skipped":  skipped,
        "errors":   errors,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — STATS
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/stats", methods=["GET"])
@token_required
def api_stats(current_user):
    total   = Application.query.filter_by(user_id=current_user.id).count()
    pending = Application.query.filter_by(user_id=current_user.id, status="pending").count()
    sent    = Application.query.filter_by(user_id=current_user.id, status="sent").count()
    failed  = Application.query.filter_by(user_id=current_user.id, status="failed").count()
    return jsonify({"total": total, "pending": pending, "sent": sent, "failed": failed}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — SEND EMAILS
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/send-one/<int:app_id>", methods=["POST"])
@token_required
def api_send_one(current_user, app_id):
    row = Application.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    row.status = "pending"   # allow re-send
    success, err = do_send(row)
    if success:
        return jsonify({"message": f"Email sent to {row.hr_email}!", "application": row.to_dict()}), 200
    return jsonify({"error": err, "application": row.to_dict()}), 500


@app.route("/api/send-all-now", methods=["POST"])
@token_required
def api_send_all_now(current_user):
    pending = Application.query.filter_by(user_id=current_user.id, status="pending").all()
    sent = failed = 0
    errors = []
    for row in pending:
        ok, err = do_send(row)
        if ok: sent += 1
        else:  failed += 1; errors.append(f"{row.company_name}: {err}")
    return jsonify({"sent": sent, "failed": failed, "errors": errors}), 200


@app.route("/api/send-due", methods=["POST"])
@token_required
def api_send_due(current_user):
    now     = datetime.now()
    pending = Application.query.filter_by(user_id=current_user.id, status="pending").all()
    sent = failed = 0
    errors = []
    for row in pending:
        try:
            scheduled = datetime.strptime(
                f"{row.apply_date} {row.apply_time}", "%Y-%m-%d %H:%M"
            )
            if scheduled > now:
                continue
        except ValueError:
            pass  # no valid schedule → send anyway
        ok, err = do_send(row)
        if ok: sent += 1
        else:  failed += 1; errors.append(f"{row.company_name}: {err}")
    return jsonify({"sent": sent, "failed": failed, "errors": errors}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — EMAIL PREVIEW
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/preview/<int:app_id>", methods=["GET"])
@token_required
def api_preview(current_user, app_id):
    row = Application.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    
    subject_tpl = current_user.email_subject
    body_tpl = current_user.email_body
    if not subject_tpl or not body_tpl:
        file_sub, file_body = load_template_file()
        subject_tpl = subject_tpl or file_sub or "Application for {job_title} Position"
        body_tpl = body_tpl or file_body or ""

    fill = {
        "company_name":             row.company_name,
        "hr_name":                  row.hr_name,
        "hr_email":                 row.hr_email,
        "job_title":                row.job_title,
        "job_description_keywords": row.skills,
        "signature":                current_user.signature.strip() if current_user.signature else "",
        "notes":                    row.notes,
    }
    class SafeMap(dict):
        def __missing__(self, key): return f"{{{key}}}"
    return jsonify({
        "subject": subject_tpl.format_map(SafeMap(fill)),
        "body":    body_tpl.format_map(SafeMap(fill)),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — EMAIL TEMPLATE (PER-USER DATABASE STORAGE)
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/template", methods=["GET", "POST"])
@token_required
def api_template(current_user):
    if request.method == "GET":
        subject = current_user.email_subject
        body = current_user.email_body
        if not subject or not body:
            file_sub, file_body = load_template_file()
            subject = subject or file_sub
            body = body or file_body
        return jsonify({"subject": subject, "body": body}), 200
        
    data = request.get_json() or {}
    current_user.email_subject = data.get("subject", "").strip()
    current_user.email_body = data.get("body", "").strip()
    db.session.commit()
    return jsonify({"message": "Template saved successfully."}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — CONFIG (PER-USER DATABASE STORAGE)
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/config", methods=["GET", "POST"])
@token_required
def api_config(current_user):
    if request.method == "GET":
        return jsonify({
            "sender_email":    current_user.sender_email or "",
            "app_password":    "********" if current_user.app_password else "",
            "smtp_host":       current_user.smtp_host or "smtp.gmail.com",
            "smtp_port":       current_user.smtp_port or 587,
            "signature":       current_user.signature or "",
            "resume_filename": current_user.resume_filename or "",
            "has_resume":      current_user.resume_data is not None,
        }), 200

    data = request.get_json() or {}
    
    if "sender_email" in data:
        current_user.sender_email = data["sender_email"].strip()
    if "app_password" in data:
        pwd = data["app_password"].strip()
        # Don't update if it's the masked value or empty
        if pwd and pwd != "********":
            current_user.app_password = pwd
    if "smtp_host" in data:
        current_user.smtp_host = data["smtp_host"].strip()
    if "smtp_port" in data:
        try:
            current_user.smtp_port = int(data["smtp_port"])
        except ValueError:
            pass
    if "signature" in data:
        current_user.signature = data["signature"]

    db.session.commit()
    return jsonify({"message": "Settings saved successfully.", "user": current_user.to_dict()}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  API — RESUME UPLOAD / PREVIEW (DATABASE STORED)
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/user/resume", methods=["POST"])
@token_required
def api_upload_resume(current_user):
    if "resume" not in request.files:
        return jsonify({"error": "No file uploaded. Use field name 'resume'."}), 400

    file = request.files["resume"]
    if not file or not file.filename:
        return jsonify({"error": "No file selected."}), 400

    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported for resumes."}), 400

    try:
        current_user.resume_filename = file.filename
        current_user.resume_data = file.read()
        db.session.commit()
        return jsonify({
            "message": "Resume PDF uploaded successfully.",
            "resume_filename": file.filename
        }), 200
    except Exception as exc:
        return jsonify({"error": f"Failed to save resume: {exc}"}), 500


@app.route("/api/user/resume", methods=["GET"])
@token_required
def api_get_resume(current_user):
    if not current_user.resume_data:
        return jsonify({"error": "No resume uploaded yet."}), 404
    
    from flask import send_file
    import io
    return send_file(
        io.BytesIO(current_user.resume_data),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=current_user.resume_filename or "resume.pdf"
    )


# ─────────────────────────────────────────────────────────────────────────────
#  API — SCHEDULER STATUS
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/scheduler/status", methods=["GET"])
@token_required
def api_scheduler_status(current_user):
    job = _scheduler.get_job("auto_send_due")
    return jsonify({
        "running":  _scheduler.running,
        "next_run": job.next_run_time.isoformat() if job and job.next_run_time else None,
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)

