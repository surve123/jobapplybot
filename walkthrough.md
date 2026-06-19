# Walkthrough - Multi-User Support & Resume DB Storage

We have successfully updated the **JobApplyBot** to support multiple, completely isolated users, letting each user manage their own job application logs, templates, custom SMTP configurations, and PDF resumes directly inside the PostgreSQL database (ideal for free hosting).

---

## 🚀 Key Achievements

1. **User Authentication & Isolation:**
   * Built registration and login endpoints with password hashing using `werkzeug.security`.
   * Configured API endpoints using JSON Web Tokens (`pyjwt`) so that requests are secure and isolated.
   * Created a frontend **Auth Wall** so users can sign up and log in.

2. **Per-User Configuration & Templates:**
   * Standard SMTP settings and email signatures are now stored in the database per-user rather than globally in `config.py`.
   * Email subject and body templates are saved in the database for each user.

3. **Database-Backed PDF Resume Uploads:**
   * Replaced the text input for local file paths with a file upload button.
   * Resumes are uploaded as binary blobs directly to the Postgres database, eliminating local file system dependencies.

4. **Robust Automated Scheduler:**
   * Refactored `scheduler.py` to process due applications by mapping them to their corresponding owner's database configurations.

---

## 🛠️ Verification Steps (How to Test)

> [!IMPORTANT]
> Since we added new database tables and modified the schema, **you must restart your Flask backend** in the VS Code terminal to load the fresh database structures.

### Step 1: Start the Backend & Frontend
1. In your first terminal tab, run:
   ```powershell
   python backend/app.py
   ```
2. In your second terminal tab, run:
   ```powershell
   cd frontend
   npm start
   ```

### Step 2: Test User Registration & Login
1. Open `http://localhost:3000` in your web browser. You should be greeted by the new **Sign In** screen.
2. Click **Don't have an account? Register Here** and create a new test user account.
3. Log in with the newly created account.

### Step 3: Configure Settings & Upload Resume
1. Expand the **User Configuration & SMTP Settings** card.
2. Set your email configurations (Gmail address, App Password, signature).
3. Click **📎 Choose PDF Resume** and upload your resume PDF. Verify the UI updates to show the filename and a green checkmark `✅ Uploaded: your_resume.pdf`.
4. Click **Save Settings**.

### Step 4: Configure Email Template
1. Expand **Email Template** and customize the subject/body.
2. Click **Save Template**.

### Step 5: Test Applications
1. Click **➕ Add Job** and create a test application (set the scheduled time a few minutes in the future, or set it to immediate).
2. Click **📨 Send Now** or **⏰ Send Due** to verify the email sends successfully with your uploaded PDF resume attached.
3. Log out and register a **second user account**. Verify that the applications, templates, and settings of the first user are not visible.
