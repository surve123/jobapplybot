# 🤖 Job Application Bot — Shreyas Surve

Automatically sends your resume to multiple companies on a **scheduled time**, directly from your CSV file.

---

## 📁 Project Structure

```
JobApplyBot/
│
├── config.py                  ← ⚠️  YOUR CREDENTIALS (edit this first!)
├── applications.csv           ← Your job targets list
├── email_template.txt         ← Email body with smart placeholders
├── send_bulk_applications.py  ← Main bot (run this)
└── README.md                  ← This file
```

---

## ⚙️ Setup (One-time, 5 minutes)

### Step 1 — Get Your Gmail App Password
1. Go to [myaccount.google.com/security](https://myaccount.google.com/security)
2. Enable **2-Step Verification**
3. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
4. Create a new App Password → choose **Mail**
5. Copy the 16-character code

### Step 2 — Edit `config.py`
```python
SENDER_EMAIL = "shreyas.surve02@gmail.com"
APP_PASSWORD = "abcd efgh ijkl mnop"   # ← paste your App Password here
RESUME_PATH  = r"D:\download\Shreyas_Surve_Resume.pdf"
```

### Step 3 — Install Python (if not already)
Download from [python.org](https://python.org) — Python 3.10 or newer.
No extra packages needed — uses only built-in Python libraries.

---

## 📋 Adding Jobs to applications.csv

Open `applications.csv` in Excel or any text editor. Add one row per company:

| Column | Example | Description |
|---|---|---|
| `company_name` | TCS Digital | Company name |
| `hr_name` | HR Team | Name for greeting (use "Hiring Manager" if unknown) |
| `hr_email` | hr@tcs.com | Recipient email |
| `job_title` | Java Developer | Exact job title |
| `job_description_keywords` | Spring Boot, Kafka, MySQL | Keywords from the JD (auto-filled in email) |
| `apply_date` | 2026-06-19 | Date to send (YYYY-MM-DD format) |
| `apply_time` | 09:00 | Time to send (HH:MM, 24-hour) |
| `status` | pending | Leave as **pending** — bot updates this automatically |
| `notes` | Found on LinkedIn | Any notes for yourself |

> 💡 **Tip**: Copy JD keywords from the job posting into `job_description_keywords` — the bot inserts them directly into the email so each application feels tailored.

---

## 🚀 Running the Bot

Open a terminal in the `JobApplyBot` folder:

```powershell
# Normal mode — sends emails at scheduled times in the CSV
python send_bulk_applications.py

# Send ALL pending emails RIGHT NOW (ignore schedule)
python send_bulk_applications.py --now

# Preview emails without actually sending (safe test)
python send_bulk_applications.py --dry-run

# Save all output to application_log.txt as well
python send_bulk_applications.py --log

# Combine flags
python send_bulk_applications.py --now --dry-run --log
```

---

## 📧 How the Email Template Works

`email_template.txt` uses `{placeholders}` that match CSV column names:

| Placeholder | Filled with |
|---|---|
| `{company_name}` | Company name from CSV |
| `{hr_name}` | HR contact name from CSV |
| `{job_title}` | Job title from CSV |
| `{job_description_keywords}` | Keywords from CSV |
| `{signature}` | Your signature from `config.py` |

You can **edit the template** freely. Just keep the first line as:
```
Subject: Your Subject Line with {job_title} placeholder
```

---

## 🔄 Status Tracking

The bot automatically updates the `status` column in your CSV:

| Status | Meaning |
|---|---|
| `pending` | Not yet sent — bot will process this row |
| `sent` | ✅ Email delivered successfully |
| `failed` | ❌ Error occurred — check the log |

To re-send a failed email, change its status back to `pending`.

---

## 💡 Tips

- **Customize per JD**: Change `job_description_keywords` per row to make each email feel personalized
- **Best time to send**: 9:00–10:30 AM gets the highest open rates for job applications  
- **Multiple resumes**: Change `RESUME_PATH` in `config.py` before a send batch
- **Backup your CSV**: The bot modifies it in place — keep a copy before big batches

---

## ⚠️ Important Notes

- Gmail has a daily limit of ~500 emails/day for free accounts
- Do not share `config.py` — it contains your App Password
- Add `.gitignore` with `config.py` if you push this to GitHub
