# -*- coding: utf-8 -*-
"""
scheduler.py — APScheduler background job for JobApplyBot
Checks every 60 seconds for pending applications that are due and sends them.
"""
from __future__ import annotations
import logging
import os
import sys
import smtplib
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from apscheduler.schedulers.background import BackgroundScheduler

# Setup path and import config
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    import config
except ImportError:
    config = None

TEMPLATE_FILE = os.path.join(BASE_DIR, "email_template.txt")

log = logging.getLogger("scheduler")


def parse_scheduled_time(apply_date: str, apply_time: str) -> datetime | None:
    try:
        if not apply_date or not apply_time:
            return None
        return datetime.strptime(f"{apply_date.strip()} {apply_time.strip()}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def build_email(app_row, config, template_subject: str, template_body: str) -> MIMEMultipart:
    """Build a MIMEMultipart email from an Application row."""
    fill = {
        "company_name":             app_row.company_name,
        "hr_name":                  app_row.hr_name,
        "hr_email":                 app_row.hr_email,
        "job_title":                app_row.job_title,
        "job_description_keywords": app_row.skills,
        "signature":                config.SIGNATURE.strip(),
        "notes":                    app_row.notes,
    }

    class SafeMap(dict):
        def __missing__(self, key):
            return f"{{{key}}}"

    subject = template_subject.format_map(SafeMap(fill))
    body    = template_body.format_map(SafeMap(fill))

    msg = MIMEMultipart()
    msg["From"]    = config.SENDER_EMAIL
    msg["To"]      = app_row.hr_email.strip()
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))

    resume_path = config.RESUME_PATH
    if not os.path.isfile(resume_path):
        raise FileNotFoundError(f"Resume not found: {resume_path}")

    with open(resume_path, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header("Content-Disposition", f'attachment; filename="{os.path.basename(resume_path)}"')
    msg.attach(part)
    return msg

def load_template_file() -> tuple[str, str]:
    """Fallback template loader from disk if user templates are empty."""
    if not os.path.isfile(TEMPLATE_FILE):
        return "", ""
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
    lines = content.split("\n")
    if not lines or not lines[0].lower().startswith("subject:"):
        return "", content
    subject = lines[0][len("Subject:"):].strip()
    body    = "\n".join(lines[2:]).strip()
    return subject, body


def build_email_msg(row, user, subject_tpl: str, body_tpl: str) -> MIMEMultipart:
    fill = {
        "company_name":             row.company_name,
        "hr_name":                  row.hr_name,
        "hr_email":                 row.hr_email,
        "job_title":                row.job_title,
        "job_description_keywords": row.skills,
        "signature":                user.signature.strip() if user.signature else "",
        "notes":                    row.notes,
    }

    class SafeMap(dict):
        def __missing__(self, key): return f"{{{key}}}"

    msg = MIMEMultipart()
    msg["From"]    = (user.sender_email or config.SENDER_EMAIL if config else "noreply@gmail.com").strip()
    msg["To"]      = row.hr_email.strip()
    msg["Subject"] = subject_tpl.format_map(SafeMap(fill))
    msg.attach(MIMEText(body_tpl.format_map(SafeMap(fill)), "plain", "utf-8"))

    # Attach resume from database
    if not user.resume_data:
        raise ValueError(f"Resume PDF not uploaded for user '{user.username}'. Please upload it in settings first.")
    
    part = MIMEBase("application", "octet-stream")
    part.set_payload(user.resume_data)
    encoders.encode_base64(part)
    resume_filename = user.resume_filename or "resume.pdf"
    part.add_header("Content-Disposition", f'attachment; filename="{resume_filename}"')
    msg.attach(part)
    return msg


def smtp_send(msg: MIMEMultipart, recipient: str, user) -> None:
    host = user.smtp_host or (config.SMTP_HOST if config else "smtp.gmail.com")
    port = user.smtp_port or (config.SMTP_PORT if config else 587)
    sender = user.sender_email or (config.SENDER_EMAIL if config else "")
    pwd = user.app_password or (config.APP_PASSWORD if config else "")
    
    if not pwd:
        raise ValueError(f"App password not configured for user '{user.username}'.")

    with smtplib.SMTP(host, port, timeout=30) as server:
        server.ehlo(); server.starttls(); server.ehlo()
        server.login(sender, pwd)
        server.sendmail(sender, recipient, msg.as_string())


def do_send(row) -> tuple[bool, str]:
    """Send one application email. Returns (success, error_msg)."""
    from models import db
    try:
        user = row.user
        if not user:
            return False, "Application is not associated with any user."
        
        subject_tpl = user.email_subject
        body_tpl = user.email_body
        
        # Fallback to local template file if user hasn't set their custom template yet
        if not subject_tpl or not body_tpl:
            file_sub, file_body = load_template_file()
            subject_tpl = subject_tpl or file_sub or "Application for {job_title} Position"
            body_tpl = body_tpl or file_body or ""
            
        msg = build_email_msg(row, user, subject_tpl, body_tpl)
        smtp_send(msg, row.hr_email, user)
        row.status  = "sent"
        row.sent_at = datetime.utcnow()
        row.error_msg = ""
        db.session.commit()
        return True, ""
    except Exception as exc:
        row.status    = "failed"
        row.error_msg = str(exc)
        db.session.commit()
        return False, str(exc)


def make_auto_send_job(flask_app, config, template_file: str):
    """
    Returns the scheduler job function.
    Uses flask_app context so SQLAlchemy works inside the background thread.
    """
    def auto_send_due():
        with flask_app.app_context():
            from models import db, Application

            now = datetime.now()
            pending = Application.query.filter_by(status="pending").all()
            log.info("Scheduler tick — %d pending application(s).", len(pending))

            for app_row in pending:
                scheduled = parse_scheduled_time(app_row.apply_date, app_row.apply_time)
                if scheduled is None or scheduled > now:
                    continue  # not due yet

                log.info("Sending to %s (%s)...", app_row.company_name, app_row.hr_email)
                success, err = do_send(app_row)
                if success:
                    log.info("  ✓ Sent to %s", app_row.hr_email)
                else:
                    log.error("  ✗ Failed for %s: %s", app_row.company_name, err)

            db.session.commit()

    return auto_send_due


def start_scheduler(flask_app, config, template_file: str, interval_seconds: int = 60) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(daemon=True)
    job_fn = make_auto_send_job(flask_app, config, template_file)
    scheduler.add_job(
        job_fn,
        trigger="interval",
        seconds=interval_seconds,
        id="auto_send_due",
        name="Auto-send due applications",
        replace_existing=True,
    )
    scheduler.start()
    log.info("Scheduler started — checking every %ds.", interval_seconds)
    return scheduler
