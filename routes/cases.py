"""Case Status Tracking routes (Module 7)."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from auth import login_required, role_required
from database.db import get_db_connection

cases_bp = Blueprint("cases", __name__, url_prefix="/cases")

CASE_STAGES = ("Notification", "Verification", "Assessment", "Compensation")


@cases_bp.route("/")
@login_required
def list_cases():
    stage_filter = request.args.get("stage", "").strip()
    search = request.args.get("q", "").strip()
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT l.id, l.survey_number, l.owner_name, l.village, l.district,
                   l.verification_status, l.case_status, l.updated_at,
                   p.project_name
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            WHERE 1=1
        """
        params = []

        if role == "owner":
            query += " AND l.owner_user_id = %s"
            params.append(user_id)

        if stage_filter in CASE_STAGES:
            query += " AND l.case_status = %s"
            params.append(stage_filter)

        if search:
            like = f"%{search}%"
            query += " AND (l.survey_number LIKE %s OR l.owner_name LIKE %s OR p.project_name LIKE %s)"
            params.extend([like, like, like])

        query += " ORDER BY l.updated_at DESC, l.id DESC"
        cursor.execute(query, tuple(params))
        cases = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "cases/list.html",
        cases=cases,
        stages=CASE_STAGES,
        stage_filter=stage_filter,
        search=search,
    )


@cases_bp.route("/<int:land_id>/update", methods=["GET", "POST"])
@role_required("official")
def update_case_status(land_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT l.*, p.project_name
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            WHERE l.id = %s
            """,
            (land_id,),
        )
        land = cursor.fetchone()
        if not land:
            return render_template("404.html"), 404

        cursor.execute(
            """
            SELECT h.*, u.full_name AS updated_by_name
            FROM case_status_history h
            LEFT JOIN users u ON h.updated_by = u.id
            WHERE h.land_record_id = %s
            ORDER BY h.changed_at DESC, h.id DESC
            """,
            (land_id,),
        )
        history = cursor.fetchall()

        if request.method == "POST":
            new_status = request.form.get("case_status", "").strip()
            remarks = request.form.get("remarks", "").strip()

            if new_status not in CASE_STAGES:
                flash("Please select a valid case stage.", "error")
                return render_template("cases/update.html", land=land, stages=CASE_STAGES, history=history)

            previous_status = land["case_status"]
            if new_status == previous_status and not remarks:
                flash("Select a new case stage or enter remarks to record an update.", "warning")
                return render_template("cases/update.html", land=land, stages=CASE_STAGES, history=history)

            if len(remarks) < 4:
                flash("Please enter brief remarks (at least 4 characters) describing this status update.", "error")
                return render_template("cases/update.html", land=land, stages=CASE_STAGES, history=history)

            cursor.execute(
                "UPDATE land_records SET case_status = %s WHERE id = %s",
                (new_status, land_id),
            )
            cursor.execute(
                """
                INSERT INTO case_status_history (land_record_id, previous_status, new_status, remarks, updated_by)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (land_id, previous_status, new_status, remarks, session["user_id"]),
            )
            conn.commit()
            flash(f"Case status for '{land['survey_number']}' updated to '{new_status}'.", "success")
            return redirect(url_for("lands.view_land", land_id=land_id))

        return render_template("cases/update.html", land=land, stages=CASE_STAGES, history=history)
    finally:
        cursor.close()
        conn.close()
