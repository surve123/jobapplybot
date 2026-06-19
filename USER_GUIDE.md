# 🚀 JobApplyBot – Quick User Guide

JobApplyBot is an automated system that schedules and sends your resume to HR managers using your own Gmail account.

---

## 🛠️ Step 1: Account Setup (One-time)

1. **Register/Login**: Open the website and create a new user account.
2. **Get a Gmail App Password**:
   * Go to your [Google Account Settings](https://myaccount.google.com/).
   * Navigate to **Security** and enable **2-Step Verification**.
   * Search for **App Passwords** or go directly to [Google App Passwords](https://myaccount.google.com/apppasswords).
   * Create a new App Password (name it "JobApplyBot"). Copy the **16-character code** that Google generates.
3. **Configure Settings**: Go to **Settings** in the navbar:
   * Enter your Gmail address in **Sender Email**.
   * Paste the 16-character **App Password** (without spaces).
   * Upload your **Resume PDF**.
   * Write your email template (Subject and Body) and Signature.
   * Click **Save**.

---

## 📂 Step 2: Adding Job Applications

You can add job details in two ways:

### Option A: Add Manually
* Click **Add Application** on the dashboard.
* Enter the Company Name, Job Title, and HR Email.
* Set the date and time if you want to schedule it for later.

### Option B: Bulk CSV Upload
* Click **Upload CSV** and select a file.
* Your CSV file must have the following column headers:
  ```csv
  Company Name, HR Contact Person, HR Email, Job Title, Key Skills Required, Job Link, Application Date, Application Time
  ```

---

## ✉️ Step 3: Previewing & Sending Emails

* **Preview**: Click the **Preview** button next to any application to check how the email body and signature look before sending.
* **Instant Send**: Click **Send Now** to email the HR contact immediately.
* **Auto Send (Scheduled)**: If you set an **Application Date** (e.g., `2026-06-20`) and **Time** (e.g., `09:30`), the backend scheduler will automatically send the email at that exact time!
