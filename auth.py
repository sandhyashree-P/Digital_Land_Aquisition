"""Authentication, validation, and role-based access control helpers."""

from functools import wraps
import re
from flask import flash, redirect, render_template, session, url_for
from database.db import get_db_connection

ROLE_LABELS = {
    "admin": "Administrator",
    "official": "Government Official",
    "owner": "Property Owner",
}

DASHBOARD_ENDPOINTS = {
    "admin": "admin_dashboard",
    "official": "official_dashboard",
    "owner": "owner_dashboard",
}

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{7,20}$")


def get_dashboard_url_for_role(role):
    """Return the dashboard URL corresponding to a user role."""
    endpoint = DASHBOARD_ENDPOINTS.get(role, "home")
    return url_for(endpoint)


def login_required(view_func):
    """Ensure a user is logged in and active in the database before accessing a route."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, full_name, username, role, is_active FROM users WHERE id = %s",
                (user_id,),
            )
            user = cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

        if not user or not user["is_active"]:
            session.clear()
            flash("Your session is invalid or your account has been deactivated.", "error")
            return redirect(url_for("login"))

        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]
        return view_func(*args, **kwargs)

    return wrapped_view


def role_required(*allowed_roles):
    """Restrict route access to users whose role is in allowed_roles."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped_view(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                return (
                    render_template(
                        "403.html",
                        required_roles=[ROLE_LABELS.get(r, r) for r in allowed_roles],
                    ),
                    403,
                )
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def validate_user_inputs(full_name, username, email, phone, password, confirm_password=None, require_password=True):
    """Validate user registration/creation form fields and return a list of error strings."""
    errors = []
    if not full_name or len(full_name.strip()) < 2:
        errors.append("Full name must be at least 2 characters.")
    if not username or not USERNAME_RE.match(username.strip()):
        errors.append("Username must be 3-30 characters using only letters, numbers, or underscores.")
    if not email or not EMAIL_RE.match(email.strip()):
        errors.append("Please enter a valid email address.")
    if phone and not PHONE_RE.match(phone.strip()):
        errors.append("Phone number must be 7-20 digits/characters.")
    if require_password:
        if not password or len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if confirm_password is not None and password != confirm_password:
            errors.append("Passwords do not match.")
    return errors
