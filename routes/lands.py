"""Land & Owner Management and Land Verification routes (Modules 3 & 4)."""

from decimal import Decimal, InvalidOperation
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
import mysql.connector

from auth import login_required, role_required
from database.db import get_db_connection

lands_bp = Blueprint("lands", __name__, url_prefix="/lands")

AREA_UNITS = ("Acres", "Hectares", "Sq. Meters", "Sq. Feet")
VERIFICATION_STATUSES = ("Pending", "Verified", "Rejected")
CASE_STATUSES = ("Notification", "Verification", "Assessment", "Compensation")


def _load_form_choices(cursor):
    """Fetch projects and active property owner users for land record forms."""
    cursor.execute("SELECT id, project_name, location FROM acquisition_projects ORDER BY project_name ASC")
    projects = cursor.fetchall()

    cursor.execute(
        """
        SELECT id, full_name, username, phone, email
        FROM users
        WHERE role = 'owner' AND is_active = TRUE
        ORDER BY full_name ASC
        """
    )
    owners = cursor.fetchall()
    return projects, owners


def _validate_land_inputs(form, cursor):
    """Validate land & owner form inputs and return (cleaned_data, errors)."""
    errors = []
    project_id_raw = form.get("project_id", "").strip()
    survey_number = form.get("survey_number", "").strip()
    land_area_raw = form.get("land_area", "").strip()
    area_unit = form.get("area_unit", "Acres").strip()
    village = form.get("village", "").strip()
    taluk = form.get("taluk", "").strip()
    district = form.get("district", "").strip()
    owner_name = form.get("owner_name", "").strip()
    contact_details = form.get("contact_details", "").strip()
    owner_user_id_raw = form.get("owner_user_id", "").strip()

    project_id = None
    if not project_id_raw.isdigit():
        errors.append("Please select a valid acquisition project.")
    else:
        project_id = int(project_id_raw)
        cursor.execute("SELECT id FROM acquisition_projects WHERE id = %s", (project_id,))
        if not cursor.fetchone():
            errors.append("Selected acquisition project does not exist.")

    if not survey_number or len(survey_number) < 2:
        errors.append("Survey number is required (minimum 2 characters).")

    land_area = None
    try:
        land_area = Decimal(land_area_raw)
        if land_area <= 0:
            errors.append("Land area must be greater than 0.")
    except (InvalidOperation, ValueError):
        errors.append("Land area must be a valid positive number.")

    if area_unit not in AREA_UNITS:
        errors.append("Please select a valid land area unit.")
    if not village or len(village) < 2:
        errors.append("Village name is required.")
    if not taluk or len(taluk) < 2:
        errors.append("Taluk name is required.")
    if not district or len(district) < 2:
        errors.append("District name is required.")
    if not owner_name or len(owner_name) < 2:
        errors.append("Property owner name is required.")
    if not contact_details or len(contact_details) < 5:
        errors.append("Contact details are required (minimum 5 characters).")

    owner_user_id = None
    if owner_user_id_raw:
        if not owner_user_id_raw.isdigit():
            errors.append("Invalid property owner account selection.")
        else:
            owner_user_id = int(owner_user_id_raw)
            cursor.execute(
                "SELECT id FROM users WHERE id = %s AND role = 'owner' AND is_active = TRUE",
                (owner_user_id,),
            )
            if not cursor.fetchone():
                errors.append("Selected property owner user account is invalid or inactive.")

    cleaned = {
        "project_id": project_id,
        "survey_number": survey_number,
        "land_area": str(land_area) if land_area is not None else land_area_raw,
        "area_unit": area_unit,
        "village": village,
        "taluk": taluk,
        "district": district,
        "owner_name": owner_name,
        "contact_details": contact_details,
        "owner_user_id": owner_user_id,
    }
    return cleaned, errors


@lands_bp.route("/")
@login_required
def list_lands():
    search = request.args.get("q", "").strip()
    project_filter = request.args.get("project_id", "").strip()
    verification_filter = request.args.get("verification_status", "").strip()
    case_filter = request.args.get("case_status", "").strip()

    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT l.id, l.survey_number, l.land_area, l.area_unit,
                   l.village, l.taluk, l.district, l.owner_name, l.contact_details,
                   l.verification_status, l.case_status,
                   p.id AS project_id, p.project_name
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            WHERE 1=1
        """
        params = []

        if role == "owner":
            query += " AND l.owner_user_id = %s"
            params.append(user_id)

        if search:
            like = f"%{search}%"
            query += """
                AND (
                    l.survey_number LIKE %s
                    OR l.owner_name LIKE %s
                    OR l.village LIKE %s
                    OR l.taluk LIKE %s
                    OR l.district LIKE %s
                    OR p.project_name LIKE %s
                )
            """
            params.extend([like, like, like, like, like, like])

        if project_filter.isdigit():
            query += " AND l.project_id = %s"
            params.append(int(project_filter))

        if verification_filter in VERIFICATION_STATUSES:
            query += " AND l.verification_status = %s"
            params.append(verification_filter)

        if case_filter in CASE_STATUSES:
            query += " AND l.case_status = %s"
            params.append(case_filter)

        query += " ORDER BY l.id DESC"
        cursor.execute(query, tuple(params))
        records = cursor.fetchall()

        cursor.execute("SELECT id, project_name FROM acquisition_projects ORDER BY project_name ASC")
        projects = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "lands/list.html",
        records=records,
        projects=projects,
        search=search,
        project_filter=project_filter,
        verification_filter=verification_filter,
        case_filter=case_filter,
        verification_statuses=VERIFICATION_STATUSES,
        case_statuses=CASE_STATUSES,
    )


@lands_bp.route("/add", methods=["GET", "POST"])
@role_required("official")
def add_land():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        projects, owners = _load_form_choices(cursor)

        if request.method == "POST":
            cleaned, errors = _validate_land_inputs(request.form, cursor)
            if errors:
                for err in errors:
                    flash(err, "error")
                return render_template(
                    "lands/form.html",
                    mode="add",
                    land=cleaned,
                    projects=projects,
                    owners=owners,
                    area_units=AREA_UNITS,
                )

            cursor.execute(
                """
                SELECT id FROM land_records
                WHERE survey_number = %s AND village = %s AND project_id = %s
                """,
                (cleaned["survey_number"], cleaned["village"], cleaned["project_id"]),
            )
            if cursor.fetchone():
                flash("A land record with this survey number and village already exists in the selected project.", "error")
                return render_template(
                    "lands/form.html",
                    mode="add",
                    land=cleaned,
                    projects=projects,
                    owners=owners,
                    area_units=AREA_UNITS,
                )

            cursor.execute(
                """
                INSERT INTO land_records (
                    survey_number, land_area, area_unit, village, taluk, district,
                    owner_name, contact_details, owner_user_id, project_id,
                    verification_status, case_status, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Pending', 'Notification', %s)
                """,
                (
                    cleaned["survey_number"],
                    cleaned["land_area"],
                    cleaned["area_unit"],
                    cleaned["village"],
                    cleaned["taluk"],
                    cleaned["district"],
                    cleaned["owner_name"],
                    cleaned["contact_details"],
                    cleaned["owner_user_id"],
                    cleaned["project_id"],
                    session["user_id"],
                ),
            )
            new_land_id = cursor.lastrowid

            cursor.execute(
                """
                INSERT INTO case_status_history (land_record_id, previous_status, new_status, remarks, updated_by)
                VALUES (%s, NULL, 'Notification', %s, %s)
                """,
                (new_land_id, "Land record created and initial acquisition notification logged.", session["user_id"]),
            )
            conn.commit()
            flash(f"Land record '{cleaned['survey_number']}' added successfully.", "success")
            return redirect(url_for("lands.view_land", land_id=new_land_id))

        return render_template(
            "lands/form.html",
            mode="add",
            land={"area_unit": "Acres"},
            projects=projects,
            owners=owners,
            area_units=AREA_UNITS,
        )
    except mysql.connector.IntegrityError:
        flash("Duplicate land record detected for this project, village, and survey number.", "error")
        return redirect(url_for("lands.add_land"))
    finally:
        cursor.close()
        conn.close()


@lands_bp.route("/<int:land_id>")
@login_required
def view_land(land_id):
    role = session.get("role")
    user_id = session.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT l.*,
                   p.project_name, p.location AS project_location, p.project_date,
                   ou.username AS owner_username,
                   vu.full_name AS verified_by_name,
                   cu.full_name AS created_by_name
            FROM land_records l
            JOIN acquisition_projects p ON l.project_id = p.id
            LEFT JOIN users ou ON l.owner_user_id = ou.id
            LEFT JOIN users vu ON l.verified_by = vu.id
            LEFT JOIN users cu ON l.created_by = cu.id
            WHERE l.id = %s
            """,
            (land_id,),
        )
        land = cursor.fetchone()
        if not land:
            return render_template("404.html"), 404

        if role == "owner" and land["owner_user_id"] != user_id:
            return (
                render_template(
                    "403.html",
                    required_roles=["Administrator", "Government Official", "Assigned Property Owner"],
                ),
                403,
            )

        cursor.execute(
            """
            SELECT c.*, u.full_name AS assessed_by_name
            FROM compensation c
            LEFT JOIN users u ON c.assessed_by = u.id
            WHERE c.land_record_id = %s
            """,
            (land_id,),
        )
        compensation = cursor.fetchone()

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

        cursor.execute(
            """
            SELECT o.*, su.full_name AS submitted_by_name, ru.full_name AS reviewed_by_name
            FROM objections o
            LEFT JOIN users su ON o.submitted_by = su.id
            LEFT JOIN users ru ON o.reviewed_by = ru.id
            WHERE o.land_record_id = %s
            ORDER BY o.submission_date DESC, o.id DESC
            """,
            (land_id,),
        )
        objections = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "lands/detail.html",
        land=land,
        compensation=compensation,
        history=history,
        objections=objections,
    )


@lands_bp.route("/<int:land_id>/edit", methods=["GET", "POST"])
@role_required("official")
def edit_land(land_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM land_records WHERE id = %s", (land_id,))
        existing = cursor.fetchone()
        if not existing:
            return render_template("404.html"), 404

        projects, owners = _load_form_choices(cursor)

        if request.method == "POST":
            cleaned, errors = _validate_land_inputs(request.form, cursor)
            cleaned["id"] = land_id
            if errors:
                for err in errors:
                    flash(err, "error")
                return render_template(
                    "lands/form.html",
                    mode="edit",
                    land=cleaned,
                    projects=projects,
                    owners=owners,
                    area_units=AREA_UNITS,
                )

            cursor.execute(
                """
                SELECT id FROM land_records
                WHERE survey_number = %s AND village = %s AND project_id = %s AND id != %s
                """,
                (cleaned["survey_number"], cleaned["village"], cleaned["project_id"], land_id),
            )
            if cursor.fetchone():
                flash("Another land record with this survey number and village already exists in that project.", "error")
                return render_template(
                    "lands/form.html",
                    mode="edit",
                    land=cleaned,
                    projects=projects,
                    owners=owners,
                    area_units=AREA_UNITS,
                )

            cursor.execute(
                """
                UPDATE land_records
                SET survey_number = %s,
                    land_area = %s,
                    area_unit = %s,
                    village = %s,
                    taluk = %s,
                    district = %s,
                    owner_name = %s,
                    contact_details = %s,
                    owner_user_id = %s,
                    project_id = %s
                WHERE id = %s
                """,
                (
                    cleaned["survey_number"],
                    cleaned["land_area"],
                    cleaned["area_unit"],
                    cleaned["village"],
                    cleaned["taluk"],
                    cleaned["district"],
                    cleaned["owner_name"],
                    cleaned["contact_details"],
                    cleaned["owner_user_id"],
                    cleaned["project_id"],
                    land_id,
                ),
            )
            conn.commit()
            flash(f"Land record '{cleaned['survey_number']}' updated successfully.", "success")
            return redirect(url_for("lands.view_land", land_id=land_id))

        return render_template(
            "lands/form.html",
            mode="edit",
            land=existing,
            projects=projects,
            owners=owners,
            area_units=AREA_UNITS,
        )
    finally:
        cursor.close()
        conn.close()


@lands_bp.route("/<int:land_id>/delete", methods=["POST"])
@role_required("official")
def delete_land(land_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, survey_number FROM land_records WHERE id = %s", (land_id,))
        land = cursor.fetchone()
        if not land:
            flash("Land record not found.", "error")
            return redirect(url_for("lands.list_lands"))

        cursor.execute("DELETE FROM land_records WHERE id = %s", (land_id,))
        conn.commit()
        flash(f"Land record '{land['survey_number']}' deleted successfully.", "success")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("lands.list_lands"))


@lands_bp.route("/<int:land_id>/verify", methods=["GET", "POST"])
@role_required("official")
def verify_land(land_id):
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

        if request.method == "POST":
            status = request.form.get("verification_status", "").strip()
            remarks = request.form.get("verification_remarks", "").strip()

            if status not in VERIFICATION_STATUSES:
                flash("Please choose a valid verification status.", "error")
                return render_template("lands/verify.html", land=land, statuses=VERIFICATION_STATUSES)

            if status in ("Verified", "Rejected") and len(remarks) < 5:
                flash("Verification remarks (minimum 5 characters) are required when verifying or rejecting a record.", "error")
                land["verification_status"] = status
                land["verification_remarks"] = remarks
                return render_template("lands/verify.html", land=land, statuses=VERIFICATION_STATUSES)

            cursor.execute(
                """
                UPDATE land_records
                SET verification_status = %s,
                    verification_remarks = %s,
                    verified_by = %s,
                    verified_at = NOW()
                WHERE id = %s
                """,
                (status, remarks or None, session["user_id"], land_id),
            )
            conn.commit()
            flash(f"Verification status for '{land['survey_number']}' updated to '{status}'.", "success")
            return redirect(url_for("lands.view_land", land_id=land_id))

        return render_template("lands/verify.html", land=land, statuses=VERIFICATION_STATUSES)
    finally:
        cursor.close()
        conn.close()
