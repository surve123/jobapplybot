# 🤖 JobApplyBot — Comprehensive User Manual & Guide

Welcome to the **JobApplyBot** User Manual! This application is a full-stack, multi-user automated platform designed to send personalized job applications (with PDF resumes attached) to HR contacts at scheduled times.

---

## 📌 Table of Contents
1. [Overview & Architecture](#-overview--architecture)
2. [One-Time Setup & Configuration](#-one-time-setup--configuration)
   * [Step 1: Gmail App Password](#step-1-gmail-app-password)
   * [Step 2: Database Setup (PostgreSQL)](#step-2-database-setup-postgresql)
3. [Running the Application](#-running-the-application)
   * [Quick Running in VS Code](#quick-running-in-vs-code)
   * [Manual Terminal Running](#manual-terminal-running)
4. [Using the Web Application UI](#-using-the-web-application-ui)
   * [1. Registration & Authentication](#1-registration--authentication)
   * [2. Setting Up SMTP & Resume](#2-setting-up-smtp--resume)
   * [3. Managing Email Templates](#3-managing-email-templates)
   * [4. Managing Applications & Bulk CSV Import](#4-managing-applications--bulk-csv-import)
5. [CSV Format & Column Definition](#-csv-format--column-definition)
6. [How the Scheduler Works](#-how-the-scheduler-works)
7. [Troubleshooting Guide](#-troubleshooting-guide)

---

## 🔍 Overview & Architecture

JobApplyBot is divided into three main components:
1. **Frontend (React)**: A modern, responsive user interface built to manage applications, edit templates, upload resumes, and configure settings.
2. **Backend (Flask)**: A REST API that handles user authorization, CRUD operations for applications, database storage for resumes, and settings configuration.
3. **Database (PostgreSQL)**: Stores user login credentials, application logs, email templates, SMTP settings, and the PDF resume binary blob directly.
4. **Background Worker (APScheduler)**: Automatically checks the database every 60 seconds to find applications whose scheduled dates/times have arrived and sends them out.

```mermaid
graph TD
    A[React Frontend] -->|REST API| B[Flask Backend]
    B -->|SQLAlchemy| C[(PostgreSQL Database)]
    B -->|APScheduler| D[Background Scheduler]
    D -->|SMTP Protocol| E[Gmail / SMTP Server]
    E -->|Personalized Email| F[HR Recipient]
```

---

## ⚙️ One-Time Setup & Configuration

### Step 1: Gmail App Password
To send emails from your personal Gmail address automatically, Google requires an **App Password** instead of your usual login password:
1. Go to your [Google Account Settings](https://myaccount.google.com/).
2. Select **Security** from the left navigation panel.
3. Under *How you sign in to Google*, make sure **2-Step Verification** is turned **ON**.
4. Search for or go to **App passwords** (or [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)).
5. Enter a name (e.g. `JobApplyBot`), click **Create**, and copy the **16-character password** displayed on the screen.
6. Save this password. You will paste it into the Web UI settings later.

### Step 2: Database Setup (PostgreSQL)
Ensure your PostgreSQL database is running locally:
* By default, the application uses: `postgresql+psycopg2://postgres:root@localhost:5432/jobapplybot`.
* If your local database username, password, host, or port are different, you can set the `DATABASE_URL` environment variable:
  ```powershell
  $env:DATABASE_URL="postgresql+psycopg2://YOUR_USER:YOUR_PASSWORD@localhost:5432/YOUR_DB"
  ```
* On startup, Flask will automatically create the required database tables if they do not exist.

---

## 🚀 Running the Application

### Quick Running in VS Code
We have configured VS Code configurations. In the **Run & Debug** pane (Ctrl+Shift+D):
1. Select **Launch Full Stack (Chrome)** or **Launch Full Stack (Edge)**.
2. Press **F5**.
This will start both backend & frontend and open your browser automatically.

### Manual Terminal Running
Open two terminal tabs in VS Code:

* **Terminal 1 (Backend):**
  ```powershell
  venv\Scripts\activate
  python backend/app.py
  ```
* **Terminal 2 (Frontend):**
  ```powershell
  cd frontend
  npm start
  ```

---

## 🖥️ Using the Web Application UI

### 1. Registration & Authentication
When you open `http://localhost:3000`, you will see the **Auth Wall**:
* Click **Register Here** to create a new user.
* Logging in registers a session token (`JWT`) in your browser. All of your uploaded data, configuration settings, and resumes are strictly **isolated** and invisible to other users.

### 2. Setting Up SMTP & Resume
Before sending any emails, expand the **User Configuration & SMTP Settings** card:
1. **Sender Email**: Enter your Gmail address (e.g. `shreyas.surve02@gmail.com`).
2. **App Password**: Paste your 16-character Gmail app password.
3. **Signature**: Customize the text signature that will append to every email.
4. **Choose PDF Resume**: Select your latest PDF resume. It will be uploaded directly into the PostgreSQL database, meaning you don't have to keep local files in place!
5. Click **Save Settings**.

### 3. Managing Email Templates
Under the **Email Template** card:
* Design your subject and email body. You can use placeholder tags matching the CSV headings.
* **Available Placeholders**:
  * `{company_name}`: Extracted from application info.
  * `{hr_name}`: HR name.
  * `{job_title}`: The role you are applying for.
  * `{job_description_keywords}`: The core skills to highlight.
  * `{signature}`: The signature configured in your settings.
* Click **Save Template**.

### 4. Managing Applications & Bulk CSV Import
* **Add a Single Application**: Click **➕ Add Job** to insert a single contact.
* **Import from CSV**: Drag and drop your `.csv` file into the upload zone to bulk-insert job rows into the database.
* **Send Due**: Send all applications whose scheduled time has already passed.
* **Send All Now**: Force-send all pending applications immediately, bypassing the scheduled date.
* **Send One**: Run a test or manually trigger a send for a single target.

---

## 📋 CSV Format & Column Definition

Your `applications.csv` must align with the database columns. Here is a breakdown of the headers:

| Header Name | Type / Format | Example Value | Description |
|---|---|---|---|
| **S.No** | Integer | `1` | Serial number (optional). |
| **Company Name** | String | `Razorpay` | Name of the target company. |
| **HR Contact Person** | String | `Hiring Manager` | Recipient name (e.g., `HR Team` or actual name). |
| **HR Email** | String (Email) | `jobs@razorpay.com` | Email address to send the resume to. |
| **Job Title** | String | `Java Developer` | The exact job title (fills `{job_title}`). |
| **Key Skills Required** | String | `Spring Boot, MySQL` | Fills `{job_description_keywords}`. |
| **Job Portal/Source** | String | `LinkedIn` | Optional reference where you found the job. |
| **Application Date** | Date (YYYY-MM-DD) | `2026-06-19` | The date scheduled to send the email. |
| **Application Time** | Time (HH:MM) | `09:00` | The time scheduled to send (24-hour clock). |
| **Status** | String | `pending` | Must be `pending` to trigger the scheduler. |
| **Job Link** | String (URL) | `https://...` | Optional reference link. |
| **Follow-up Date** | Date | `2026-06-26` | Optional. |
| **Remarks** | String | `Referral request` | Optional notes. |

> 💡 **Tip**: Make sure `Status` is set to `pending` in the CSV. Sent items will display a status of `sent`, and failed ones will show `failed`.

---

## ⏰ How the Scheduler Works

The bot features a background scheduler (`scheduler.py`) that runs automatically inside Flask:
1. Every **60 seconds**, the scheduler queries the database.
2. It fetches all applications that meet these conditions:
   * `status` is `pending`
   * `apply_date` and `apply_time` are in the past relative to the current local server time.
3. For each due job, it loads the corresponding user's SMTP credentials, templates, and PDF resume from the database.
4. It compiles the template, attaches the resume binary, logs into Gmail, and delivers the email.
5. Upon successful delivery, the status is updated to `sent`. If it fails, the status changes to `failed` and the exception is logged in the `remarks` column.

---

## 🛠️ Troubleshooting Guide

### ❌ Gmail fails to authenticate (Error: Authentication Failed / 535)
* **Check App Password**: Ensure you are using the 16-character **App Password**, not your account password.
* **Spaces**: App passwords are shown with spaces (e.g., `gvlk lanb unfd qzww`). The backend strips spaces automatically, but verify you copied the code correctly.
* **2-Step Verification**: Confirm that 2-Step Verification is active on your Google account.

### ❌ Database tables do not update or app fails to connect
* **PostgreSQL Service**: Ensure PostgreSQL is running.
* **Credentials**: Make sure the password and port in your database URL match your Postgres server configuration.
* **Database Existence**: Ensure the database (by default, `jobapplybot`) is created in PostgreSQL before running the app. Flask will create the tables inside it, but the database itself must exist.

### ❌ Port collisions (Port 5000 or 3000 already in use)
* **Backend**: If port 5000 is occupied, you can modify `app.run(..., port=5000)` inside [backend/app.py](file:///c:/Users/Shreyas/Documents/JobApplyBot/backend/app.py) to another port (e.g., `5001`). Note: Remember to update the API base URL in your React frontend as well.
* **Frontend**: If port 3000 is busy, React will ask to run on another port automatically. Click `y` when prompted in the terminal.

---

*For additional code modifications or feature requests, feel free to ask! Good luck with your job search!* 🚀
