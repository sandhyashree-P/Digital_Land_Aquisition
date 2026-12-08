# Digital Land Acquisition and Compensation Management System

A full-stack web application built with **Python (Flask)**, **MySQL**, **HTML**, **CSS**, and **JavaScript** to digitize private land acquisition for public infrastructure projects such as roads, railways, and civic facilities.

---

## Key Features

- **Authentication & Role-Based Access Control (RBAC)**
  - Secure password hashing via `werkzeug.security` (`generate_password_hash` / `check_password_hash`)
  - Session-based authentication with backend `@login_required` and `@role_required(...)` guards
  - Dedicated dashboards and permissions for **Administrator**, **Government Official**, and **Property Owner**
  - Property Owner self-registration and Administrator user/official management
- **Acquisition Project Management**
  - Create, view, search, edit, and safely delete public acquisition projects
  - View linked land parcels per project
- **Land & Owner Management**
  - Store survey number, land area & unit, village, taluk, district, owner name, contact details, linked owner account, and project
  - Search and filter by project, verification status, case stage, or keywords
  - Duplicate prevention (`survey_number` + `village` + `project_id`)
- **Land Verification**
  - Review land records and set status to `Pending`, `Verified`, or `Rejected` with remarks, verifier, and timestamp
- **Case Status Tracking & Audit History**
  - Track every parcel across four stages: **Notification → Verification → Assessment → Compensation**
  - Full audit log (`case_status_history`) recording previous stage, new stage, remarks, timestamp, and updating user
- **Compensation Management**
  - Record and update estimated compensation, approved compensation, assessment date, and remarks
  - Scoped view so Property Owners see compensation only for their own parcels
- **Objection Management**
  - Property Owners can submit objections on their assigned parcels and track status and official responses
  - Government Officials can review and update objections (`Pending`, `Under Review`, `Resolved`, `Rejected`)

---

## Technology Stack

- **Backend**: Python, Flask (`3.1.3`)
- **Database**: MySQL (`digital_land_acquisition`)
- **Database Driver**: `mysql-connector-python` (`26.10.0`)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (Jinja2 templates)

---

## Project Structure

```text
Digital_Land_Acquisition/
├── app.py                     # Main Flask application, auth, dashboards, admin user routes
├── auth.py                    # Session decorators, RBAC guards, input validation helpers
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variable template
├── .gitignore
├── database/
│   ├── __init__.py
│   ├── db.py                  # .env loader & MySQL connection helper
│   ├── schema.sql             # Database & 6-table schema creation script
│   └── init_db.py             # Initializes schema & seeds fictional sample data
├── routes/
│   ├── __init__.py
│   ├── projects.py            # Acquisition project management Blueprint (/projects)
│   ├── lands.py               # Land/owner management & verification Blueprint (/lands)
│   ├── cases.py               # Case status tracking & history Blueprint (/cases)
│   ├── compensation.py        # Compensation management Blueprint (/compensation)
│   └── objections.py          # Objection submission & review Blueprint (/objections)
├── static/
│   ├── css/style.css          # Responsive navy-blue, white & light-grey government theme
│   └── js/main.js             # Mobile menu toggle, alert dismiss, password check
└── templates/
    ├── base.html
    ├── index.html
    ├── login.html
    ├── register.html
    ├── _recent_updates.html
    ├── 403.html
    ├── 404.html
    ├── admin/
    │   ├── dashboard.html
    │   ├── users.html
    │   └── add_user.html
    ├── official/
    │   └── dashboard.html
    ├── owner/
    │   └── dashboard.html
    ├── projects/
    │   ├── list.html
    │   ├── form.html
    │   └── detail.html
    ├── lands/
    │   ├── list.html
    │   ├── form.html
    │   ├── detail.html
    │   └── verify.html
    ├── cases/
    │   ├── list.html
    │   └── update.html
    ├── compensation/
    │   ├── list.html
    │   ├── select_land.html
    │   └── form.html
    └── objections/
        ├── list.html
        ├── submit.html
        ├── detail.html
        └── review.html
```

---

## Prerequisites (Windows 11)

- **Python 3.10+** installed and added to `PATH`
- **MySQL Server 8.x** running locally on port `3306`
- **Visual Studio Code** (recommended)

---

## Local Setup & Installation

1. **Open the project folder in VS Code PowerShell:**
   ```powershell
   cd C:\Users\ACER\Documents\Digital_Land_Acquisition
   ```

2. **(Optional) Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` and set your local values:
   ```env
   FLASK_SECRET_KEY=replace-with-a-long-random-secret-key
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   DB_NAME=digital_land_acquisition
   ```

5. **Create the MySQL database, tables, and fictional sample data:**
   ```powershell
   python -m database.init_db
   ```
   *(Alternatively, you can run [database/schema.sql](database/schema.sql) directly in MySQL Workbench, then run `python -m database.init_db` to insert sample records.)*

6. **Run the Flask web application:**
   ```powershell
   python app.py
   ```
   Open your browser to `http://127.0.0.1:5000/`.

## Railway Deployment

For a Railway deployment using its MySQL service:

1. Add a MySQL service to the Railway project and make its variables available to the web service. The app accepts Railway's `MYSQLHOST`, `MYSQLPORT`, `MYSQLUSER`, `MYSQLPASSWORD`, and `MYSQLDATABASE` variables. If you use `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, or `DB_NAME` instead, those take precedence.
2. Set `FLASK_SECRET_KEY` in the web service to a long, random value.
3. Initialize the schema and sample accounts once against that same database by running `python -m database.init_db` from the web service environment (or from another environment configured to connect to the Railway database). The web app does not initialize or seed the database automatically.
4. Sign in with an account present in that database. The sample accounts below are created by the initialization command only when the `users` table is empty; if users already exist, use those credentials instead.

Do not use the documented sample passwords for a public production deployment; create secure accounts and change default credentials.

---

## Fictional Sample Accounts (For Testing)

| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `Admin@123` | View stats, manage users/officials, monitor all projects, lands, compensation, cases, and objections |
| **Government Official** | `official1` | `Official@123` | Create/manage projects, land records, verifications, case stages, compensation, and objection reviews |
| **Property Owner** | `owner1` | `Owner@123` | View own land records, affected projects, case progress, compensation, and submit/track objections |
| **Property Owner** | `owner2` | `Owner@123` | View own land record (`SY-204/B`), case progress, and submit/track objections |

> **Security Note:** Change default passwords before deploying beyond local academic testing, and never commit `.env` to version control.

---

## Future Enhancements

- GIS map integration for visual parcel boundaries
- Automated SMS / email notifications on verification and compensation updates
- Tamper-evident audit ledger (e.g., blockchain anchoring) for acquisition records