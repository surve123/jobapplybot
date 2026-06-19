# ============================================================
#  config.py  -  EDIT THIS FILE BEFORE RUNNING THE BOT
# ============================================================
#
#  How to get your Gmail App Password:
#  1. Go to https://myaccount.google.com/security
#  2. Turn on 2-Step Verification
#  3. Go to https://myaccount.google.com/apppasswords
#  4. Create a new App Password for "Mail"
#  5. Paste the 16-character code below (spaces are fine)
# ============================================================

# --- YOUR GMAIL CREDENTIALS ---
SENDER_EMAIL   = "YOUR_EMAIL@gmail.com"
APP_PASSWORD   = "YOUR_APP_PASSWORD"             # 16-char Gmail App Password

# --- YOUR RESUME PDF PATH ---
# Point this to your latest resume PDF
RESUME_PATH = r"D:\download\Shreyas_Surve_Resume.pdf"

# --- YOUR PERSONAL SIGNATURE (appended to every email) ---
SIGNATURE = """
Best regards,
Shreyas Santosh Surve
+91-7507189204
shreyas.surve02@gmail.com
LinkedIn: https://linkedin.com/in/shreyas-surve
"""

# --- SMTP SETTINGS (no need to change for Gmail) ---
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
