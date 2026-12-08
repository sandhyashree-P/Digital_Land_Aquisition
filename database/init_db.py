"""Initialize the digital_land_acquisition database, tables, and fictional sample data."""

from getpass import getpass
import os
from pathlib import Path
import sys
import mysql.connector
from werkzeug.security import generate_password_hash

from database.db import get_db_connection, load_env_file

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


def _ensure_password_loaded():
    """Ensure DB_PASSWORD is available via .env/environment, or prompt the user safely."""
    load_env_file()
    if not os.environ.get("DB_PASSWORD") and not os.environ.get("MYSQLPASSWORD"):
        os.environ["DB_PASSWORD"] = getpass("Enter your MySQL password for user 'root' (or configured DB_USER): ")


def execute_schema(conn, include_db_create=True):
    """Execute SQL statements from schema.sql to create the database and all tables."""
    sql_text = SCHEMA_FILE.read_text(encoding="utf-8")
    statements = []
    current = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current)
            upper_stmt = stmt.strip().upper()
            if not include_db_create and (
                upper_stmt.startswith("CREATE DATABASE") or upper_stmt.startswith("USE ")
            ):
                current = []
                continue
            statements.append(stmt)
            current = []

    cursor = conn.cursor()
    try:
        for stmt in statements:
            cursor.execute(stmt)
        conn.commit()
    finally:
        cursor.close()


def seed_sample_data(conn):
    """Insert fictional sample users, projects, land records, compensation, objections, and history."""
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS cnt FROM users")
        if cursor.fetchone()["cnt"] > 0:
            print("Sample data already exists (users table is non-empty). Skipping seed.")
            return

        users = [
            ("System Administrator", "admin", "admin@landacq.local", "9000000001", generate_password_hash("Admin@123"), "admin"),
            ("Asha Rao (Land Officer)", "official1", "official1@landacq.local", "9000000002", generate_password_hash("Official@123"), "official"),
            ("Ramesh Kumar", "owner1", "owner1@example.local", "9000000003", generate_password_hash("Owner@123"), "owner"),
            ("Meena Devi", "owner2", "owner2@example.local", "9000000004", generate_password_hash("Owner@123"), "owner"),
        ]
        cursor.executemany(
            """
            INSERT INTO users (full_name, username, email, phone, password_hash, role)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            users,
        )

        cursor.execute("SELECT id, username FROM users")
        user_map = {row["username"]: row["id"] for row in cursor.fetchall()}

        projects = [
            (
                "Greenfield Ring Road Phase I",
                "Four-lane peripheral bypass road connecting eastern and northern corridors.",
                "North Valley Sector",
                "2026-06-15",
                user_map["official1"],
            ),
            (
                "Suburban Rail Link Extension",
                "Electrified double-track railway corridor for commuter transit.",
                "Silver Creek Zone",
                "2026-08-01",
                user_map["official1"],
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO acquisition_projects (project_name, project_description, location, project_date, created_by)
            VALUES (%s, %s, %s, %s, %s)
            """,
            projects,
        )

        cursor.execute("SELECT id, project_name FROM acquisition_projects")
        proj_map = {row["project_name"]: row["id"] for row in cursor.fetchall()}

        land_records = [
            (
                "SY-101/A", 2.50, "Acres", "Kaveripura", "North Taluk", "Sample District",
                "Ramesh Kumar", "9000000003 / owner1@example.local", user_map["owner1"],
                proj_map["Greenfield Ring Road Phase I"], "Verified",
                "Survey boundaries and title documents verified during field inspection.",
                user_map["official1"], "2026-09-10 11:30:00", "Compensation", user_map["official1"],
            ),
            (
                "SY-204/B", 1.75, "Acres", "Belavadi", "East Taluk", "Sample District",
                "Meena Devi", "9000000004 / owner2@example.local", user_map["owner2"],
                proj_map["Suburban Rail Link Extension"], "Pending",
                "Awaiting revenue sketch confirmation.",
                None, None, "Verification", user_map["official1"],
            ),
            (
                "SY-312/C", 0.90, "Acres", "Kaveripura", "North Taluk", "Sample District",
                "Ramesh Kumar", "9000000003 / owner1@example.local", user_map["owner1"],
                proj_map["Suburban Rail Link Extension"], "Verified",
                "Verified against village revenue register.",
                user_map["official1"], "2026-10-02 15:00:00", "Assessment", user_map["official1"],
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO land_records (
                survey_number, land_area, area_unit, village, taluk, district,
                owner_name, contact_details, owner_user_id, project_id,
                verification_status, verification_remarks, verified_by, verified_at,
                case_status, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            land_records,
        )

        cursor.execute("SELECT id, survey_number FROM land_records")
        land_map = {row["survey_number"]: row["id"] for row in cursor.fetchall()}

        cursor.execute(
            """
            INSERT INTO compensation (land_record_id, estimated_amount, approved_amount, assessment_date, remarks, assessed_by)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                land_map["SY-101/A"],
                1850000.00,
                1925000.00,
                "2026-09-20",
                "Includes standard statutory solatium and standing crop allowance.",
                user_map["official1"],
            ),
        )

        cursor.execute(
            """
            INSERT INTO objections (land_record_id, submitted_by, description, status, official_response, reviewed_by, reviewed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                land_map["SY-312/C"],
                user_map["owner1"],
                "Requesting re-measurement of the eastern boundary near the irrigation channel.",
                "Under Review",
                "Field surveyor scheduled for re-measurement next week.",
                user_map["official1"],
                "2026-10-12 10:15:00",
            ),
        )

        history_rows = [
            (land_map["SY-101/A"], None, "Notification", "Initial acquisition notice issued.", user_map["official1"]),
            (land_map["SY-101/A"], "Notification", "Verification", "Submitted for field verification.", user_map["official1"]),
            (land_map["SY-101/A"], "Verification", "Assessment", "Documents verified; moved to valuation assessment.", user_map["official1"]),
            (land_map["SY-101/A"], "Assessment", "Compensation", "Compensation approved and recorded.", user_map["official1"]),
            (land_map["SY-204/B"], None, "Notification", "Initial acquisition notice issued.", user_map["official1"]),
            (land_map["SY-204/B"], "Notification", "Verification", "Queued for field verification.", user_map["official1"]),
            (land_map["SY-312/C"], None, "Notification", "Initial acquisition notice issued.", user_map["official1"]),
            (land_map["SY-312/C"], "Notification", "Verification", "Submitted for verification.", user_map["official1"]),
            (land_map["SY-312/C"], "Verification", "Assessment", "Moved to valuation assessment.", user_map["official1"]),
        ]
        cursor.executemany(
            """
            INSERT INTO case_status_history (land_record_id, previous_status, new_status, remarks, updated_by)
            VALUES (%s, %s, %s, %s, %s)
            """,
            history_rows,
        )

        conn.commit()
        print("Fictional sample data inserted successfully.")
    finally:
        cursor.close()


def main():
    _ensure_password_loaded()
    db_name = os.environ.get("DB_NAME", "digital_land_acquisition")
    is_default_db = db_name == "digital_land_acquisition"

    if is_default_db:
        try:
            server_conn = get_db_connection(use_database=False)
        except mysql.connector.Error as err:
            print(f"MySQL connection failed: {err}")
            sys.exit(1)

        try:
            execute_schema(server_conn, include_db_create=True)
            print(f"Database '{db_name}' and all 6 tables verified/created.")
        finally:
            server_conn.close()

    try:
        db_conn = get_db_connection(use_database=True)
    except mysql.connector.Error as err:
        print(f"MySQL connection to '{db_name}' failed: {err}")
        sys.exit(1)

    try:
        if not is_default_db:
            execute_schema(db_conn, include_db_create=False)
            print(f"All 6 tables verified/created inside '{db_name}'.")
        seed_sample_data(db_conn)
    finally:
        db_conn.close()

    print("Database initialization complete.")


if __name__ == "__main__":
    main()
