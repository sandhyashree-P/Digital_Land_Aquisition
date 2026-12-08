"""Acquisition Project Management routes (Module 2)."""

from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
import mysql.connector

from auth import login_required, role_required
from database.db import get_db_connection

projects_bp = Blueprint("projects", __name__, url_prefix="/projects")


def _validate_project_inputs(project_name, project_description, location, project_date):
    """Validate project form inputs and return a list of error messages."""
    errors = []
    if not project_name or len(project_name) < 3:
        errors.append("Project name must be at least 3 characters.")
    if not project_description or len(project_description) < 10:
        errors.append("Project description must be at least 10 characters.")
    if not location or len(location) < 2:
        errors.append("Location must be at least 2 characters.")
    if not project_date:
        errors.append("Project date is required.")
    else:
        try:
            datetime.strptime(project_date, "%Y-%m-%d")
        except ValueError:
            errors.append("Project date must be a valid date (YYYY-MM-DD).")
    return errors


@projects_bp.route("/")
@login_required
def list_projects():
    search = request.args.get("q", "").strip()
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        params = []
        if role == "owner":
            query = """
                SELECT p.id, p.project_name, p.project_description, p.location, p.project_date,
                       u.full_name AS created_by_name,
                       COUNT(DISTINCT l.id) AS land_count
                FROM acquisition_projects p
                JOIN land_records l ON l.project_id = p.id
                LEFT JOIN users u ON p.created_by = u.id
                WHERE l.owner_user_id = %s
            """
            params.append(user_id)
        else:
            query = """
                SELECT p.id, p.project_name, p.project_description, p.location, p.project_date,
                       u.full_name AS created_by_name,
                       COUNT(l.id) AS land_count
                FROM acquisition_projects p
                LEFT JOIN land_records l ON l.project_id = p.id
                LEFT JOIN users u ON p.created_by = u.id
                WHERE 1=1
            """

        if search:
            like = f"%{search}%"
            query += " AND (p.project_name LIKE %s OR p.location LIKE %s OR p.project_description LIKE %s)"
            params.extend([like, like, like])

        query += " GROUP BY p.id ORDER BY p.project_date DESC, p.id DESC"
        cursor.execute(query, tuple(params))
        projects = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template("projects/list.html", projects=projects, search=search)


@projects_bp.route("/add", methods=["GET", "POST"])
@role_required("official")
def add_project():
    form_data = {}
    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip()
        project_description = request.form.get("project_description", "").strip()
        location = request.form.get("location", "").strip()
        project_date = request.form.get("project_date", "").strip()

        form_data = {
            "project_name": project_name,
            "project_description": project_description,
            "location": location,
            "project_date": project_date,
        }

        errors = _validate_project_inputs(project_name, project_description, location, project_date)
        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("projects/form.html", mode="add", project=form_data)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM acquisition_projects WHERE project_name = %s", (project_name,))
            if cursor.fetchone():
                flash("An acquisition project with this name already exists.", "error")
                return render_template("projects/form.html", mode="add", project=form_data)

            cursor.execute(
                """
                INSERT INTO acquisition_projects (project_name, project_description, location, project_date, created_by)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (project_name, project_description, location, project_date, session["user_id"]),
            )
            conn.commit()
            new_id = cursor.lastrowid
        except mysql.connector.IntegrityError:
            flash("An acquisition project with this name already exists.", "error")
            return render_template("projects/form.html", mode="add", project=form_data)
        finally:
            cursor.close()
            conn.close()

        flash(f"Project '{project_name}' created successfully.", "success")
        return redirect(url_for("projects.view_project", project_id=new_id))

    return render_template("projects/form.html", mode="add", project=form_data)


@projects_bp.route("/<int:project_id>")
@login_required
def view_project(project_id):
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT p.*, u.full_name AS created_by_name
            FROM acquisition_projects p
            LEFT JOIN users u ON p.created_by = u.id
            WHERE p.id = %s
            """,
            (project_id,),
        )
        project = cursor.fetchone()
        if not project:
            return render_template("404.html"), 404

        if role == "owner":
            cursor.execute(
                """
                SELECT id, survey_number, land_area, area_unit, village, taluk, district,
                       owner_name, verification_status, case_status
                FROM land_records
                WHERE project_id = %s AND owner_user_id = %s
                ORDER BY id DESC
                """,
                (project_id, user_id),
            )
            land_records = cursor.fetchall()
            if not land_records:
                return render_template("403.html", required_roles=["Administrator", "Government Official", "Assigned Property Owner"]), 403
        else:
            cursor.execute(
                """
                SELECT id, survey_number, land_area, area_unit, village, taluk, district,
                       owner_name, verification_status, case_status
                FROM land_records
                WHERE project_id = %s
                ORDER BY id DESC
                """,
                (project_id,),
            )
            land_records = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template("projects/detail.html", project=project, land_records=land_records)


@projects_bp.route("/<int:project_id>/edit", methods=["GET", "POST"])
@role_required("official")
def edit_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM acquisition_projects WHERE id = %s", (project_id,))
        existing = cursor.fetchone()
        if not existing:
            return render_template("404.html"), 404

        if request.method == "POST":
            project_name = request.form.get("project_name", "").strip()
            project_description = request.form.get("project_description", "").strip()
            location = request.form.get("location", "").strip()
            project_date = request.form.get("project_date", "").strip()

            form_data = {
                "id": project_id,
                "project_name": project_name,
                "project_description": project_description,
                "location": location,
                "project_date": project_date,
            }

            errors = _validate_project_inputs(project_name, project_description, location, project_date)
            if errors:
                for err in errors:
                    flash(err, "error")
                return render_template("projects/form.html", mode="edit", project=form_data)

            cursor.execute(
                "SELECT id FROM acquisition_projects WHERE project_name = %s AND id != %s",
                (project_name, project_id),
            )
            if cursor.fetchone():
                flash("Another project with this name already exists.", "error")
                return render_template("projects/form.html", mode="edit", project=form_data)

            cursor.execute(
                """
                UPDATE acquisition_projects
                SET project_name = %s,
                    project_description = %s,
                    location = %s,
                    project_date = %s
                WHERE id = %s
                """,
                (project_name, project_description, location, project_date, project_id),
            )
            conn.commit()
            flash(f"Project '{project_name}' updated successfully.", "success")
            return redirect(url_for("projects.view_project", project_id=project_id))

        existing["project_date"] = str(existing["project_date"])
        return render_template("projects/form.html", mode="edit", project=existing)
    finally:
        cursor.close()
        conn.close()


@projects_bp.route("/<int:project_id>/delete", methods=["POST"])
@role_required("official")
def delete_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, project_name FROM acquisition_projects WHERE id = %s", (project_id,))
        project = cursor.fetchone()
        if not project:
            flash("Project not found.", "error")
            return redirect(url_for("projects.list_projects"))

        cursor.execute("SELECT COUNT(*) AS cnt FROM land_records WHERE project_id = %s", (project_id,))
        linked_count = cursor.fetchone()["cnt"]
        if linked_count > 0:
            flash(
                f"Cannot delete '{project['project_name']}' because {linked_count} land record(s) are linked to it.",
                "error",
            )
            return redirect(url_for("projects.list_projects"))

        cursor.execute("DELETE FROM acquisition_projects WHERE id = %s", (project_id,))
        conn.commit()
        flash(f"Project '{project['project_name']}' deleted successfully.", "success")
    except mysql.connector.IntegrityError:
        flash("Cannot delete this project while land records reference it.", "error")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("projects.list_projects"))
