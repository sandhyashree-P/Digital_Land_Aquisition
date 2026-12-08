"""Objection Management routes (Module 6)."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from auth import login_required, role_required
from database.db import get_db_connection

objections_bp = Blueprint("objections", __name__, url_prefix="/objections")

OBJECTION_STATUSES = ("Pending", "Under Review", "Resolved", "Rejected")


@objections_bp.route("/")
@login_required
def list_objections():
    status_filter = request.args.get("status", "").strip()
    search = request.args.get("q", "").strip()
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT o.*,
                   l.survey_number, l.owner_name, l.village,
                   p.project_name,
                   su.full_name AS submitted_by_name,
                   ru.full_name AS reviewed_by_name
            FROM objections o
            JOIN land_records l ON o.land_record_id = l.id
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN users su ON o.submitted_by = su.id
            LEFT JOIN users ru ON o.reviewed_by = ru.id
            WHERE 1=1
        """
        params = []

        if role == "owner":
            query += " AND (o.submitted_by = %s OR l.owner_user_id = %s)"
            params.extend([user_id, user_id])

        if status_filter in OBJECTION_STATUSES:
            query += " AND o.status = %s"
            params.append(status_filter)

        if search:
            like = f"%{search}%"
            query += """
                AND (
                    l.survey_number LIKE %s
                    OR l.owner_name LIKE %s
                    OR p.project_name LIKE %s
                    OR o.description LIKE %s
                )
            """
            params.extend([like, like, like, like])

        query += " ORDER BY o.submission_date DESC, o.id DESC"
        cursor.execute(query, tuple(params))
        objections = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "objections/list.html",
        objections=objections,
        statuses=OBJECTION_STATUSES,
        status_filter=status_filter,
        search=search,
    )


@objections_bp.route("/submit", methods=["GET", "POST"])
@role_required("owner")
def submit_objection():
    user_id = session["user_id"]
    preselected_land_id = request.args.get("land_id", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT l.id, l.survey_number, l.village, l.district, p.project_name
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            WHERE l.owner_user_id = %s
            ORDER BY l.id DESC
            """,
            (user_id,),
        )
        my_lands = cursor.fetchall()

        if request.method == "POST":
            land_id_raw = request.form.get("land_record_id", "").strip()
            description = request.form.get("description", "").strip()

            if not land_id_raw.isdigit():
                flash("Please select one of your land parcels.", "error")
                return render_template(
                    "objections/submit.html",
                    my_lands=my_lands,
                    selected_land_id=land_id_raw,
                    description=description,
                )

            land_id = int(land_id_raw)
            cursor.execute(
                "SELECT id FROM land_records WHERE id = %s AND owner_user_id = %s",
                (land_id, user_id),
            )
            if not cursor.fetchone():
                flash("You can only submit objections for your own assigned land records.", "error")
                return render_template(
                    "objections/submit.html",
                    my_lands=my_lands,
                    selected_land_id=land_id_raw,
                    description=description,
                )

            if len(description) < 10:
                flash("Objection description must be at least 10 characters.", "error")
                return render_template(
                    "objections/submit.html",
                    my_lands=my_lands,
                    selected_land_id=land_id_raw,
                    description=description,
                )

            cursor.execute(
                """
                INSERT INTO objections (land_record_id, submitted_by, description, status)
                VALUES (%s, %s, %s, 'Pending')
                """,
                (land_id, user_id, description),
            )
            conn.commit()
            new_id = cursor.lastrowid
            flash("Your objection has been submitted and is pending review.", "success")
            return redirect(url_for("objections.view_objection", objection_id=new_id))

        return render_template(
            "objections/submit.html",
            my_lands=my_lands,
            selected_land_id=preselected_land_id,
            description="",
        )
    finally:
        cursor.close()
        conn.close()


@objections_bp.route("/<int:objection_id>")
@login_required
def view_objection(objection_id):
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT o.*,
                   l.survey_number, l.owner_name, l.owner_user_id, l.village, l.taluk, l.district,
                   p.project_name,
                   su.full_name AS submitted_by_name,
                   ru.full_name AS reviewed_by_name
            FROM objections o
            JOIN land_records l ON o.land_record_id = l.id
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN users su ON o.submitted_by = su.id
            LEFT JOIN users ru ON o.reviewed_by = ru.id
            WHERE o.id = %s
            """,
            (objection_id,),
        )
        obj = cursor.fetchone()
        if not obj:
            return render_template("404.html"), 404

        if role == "owner" and obj["submitted_by"] != user_id and obj["owner_user_id"] != user_id:
            return (
                render_template(
                    "403.html",
                    required_roles=["Administrator", "Government Official", "Objection Submitter"],
                ),
                403,
            )
    finally:
        cursor.close()
        conn.close()

    return render_template("objections/detail.html", obj=obj)


@objections_bp.route("/<int:objection_id>/review", methods=["GET", "POST"])
@role_required("official")
def review_objection(objection_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT o.*,
                   l.survey_number, l.owner_name, l.village, l.district,
                   p.project_name,
                   su.full_name AS submitted_by_name
            FROM objections o
            JOIN land_records l ON o.land_record_id = l.id
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN users su ON o.submitted_by = su.id
            WHERE o.id = %s
            """,
            (objection_id,),
        )
        obj = cursor.fetchone()
        if not obj:
            return render_template("404.html"), 404

        if request.method == "POST":
            status = request.form.get("status", "").strip()
            response_text = request.form.get("official_response", "").strip()

            if status not in OBJECTION_STATUSES:
                flash("Please select a valid objection status.", "error")
                return render_template("objections/review.html", obj=obj, statuses=OBJECTION_STATUSES)

            if status in ("Under Review", "Resolved", "Rejected") and len(response_text) < 5:
                flash("Official response (minimum 5 characters) is required for this status.", "error")
                obj["status"] = status
                obj["official_response"] = response_text
                return render_template("objections/review.html", obj=obj, statuses=OBJECTION_STATUSES)

            cursor.execute(
                """
                UPDATE objections
                SET status = %s,
                    official_response = %s,
                    reviewed_by = %s,
                    reviewed_at = NOW()
                WHERE id = %s
                """,
                (status, response_text or None, session["user_id"], objection_id),
            )
            conn.commit()
            flash(f"Objection #{objection_id} updated to '{status}'.", "success")
            return redirect(url_for("objections.view_objection", objection_id=objection_id))

        return render_template("objections/review.html", obj=obj, statuses=OBJECTION_STATUSES)
    finally:
        cursor.close()
        conn.close()
