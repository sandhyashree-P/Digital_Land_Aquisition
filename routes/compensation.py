"""Compensation Management routes (Module 5)."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from auth import login_required, role_required
from database.db import get_db_connection

compensation_bp = Blueprint("compensation", __name__, url_prefix="/compensation")


def _validate_compensation(form):
    """Validate compensation form inputs and return (cleaned_data, errors)."""
    errors = []
    est_raw = form.get("estimated_amount", "").strip()
    app_raw = form.get("approved_amount", "").strip()
    assessment_date = form.get("assessment_date", "").strip()
    remarks = form.get("remarks", "").strip()

    estimated_amount = None
    try:
        estimated_amount = Decimal(est_raw)
        if estimated_amount <= 0:
            errors.append("Estimated compensation must be greater than 0.")
    except (InvalidOperation, ValueError):
        errors.append("Estimated compensation must be a valid positive amount.")

    approved_amount = None
    if app_raw:
        try:
            approved_amount = Decimal(app_raw)
            if approved_amount < 0:
                errors.append("Approved compensation cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append("Approved compensation must be a valid number.")

    if not assessment_date:
        errors.append("Assessment date is required.")
    else:
        try:
            datetime.strptime(assessment_date, "%Y-%m-%d")
        except ValueError:
            errors.append("Assessment date must be a valid date (YYYY-MM-DD).")

    cleaned = {
        "estimated_amount": str(estimated_amount) if estimated_amount is not None else est_raw,
        "approved_amount": str(approved_amount) if approved_amount is not None else app_raw,
        "assessment_date": assessment_date,
        "remarks": remarks,
        "_estimated_dec": estimated_amount,
        "_approved_dec": approved_amount,
    }
    return cleaned, errors


@compensation_bp.route("/")
@login_required
def list_compensation():
    search = request.args.get("q", "").strip()
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT c.id, c.land_record_id, c.estimated_amount, c.approved_amount,
                   c.assessment_date, c.remarks,
                   l.survey_number, l.owner_name, l.village, l.case_status,
                   p.project_name,
                   u.full_name AS assessed_by_name
            FROM compensation c
            JOIN land_records l ON c.land_record_id = l.id
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN users u ON c.assessed_by = u.id
            WHERE 1=1
        """
        params = []

        if role == "owner":
            query += " AND l.owner_user_id = %s"
            params.append(user_id)

        if search:
            like = f"%{search}%"
            query += " AND (l.survey_number LIKE %s OR l.owner_name LIKE %s OR p.project_name LIKE %s)"
            params.extend([like, like, like])

        query += " ORDER BY c.assessment_date DESC, c.id DESC"
        cursor.execute(query, tuple(params))
        records = cursor.fetchall()

        total_estimated = sum((r["estimated_amount"] or Decimal("0")) for r in records)
        total_approved = sum((r["approved_amount"] or Decimal("0")) for r in records)
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "compensation/list.html",
        records=records,
        search=search,
        total_estimated=total_estimated,
        total_approved=total_approved,
    )


@compensation_bp.route("/add", methods=["GET", "POST"])
@role_required("official")
def select_land_for_compensation():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT l.id, l.survey_number, l.owner_name, l.village, p.project_name,
                   c.id AS compensation_id
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN compensation c ON c.land_record_id = l.id
            ORDER BY l.id DESC
            """
        )
        lands = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    if request.method == "POST":
        land_id = request.form.get("land_record_id", "").strip()
        if not land_id.isdigit():
            flash("Please select a valid land record.", "error")
            return render_template("compensation/select_land.html", lands=lands)
        return redirect(url_for("compensation.manage_compensation", land_id=int(land_id)))

    return render_template("compensation/select_land.html", lands=lands)


@compensation_bp.route("/manage/<int:land_id>", methods=["GET", "POST"])
@role_required("official")
def manage_compensation(land_id):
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

        cursor.execute("SELECT * FROM compensation WHERE land_record_id = %s", (land_id,))
        existing = cursor.fetchone()

        if request.method == "POST":
            cleaned, errors = _validate_compensation(request.form)
            if errors:
                for err in errors:
                    flash(err, "error")
                return render_template("compensation/form.html", land=land, comp=cleaned, is_edit=bool(existing))

            est_val = cleaned["_estimated_dec"]
            app_val = cleaned["_approved_dec"]
            assessment_date = cleaned["assessment_date"]
            remarks = cleaned["remarks"] or None

            if existing:
                cursor.execute(
                    """
                    UPDATE compensation
                    SET estimated_amount = %s,
                        approved_amount = %s,
                        assessment_date = %s,
                        remarks = %s,
                        assessed_by = %s
                    WHERE land_record_id = %s
                    """,
                    (est_val, app_val, assessment_date, remarks, session["user_id"], land_id),
                )
                msg = f"Compensation updated for '{land['survey_number']}'."
            else:
                cursor.execute(
                    """
                    INSERT INTO compensation (land_record_id, estimated_amount, approved_amount, assessment_date, remarks, assessed_by)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (land_id, est_val, app_val, assessment_date, remarks, session["user_id"]),
                )
                msg = f"Compensation recorded for '{land['survey_number']}'."

            conn.commit()
            flash(msg, "success")
            return redirect(url_for("lands.view_land", land_id=land_id))

        comp_data = {}
        if existing:
            comp_data = {
                "estimated_amount": str(existing["estimated_amount"]),
                "approved_amount": str(existing["approved_amount"]) if existing["approved_amount"] is not None else "",
                "assessment_date": str(existing["assessment_date"]),
                "remarks": existing["remarks"] or "",
            }
        return render_template("compensation/form.html", land=land, comp=comp_data, is_edit=bool(existing))
    finally:
        cursor.close()
        conn.close()
