# -*- coding: utf-8 -*-
"""
send_bulk_applications.py
==========================
Bulk Job Application Bot for Shreyas Surve
-------------------------------------------
FEATURES:
  ✅  Reads job targets from applications.csv
  ✅  Fills email_template.txt with per-row details (company, JD keywords, etc.)
  ✅  Attaches your resume PDF automatically
  ✅  Schedules emails based on apply_date + apply_time columns in the CSV
  ✅  Updates CSV status to "sent" / "failed" after each attempt
  ✅  Skips already-sent rows so it's safe to re-run
  ✅  Detailed console log + optional log file

HOW TO RUN:
  1. Fill in config.py with your Gmail & resume path.
  2. Add your jobs to applications.csv.
  3. Open a terminal in this folder and run:
         python send_bulk_applications.py

  The bot will wait until each scheduled time then fire the email.
  Leave the terminal open while waiting. Use Ctrl+C to stop.

OPTIONAL FLAGS:
  --now       Send ALL pending emails right now (ignore scheduled time)
  --dry-run   Preview emails without actually sending
  --log       Save output to application_log.txt

  Example:
    python send_bulk_applications.py --dry-run
    python send_bulk_applications.py --now --log
"""

import csv
import os
import sys
import time
import smtplib
import argparse
import logging
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

# ── fix Windows console Unicode ─────────────────────────────────────────────
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── import your credentials ──────────────────────────────────────────────────
try:
    import config
except ImportError:
    print("ERROR: config.py not found. Please create config.py in the same folder.")
    sys.exit(1)

# ── file paths ────────────────────────────────────────────────────────────────
BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
CSV_FILE       = os.path.join(BASE_DIR, "applications.csv")
TEMPLATE_FILE  = os.path.join(BASE_DIR, "email_template.txt")
LOG_FILE       = os.path.join(BASE_DIR, "application_log.txt")

# ── CSV column name mapping (your CSV header -> internal name) ────────────────
# This lets you use any column names in your CSV.
CSV_COL_MAP = {
    "Company Name":          "company_name",
    "HR Contact Person":     "hr_name",
    "HR Email":              "hr_email",
    "Job Title":             "job_title",
    "Key Skills Required":   "job_description_keywords",
    "Application Date":      "apply_date",
    "Application Time":      "apply_time",
    "Status":                "status",
    "Remarks":               "notes",
    # Also keep original names working (backward compatible)
    "company_name":          "company_name",
    "hr_name":               "hr_name",
    "hr_email":              "hr_email",
    "job_title":             "job_title",
    "job_description_keywords": "job_description_keywords",
    "apply_date":            "apply_date",
    "apply_time":            "apply_time",
    "status":                "status",
    "notes":                 "notes",
}

REQUIRED_INTERNAL = [
    "company_name", "hr_name", "hr_email",
    "job_title", "job_description_keywords",
    "apply_date", "apply_time", "status"
]

# ─────────────────────────────────────────────────────────────────────────────
#  LOGGING SETUP
# ─────────────────────────────────────────────────────────────────────────────
def setup_logging(to_file: bool):
    handlers = [logging.StreamHandler(sys.stdout)]
    if to_file:
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )

log = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
#  LOAD TEMPLATE
# ─────────────────────────────────────────────────────────────────────────────
def load_template() -> tuple[str, str]:
    """Returns (subject_line, body_text) from email_template.txt."""
    if not os.path.isfile(TEMPLATE_FILE):
        log.error("email_template.txt not found at: %s", TEMPLATE_FILE)
        sys.exit(1)

    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()

    # First line must be "Subject: ..."
    lines = content.split("\n")
    if not lines[0].lower().startswith("subject:"):
        log.error("email_template.txt must start with 'Subject: ...'")
        sys.exit(1)

    subject = lines[0][len("Subject:"):].strip()
    body    = "\n".join(lines[2:]).strip()   # skip subject + blank line
    return subject, body


# ─────────────────────────────────────────────────────────────────────────────
#  BUILD EMAIL MESSAGE
# ─────────────────────────────────────────────────────────────────────────────
def build_message(row: dict, subject_tpl: str, body_tpl: str) -> MIMEMultipart:
    """Fill template placeholders with CSV row data and attach resume."""

    fill = {**row, "signature": config.SIGNATURE.strip()}

    try:
        subject = subject_tpl.format_map(fill)
        body    = body_tpl.format_map(fill)
    except KeyError as e:
        log.error("Template placeholder %s not found in CSV columns. Row: %s", e, row)
        raise

    msg = MIMEMultipart()
    msg["From"]    = config.SENDER_EMAIL
    msg["To"]      = row["hr_email"].strip()
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))

    # Attach resume
    resume_path = config.RESUME_PATH
    if not os.path.isfile(resume_path):
        log.error("Resume not found at: %s  —  Check config.py → RESUME_PATH", resume_path)
        raise FileNotFoundError(resume_path)

    with open(resume_path, "rb") as f:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(f.read())
    encoders.encode_base64(part)
    resume_filename = os.path.basename(resume_path)
    part.add_header("Content-Disposition", f'attachment; filename="{resume_filename}"')
    msg.attach(part)

    return msg


# ─────────────────────────────────────────────────────────────────────────────
#  SEND ONE EMAIL
# ─────────────────────────────────────────────────────────────────────────────
def send_email(msg: MIMEMultipart, recipient: str, dry_run: bool = False) -> bool:
    """Send msg. Returns True on success."""
    if dry_run:
        log.info("  [DRY-RUN] Would send to %s — Subject: %s", recipient, msg["Subject"])
        return True

    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(config.SENDER_EMAIL, config.APP_PASSWORD)
            server.sendmail(config.SENDER_EMAIL, recipient, msg.as_string())
        log.info("  [OK]  Message sent successfully to %s", recipient)
        return True
    except smtplib.SMTPAuthenticationError:
        log.error("  [ERR]  Gmail authentication failed. Check APP_PASSWORD in config.py.")
        log.error("         Make sure you used a Gmail App Password, NOT your normal password.")
        return False
    except Exception as exc:
        log.error("  [ERR]  Failed to send to %s -- %s", recipient, exc)
        return False


# ─────────────────────────────────────────────────────────────────────────────
#  CSV READ / WRITE
# ─────────────────────────────────────────────────────────────────────────────
def read_csv() -> list[dict]:
    if not os.path.isfile(CSV_FILE):
        log.error("applications.csv not found at: %s", CSV_FILE)
        sys.exit(1)

    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)
        orig_fieldnames = list(reader.fieldnames or [])

    # Remove completely empty rows
    raw_rows = [r for r in raw_rows if any(v.strip() for v in r.values() if v)]

    # Remap column names using CSV_COL_MAP
    rows = []
    for raw in raw_rows:
        mapped = {}
        for orig_key, value in raw.items():
            if orig_key is None:
                continue
            internal_key = CSV_COL_MAP.get(orig_key.strip(), orig_key.strip())
            mapped[internal_key] = value or ""
        # Also keep original keys so write_csv can restore them
        mapped["_orig"] = raw   # store original row for writing back
        rows.append(mapped)

    # Check required columns exist after mapping
    if rows:
        for col in REQUIRED_INTERNAL:
            if col not in rows[0]:
                log.error("Could not find required column '%s' in your CSV.", col)
                log.error("Your CSV headers: %s", list(raw_rows[0].keys()) if raw_rows else "(empty)")
                log.error("Add a column named one of: '%s' or '%s'",
                          col,
                          [k for k, v in CSV_COL_MAP.items() if v == col])
                sys.exit(1)

    return rows, orig_fieldnames


def write_csv(rows: list[dict], fieldnames: list[str]):
    """Write rows back using the ORIGINAL column names from the CSV."""
    if not rows:
        return
    # Build reverse map: internal -> original CSV column name
    reverse_map = {v: k for k, v in CSV_COL_MAP.items() if k in fieldnames}

    out_rows = []
    for row in rows:
        orig_row = dict(row.get("_orig", {}))  # start from original
        # Update status and notes in original row using reverse mapping
        status_col  = reverse_map.get("status", "status")
        notes_col   = reverse_map.get("notes",  "notes")
        if status_col in orig_row:
            orig_row[status_col] = row.get("status", orig_row.get(status_col, ""))
        if notes_col in orig_row:
            orig_row[notes_col]  = row.get("notes",  orig_row.get(notes_col, ""))
        out_rows.append(orig_row)

    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(out_rows)


# ─────────────────────────────────────────────────────────────────────────────
#  SCHEDULE HELPER
# ─────────────────────────────────────────────────────────────────────────────
def parse_scheduled_time(row: dict) -> datetime | None:
    """Parse apply_date (YYYY-MM-DD) + apply_time (HH:MM) from a CSV row."""
    try:
        date_str = row.get("apply_date", "").strip()
        time_str = row.get("apply_time", "").strip()
        if not date_str or not time_str:
            return None
        return datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        log.warning("  ⚠  Bad date/time for %s — expected YYYY-MM-DD / HH:MM", row.get("company_name"))
        return None


def wait_until(target: datetime):
    """Sleep in 30-second intervals until target time."""
    now = datetime.now()
    remaining = (target - now).total_seconds()
    if remaining <= 0:
        return

    log.info("  [WAIT]  Scheduled for %s  (%.0f seconds away)",
             target.strftime("%Y-%m-%d %H:%M"), remaining)

    while True:
        now  = datetime.now()
        diff = (target - now).total_seconds()
        if diff <= 0:
            break
        # Print countdown every 60 seconds
        if int(diff) % 60 == 0:
            log.info("      … waiting — %d minutes remaining", int(diff // 60))
        time.sleep(min(30, diff))


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Shreyas's Bulk Job Application Bot")
    parser.add_argument("--now",     action="store_true", help="Send all pending emails right now")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    parser.add_argument("--log",     action="store_true", help="Also save output to application_log.txt")
    args = parser.parse_args()

    setup_logging(to_file=args.log)

    log.info("=" * 60)
    log.info("  [BOT]  Job Application Bot -- Shreyas Surve")
    log.info("=" * 60)

    subject_tpl, body_tpl = load_template()
    rows, fieldnames = read_csv()

    pending = [r for r in rows if r.get("status", "").strip().lower() == "pending"]
    log.info("Found %d pending application(s) in applications.csv", len(pending))

    if not pending:
        log.info("Nothing to send. Add new rows to applications.csv with status=pending.")
        return

    for row in rows:
        if row.get("status", "").strip().lower() != "pending":
            continue

        company = row.get("company_name", "Unknown")
        email   = row.get("hr_email", "").strip()
        log.info("-" * 60)
        log.info("Processing: %s  ->  %s", company, email)

        # ── schedule ─────────────────────────────────────────────────────────
        if not args.now:
            scheduled = parse_scheduled_time(row)
            if scheduled and scheduled > datetime.now():
                wait_until(scheduled)

        # ── build & send ──────────────────────────────────────────────────────
        try:
            msg     = build_message(row, subject_tpl, body_tpl)
            success = send_email(msg, email, dry_run=args.dry_run)
        except Exception as exc:
            log.error("  Error processing %s: %s", company, exc)
            success = False

        # ── update CSV status ─────────────────────────────────────────────────
        row["status"] = "sent" if success else "failed"
        if "notes" not in row:
            row["notes"] = ""
        row["notes"] = (row["notes"] + f" | Processed: {datetime.now():%Y-%m-%d %H:%M}").strip(" |")

        # Write after every email so progress is saved even if script is interrupted
        write_csv(rows, fieldnames)

    log.info("=" * 60)
    sent   = sum(1 for r in rows if r.get("status") == "sent")
    failed = sum(1 for r in rows if r.get("status") == "failed")
    log.info("  [DONE]  Finished!  Sent: %d  |  Failed: %d", sent, failed)
    log.info("=" * 60)


if __name__ == "__main__":
    main()
