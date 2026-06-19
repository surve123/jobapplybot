# -*- coding: utf-8 -*-
"""
models.py — SQLAlchemy database models for JobApplyBot
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    sender_email  = db.Column(db.String(200), nullable=True)
    app_password  = db.Column(db.String(200), nullable=True)
    smtp_host     = db.Column(db.String(100), default="smtp.gmail.com")
    smtp_port     = db.Column(db.Integer,     default=587)
    signature     = db.Column(db.Text,        default="")
    resume_filename = db.Column(db.String(255), nullable=True)
    resume_data   = db.Column(db.LargeBinary, nullable=True)  # Stores PDF binary in DB
    email_subject = db.Column(db.Text,        nullable=True)  # User-specific email subject template
    email_body    = db.Column(db.Text,        nullable=True)  # User-specific email body template
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id":              self.id,
            "username":        self.username,
            "sender_email":    self.sender_email,
            "smtp_host":       self.smtp_host,
            "smtp_port":       self.smtp_port,
            "signature":       self.signature,
            "resume_filename": self.resume_filename,
            "has_resume":      self.resume_data is not None,
            "email_subject":   self.email_subject,
            "email_body":      self.email_body,
            "created_at":      self.created_at.isoformat() if self.created_at else None,
        }


class Application(db.Model):
    __tablename__ = "applications"

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    company_name = db.Column(db.String(200), nullable=False)
    hr_name      = db.Column(db.String(200), default="Hiring Manager")
    hr_email     = db.Column(db.String(200), nullable=False)
    job_title    = db.Column(db.String(200), nullable=False)
    skills       = db.Column(db.Text,        default="")
    portal       = db.Column(db.String(100), default="")
    job_link     = db.Column(db.Text,        default="")
    apply_date   = db.Column(db.String(20),  default="")
    apply_time   = db.Column(db.String(10),  default="09:00")
    status       = db.Column(db.String(30),  default="pending")
    notes        = db.Column(db.Text,        default="")
    error_msg    = db.Column(db.Text,        default="")
    created_at   = db.Column(db.DateTime,    default=datetime.utcnow)
    sent_at      = db.Column(db.DateTime,    nullable=True)

    # Relationship to user
    user = db.relationship('User', backref=db.backref('applications', lazy=True, cascade="all, delete-orphan"))

    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "user_id":      self.user_id,
            "company_name": self.company_name,
            "hr_name":      self.hr_name,
            "hr_email":     self.hr_email,
            "job_title":    self.job_title,
            "skills":       self.skills,
            "portal":       self.portal,
            "job_link":     self.job_link,
            "apply_date":   self.apply_date,
            "apply_time":   self.apply_time,
            "status":       self.status,
            "notes":        self.notes,
            "error_msg":    self.error_msg,
            "created_at":   self.created_at.isoformat() + "Z" if self.created_at else None,
            "sent_at":      self.sent_at.isoformat() + "Z" if self.sent_at else None,
        }


    @classmethod
    def from_csv_row(cls, row: dict, user_id: int) -> "Application":
        """Build an Application from a CSV row dict (handles both old and new column names)."""
        col = _csv_col  # shorthand
        return cls(
            user_id      = user_id,
            company_name = col(row, ["Company Name",        "company_name"],             ""),
            hr_name      = col(row, ["HR Contact Person",   "hr_name"],                  "Hiring Manager"),
            hr_email     = col(row, ["HR Email",            "hr_email"],                 ""),
            job_title    = col(row, ["Job Title",           "job_title"],                ""),
            skills       = col(row, ["Key Skills Required", "job_description_keywords"], ""),
            portal       = col(row, ["Job Portal/Source",   "portal"],                   ""),
            job_link     = col(row, ["Job Link",            "job_link"],                 ""),
            apply_date   = col(row, ["Application Date",    "apply_date"],               ""),
            apply_time   = col(row, ["Application Time",    "apply_time"],               "09:00"),
            status       = "pending",
            notes        = col(row, ["Remarks",             "notes"],                    ""),
        )


def _csv_col(row: dict, keys: list, default: str = "") -> str:
    """Try multiple key names and return first match."""
    for k in keys:
        if k in row and (row[k] or "").strip():
            return row[k].strip()
    return default

