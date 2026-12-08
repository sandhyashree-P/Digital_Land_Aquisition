"""Digital Land Acquisition and Compensation Management System - Flask Application."""

import os
from flask import Flask, flash, redirect, render_template, request, session, url_for
import mysql.connector
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from auth import (
    ROLE_LABELS,
    get_dashboard_url_for_role,
    login_required,
    role_required,
    validate_user_inputs,
)
from database.db import get_db_connection, load_env_file
from routes.cases import cases_bp
from routes.compensation import compensation_bp
from routes.lands import lands_bp
from routes.objections import objections_bp
from routes.projects import projects_bp

load_env_file()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-in-env")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.register_blueprint(projects_bp)
app.register_blueprint(lands_bp)
app.register_blueprint(cases_bp)
app.register_blueprint(compensation_bp)
app.register_blueprint(objections_bp)


@app.context_processor
def inject_globals():
    """Expose common constants to all Jinja2 templates."""
    return {"role_labels": ROLE_LABELS}


# ---------------------------------------------------------------------------
# Public & Authentication Routes (Module 1)
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/guide")
def guide():
    return render_template("guide.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(get_dashboard_url_for_role(session.get("role")))

    selected_role = ""
    username = ""

    if request.method == "POST":
        selected_role = request.form.get("role", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if selected_role not in ROLE_LABELS:
            flash("Please select a valid user role.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)

        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)

        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT id, full_name, username, password_hash, role, is_active
                FROM users
                WHERE username = %s
                """,
                (username,),
            )
            user = cursor.fetchone()
        except mysql.connector.Error:
            app.logger.exception("Database error while authenticating user")
            flash("Sign-in is temporarily unavailable because the database could not be reached.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)
        finally:
            if cursor is not None:
                cursor.close()
            if conn is not None:
                conn.close()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)

        if user["role"] != selected_role:
            flash("Selected role does not match this user account.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)

        if not user["is_active"]:
            flash("This account has been deactivated. Contact an Administrator.", "error")
            return render_template("login.html", selected_role=selected_role, username=username)

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]

        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(get_dashboard_url_for_role(user["role"]))

    return render_template("login.html", selected_role=selected_role, username=username)


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(get_dashboard_url_for_role(session.get("role")))

    form_data = {}
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {
            "full_name": full_name,
            "username": username,
            "email": email,
            "phone": phone,
        }

        errors = validate_user_inputs(full_name, username, email, phone, password, confirm_password)
        if not phone:
            errors.append("Phone number is required for property owner registration.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("register.html", form_data=form_data)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id FROM users WHERE username = %s OR email = %s",
                (username, email),
            )
            if cursor.fetchone():
                flash("Username or email is already registered.", "error")
                return render_template("register.html", form_data=form_data)

            # Property Owner self-registration always enforces role='owner'
            cursor.execute(
                """
                INSERT INTO users (full_name, username, email, phone, password_hash, role)
                VALUES (%s, %s, %s, %s, %s, 'owner')
                """,
                (full_name, username, email, phone, generate_password_hash(password)),
            )
            conn.commit()
        except mysql.connector.IntegrityError:
            flash("Username or email is already registered.", "error")
            return render_template("register.html", form_data=form_data)
        finally:
            cursor.close()
            conn.close()

        flash("Registration successful! Please log in as Property Owner.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form_data=form_data)


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Role-Based Dashboards (Module 1 & Module 8 Foundation)
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    return redirect(get_dashboard_url_for_role(session.get("role")))


def _fetch_system_stats(cursor):
    """Fetch system-wide summary statistics for Admin and Official dashboards."""
    cursor.execute("SELECT COUNT(*) AS cnt FROM acquisition_projects")
    total_projects = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM land_records")
    total_lands = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM land_records WHERE verification_status = 'Pending'")
    pending_verifications = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM land_records WHERE verification_status = 'Verified'")
    completed_verifications = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM objections")
    total_objections = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM objections WHERE status IN ('Pending', 'Under Review')")
    pending_objections = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM compensation")
    total_compensation = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM users")
    total_users = cursor.fetchone()["cnt"]

    return {
        "total_projects": total_projects,
        "total_lands": total_lands,
        "pending_verifications": pending_verifications,
        "completed_verifications": completed_verifications,
        "total_objections": total_objections,
        "pending_objections": pending_objections,
        "total_compensation": total_compensation,
        "total_users": total_users,
    }


def _fetch_recent_updates(cursor, owner_user_id=None, limit=6):
    """Fetch recent case status updates, optionally scoped to a property owner."""
    query = """
        SELECT h.land_record_id, h.previous_status, h.new_status, h.remarks, h.changed_at,
               l.survey_number, l.owner_name,
               p.project_name,
               u.full_name AS updated_by_name
        FROM case_status_history h
        JOIN land_records l ON h.land_record_id = l.id
        JOIN acquisition_projects p ON l.project_id = p.id
        LEFT JOIN users u ON h.updated_by = u.id
    """
    params = []
    if owner_user_id is not None:
        query += " WHERE l.owner_user_id = %s"
        params.append(owner_user_id)
    query += " ORDER BY h.changed_at DESC, h.id DESC LIMIT %s"
    params.append(limit)
    cursor.execute(query, tuple(params))
    return cursor.fetchall()


@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        stats = _fetch_system_stats(cursor)
        recent_updates = _fetch_recent_updates(cursor)
    finally:
        cursor.close()
        conn.close()
    return render_template("admin/dashboard.html", stats=stats, recent_updates=recent_updates)


@app.route("/official/dashboard")
@role_required("official")
def official_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        stats = _fetch_system_stats(cursor)
        recent_updates = _fetch_recent_updates(cursor)
    finally:
        cursor.close()
        conn.close()
    return render_template("official/dashboard.html", stats=stats, recent_updates=recent_updates)


@app.route("/owner/dashboard")
@role_required("owner")
def owner_dashboard():
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(DISTINCT project_id) AS cnt FROM land_records WHERE owner_user_id = %s", (user_id,))
        my_projects = cursor.fetchone()["cnt"]

        cursor.execute("SELECT COUNT(*) AS cnt FROM land_records WHERE owner_user_id = %s", (user_id,))
        my_lands = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM land_records WHERE owner_user_id = %s AND verification_status = 'Pending'",
            (user_id,),
        )
        pending_verifications = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM land_records WHERE owner_user_id = %s AND verification_status = 'Verified'",
            (user_id,),
        )
        completed_verifications = cursor.fetchone()["cnt"]

        cursor.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM compensation c
            JOIN land_records l ON c.land_record_id = l.id
            WHERE l.owner_user_id = %s
            """,
            (user_id,),
        )
        my_compensation = cursor.fetchone()["cnt"]

        cursor.execute("SELECT COUNT(*) AS cnt FROM objections WHERE submitted_by = %s", (user_id,))
        my_objections = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM objections WHERE submitted_by = %s AND status IN ('Pending', 'Under Review')",
            (user_id,),
        )
        my_pending_objections = cursor.fetchone()["cnt"]

        recent_updates = _fetch_recent_updates(cursor, owner_user_id=user_id)
    finally:
        cursor.close()
        conn.close()

    stats = {
        "my_projects": my_projects,
        "my_lands": my_lands,
        "pending_verifications": pending_verifications,
        "completed_verifications": completed_verifications,
        "my_compensation": my_compensation,
        "my_objections": my_objections,
        "my_pending_objections": my_pending_objections,
    }
    return render_template("owner/dashboard.html", stats=stats, recent_updates=recent_updates)


# ---------------------------------------------------------------------------
# Administrator User & Official Management
# ---------------------------------------------------------------------------

@app.route("/admin/users")
@role_required("admin")
def admin_users():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, full_name, username, email, phone, role, is_active, created_at
            FROM users
            ORDER BY id ASC
            """
        )
        users = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/add", methods=["GET", "POST"])
@role_required("admin")
def admin_add_user():
    form_data = {}
    if request.method == "POST":
        role = request.form.get("role", "").strip()
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {
            "role": role,
            "full_name": full_name,
            "username": username,
            "email": email,
            "phone": phone,
        }

        errors = validate_user_inputs(full_name, username, email, phone, password, confirm_password)
        if role not in ROLE_LABELS:
            errors.append("Please select a valid role.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("admin/add_user.html", form_data=form_data)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id FROM users WHERE username = %s OR email = %s",
                (username, email),
            )
            if cursor.fetchone():
                flash("Username or email already exists.", "error")
                return render_template("admin/add_user.html", form_data=form_data)

            cursor.execute(
                """
                INSERT INTO users (full_name, username, email, phone, password_hash, role)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (full_name, username, email, phone or None, generate_password_hash(password), role),
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

        flash(f"User '{username}' ({ROLE_LABELS[role]}) created successfully.", "success")
        return redirect(url_for("admin_users"))

    return render_template("admin/add_user.html", form_data=form_data)


@app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def admin_toggle_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot deactivate your own active administrator account.", "error")
        return redirect(url_for("admin_users"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, username, is_active FROM users WHERE id = %s", (user_id,))
        target = cursor.fetchone()
        if not target:
            flash("User not found.", "error")
            return redirect(url_for("admin_users"))

        new_status = not bool(target["is_active"])
        cursor.execute("UPDATE users SET is_active = %s WHERE id = %s", (new_status, user_id))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    state_label = "activated" if new_status else "deactivated"
    flash(f"User '{target['username']}' has been {state_label}.", "success")
    return redirect(url_for("admin_users"))


# ---------------------------------------------------------------------------
# Compatibility Redirect for /records -> /lands/
# ---------------------------------------------------------------------------

@app.route("/records")
@login_required
def records():
    return redirect(url_for("lands.list_lands"))


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def page_not_found(_error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    is_dev = os.environ.get("APP_ENV", "development").lower() == "development"
    debug_mode = os.environ.get("FLASK_DEBUG", "true" if is_dev else "false").lower() == "true"
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=debug_mode)
