"""
HTTP Endpoints and Application Controllers for Smart Complaint Analyzer.
Provides Landing Page, Student Dashboard, Admin Console, Analytics,
Excel & PDF Reports, Authentication, Live AI Triage API, and Notification Center.
"""

import io
import csv
import uuid
import secrets
import os
from datetime import datetime, timedelta

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, session, jsonify, Response, g, current_app
)
from werkzeug.utils import secure_filename

from database import (
    get_db, STATUS_OPTIONS, PRIORITY_OPTIONS, DEPARTMENT_MAP, DEPARTMENT_HEADS,
    get_user_by_email, get_user_by_id, create_user, verify_user,
    update_user_profile, update_user_password, reset_user_password, get_all_users,
    create_complaint, get_complaint_by_ticket, get_complaint_by_id,
    get_complaints, get_student_complaints, update_complaint_status,
    update_complaint_details, update_complaint_admin_notes, delete_complaint_by_id,
    get_complaint_stats, get_analytics_data, get_department_leaderboard,
    create_notification, get_notifications, get_unread_notifications_count,
    mark_notifications_read, create_password_reset, verify_password_reset_otp,
    mark_password_reset_used, log_activity, get_activity_logs
)
from utils import (
    classify_complaint, generate_complaint_pdf,
    generate_department_report_pdf, generate_system_report_pdf,
    generate_excel_report, send_email, render_html_email,
    login_required, admin_required
)

main_bp = Blueprint("main", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf", "docx", "txt"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# --------------------------------------------------------------------------
# Landing Page (11 Sections)
# --------------------------------------------------------------------------
@main_bp.route("/", methods=["GET"])
def index():
    """High-converting university SaaS landing page."""
    stats = get_complaint_stats()
    leaderboard = get_department_leaderboard()
    return render_template(
        "landing.html",
        stats=stats,
        departments=list(DEPARTMENT_MAP.values()),
        leaderboard=leaderboard,
    )


@main_bp.route("/home", methods=["GET"])
def home():
    """Gateway redirect to landing page."""
    return redirect(url_for("main.index"))


# --------------------------------------------------------------------------
# Student Dashboard
# --------------------------------------------------------------------------
@main_bp.route("/dashboard", methods=["GET"])
@main_bp.route("/portal", methods=["GET"])
@main_bp.route("/student", methods=["GET"])
def student_dashboard():
    """Student Grievance Dashboard with SaaS sidebar, KPI cards, and forms."""
    user_info = None
    student_complaints = []
    student_stats = {"total": 0, "pending": 0, "in_progress": 0, "resolved": 0}

    if "user_id" in session:
        user_info = get_user_by_id(session["user_id"])
        student_complaints = get_student_complaints(
            student_email=session.get("user_email"),
            student_id=session.get("user_id")
        )
        total = len(student_complaints)
        pending = sum(1 for c in student_complaints if c["status"] == "Pending")
        in_prog = sum(1 for c in student_complaints if c["status"] == "In Progress")
        res = sum(1 for c in student_complaints if c["status"] == "Resolved")
        student_stats = {
            "total": total,
            "pending": pending,
            "in_progress": in_prog,
            "resolved": res,
        }
    else:
        # If guest visits student portal, provide public stats
        sys_stats = get_complaint_stats()
        student_stats = {
            "total": sys_stats["total"],
            "pending": sys_stats["pending"],
            "in_progress": sys_stats["in_progress"],
            "resolved": sys_stats["resolved"],
        }

    return render_template(
        "dashboard.html",
        user_info=user_info,
        complaints=student_complaints,
        stats=student_stats,
        categories=list(DEPARTMENT_MAP.keys()),
        departments=list(DEPARTMENT_MAP.values()),
        status_options=STATUS_OPTIONS,
    )


@main_bp.route("/submit", methods=["POST"])
def submit_complaint():
    """Submit a grievance with real-time AI triage, explainability & attachment."""
    student_name = request.form.get("student_name", "").strip()
    roll_no = request.form.get("roll_no", "").strip()
    email = request.form.get("email", "").strip().lower()
    complaint_text = request.form.get("complaint_text", "").strip()

    if not student_name or not complaint_text:
        flash("Student name and detailed grievance description are required.", "error")
        return redirect(url_for("main.student_dashboard"))

    # AI Classification Engine
    ai_result = classify_complaint(complaint_text)
    category = ai_result["category"]
    priority = ai_result["priority"]
    department = ai_result["department"]
    confidence = ai_result["confidence"]

    # File Attachment handling
    attachment_filename = ""
    file = request.files.get("attachment")
    if file and file.filename and allowed_file(file.filename):
        sec_name = secure_filename(file.filename)
        if sec_name:
            attachment_filename = f"{uuid.uuid4().hex[:8]}_{sec_name}"
            upload_dir = os.path.join(current_app.root_path, "static", "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            file.save(os.path.join(upload_dir, attachment_filename))

    ticket_id = f"CMP-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    student_id = session.get("user_id") if "user_id" in session else None

    # Persist in Database
    create_complaint(
        ticket_id=ticket_id,
        student_name=student_name,
        roll_no=roll_no,
        email=email,
        complaint_text=complaint_text,
        category=category,
        priority=priority,
        department=department,
        confidence=confidence,
        student_id=student_id,
        sentiment=ai_result["sentiment"],
        sentiment_score=ai_result["sentiment_score"],
        risk_score=ai_result["risk_score"],
        estimated_days=ai_result["estimated_days"],
        attachment_filename=attachment_filename,
    )

    log_activity(student_name or "Student", f"Lodged new grievance ticket {ticket_id}", category)

    # In-App Notification for Admin
    create_notification(
        user_id=None,
        user_email=None,
        title=f"New Grievance [{priority} Priority]",
        message=f"Docket {ticket_id} ({category}) triaged and routed to {department}.",
        n_type="new_complaint",
        ticket_id=ticket_id,
    )

    # In-App Notification for Student
    if student_id or email:
        create_notification(
            user_id=student_id,
            user_email=email,
            title="Grievance Lodged Successfully",
            message=f"Your ticket {ticket_id} has been routed to {department}. Estimated resolution: {ai_result['estimated_resolution']}.",
            n_type="new_complaint",
            ticket_id=ticket_id,
        )

    # Email Notification
    if email:
        email_body = [
            f"Dear {student_name},",
            f"Your campus grievance docket <strong>{ticket_id}</strong> has been successfully registered and evaluated by our AI triage engine.",
            f"Responsible Department: <strong>{department}</strong>",
            f"Assigned Priority Level: <strong>{priority}</strong>",
            f"Estimated Resolution Date: <strong>{ai_result['estimated_resolution']}</strong>",
            f"Please preserve your Ticket ID to monitor real-time progress and resolution milestones.",
        ]
        meta = {
            "Ticket ID": ticket_id,
            "Category": category,
            "Department": department,
            "Priority": priority,
            "AI Confidence": f"{confidence}%",
            "SLA Target": f"{ai_result['estimated_days']} Days",
        }
        track_url = request.host_url.rstrip("/") + url_for("main.student_dashboard")
        html_msg = render_html_email(
            title=f"Grievance Lodged: {ticket_id}",
            recipient_name=student_name,
            body_paragraphs=email_body,
            cta_text="Track Grievance Status",
            cta_url=track_url,
            meta_badges=meta,
        )
        send_email(
            to_email=email,
            subject=f"[Grievance Desk] Registered Ticket: {ticket_id} ({category})",
            html_content=html_msg,
        )

    flash(f"Complaint successfully submitted! Docket {ticket_id} created.", "success")

    # Render dashboard with ticket summary modal
    user_info = get_user_by_id(session["user_id"]) if "user_id" in session else None
    student_complaints = get_student_complaints(student_email=email, student_id=student_id) if student_id or email else []

    return render_template(
        "dashboard.html",
        user_info=user_info,
        complaints=student_complaints,
        stats={
            "total": len(student_complaints) or 1,
            "pending": 1,
            "in_progress": 0,
            "resolved": 0,
        },
        categories=list(DEPARTMENT_MAP.keys()),
        departments=list(DEPARTMENT_MAP.values()),
        status_options=STATUS_OPTIONS,
        ticket={
            "ticket_id": ticket_id,
            "category": category,
            "priority": priority,
            "department": department,
            "confidence": confidence,
            "keywords": ai_result["keywords"],
            "explanation": ai_result["explanation"],
            "safety_override": ai_result["safety_override"],
            "sentiment": ai_result["sentiment"],
            "risk_score": ai_result["risk_score"],
            "risk_level": ai_result["risk_level"],
            "estimated_resolution": ai_result["estimated_resolution"],
            "recommended_action": ai_result["recommended_action"],
            "attachment_filename": attachment_filename,
        },
    )


@main_bp.route("/track", methods=["GET", "POST"])
def track_complaint():
    """Look up complaint details and status by ticket ID."""
    ticket_id = ""
    if request.method == "POST":
        ticket_id = request.form.get("ticket_id", "").strip().upper()
    else:
        ticket_id = request.args.get("ticket_id", "").strip().upper()

    if not ticket_id:
        flash("Please enter a valid ticket identifier (e.g., CMP-20260905-1001).", "info")
        return redirect(url_for("main.student_dashboard"))

    complaint = get_complaint_by_ticket(ticket_id)
    if not complaint:
        flash(f"No grievance found with docket ID '{ticket_id}'. Please check and try again.", "error")
        return redirect(url_for("main.student_dashboard"))

    user_info = get_user_by_id(session["user_id"]) if "user_id" in session else None
    student_complaints = get_student_complaints(
        student_email=session.get("user_email"),
        student_id=session.get("user_id")
    ) if "user_id" in session else []

    return render_template(
        "dashboard.html",
        user_info=user_info,
        complaints=student_complaints,
        stats=get_complaint_stats(),
        categories=list(DEPARTMENT_MAP.keys()),
        departments=list(DEPARTMENT_MAP.values()),
        status_options=STATUS_OPTIONS,
        tracked=complaint,
    )


# --------------------------------------------------------------------------
# Authentication (Login / Register / Password Reset)
# --------------------------------------------------------------------------
@main_bp.route("/login", methods=["GET", "POST"])
def login():
    """Ultra-modern login page with 3D canvas and glassmorphism card."""
    if "user_id" in session:
        if session.get("user_role") == "admin":
            return redirect(url_for("main.admin_dashboard"))
        return redirect(url_for("main.student_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember")
        role_pref = request.form.get("role_pref", "student")

        user = verify_user(email, password)
        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_role"] = user["role"]
            session["user_roll"] = user["roll_no"]
            session["user_avatar"] = user["avatar_url"]

            if remember:
                session.permanent = True

            log_activity(user["name"], "User signed in successfully", f"Role: {user['role']}")
            flash(f"Welcome back, {user['name']}!", "success")

            next_page = request.args.get("next")
            if next_page:
                return redirect(next_page)
            if user["role"] == "admin":
                return redirect(url_for("main.admin_dashboard"))
            return redirect(url_for("main.student_dashboard"))
        else:
            flash("Invalid email credentials or password. Please try again.", "error")

    return render_template("login.html")


@main_bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Direct alias to login with admin tab preselected."""
    return redirect(url_for("main.login", role="admin"))


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    """Student registration page with modern styling."""
    if "user_id" in session:
        return redirect(url_for("main.student_dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll_no = request.form.get("roll_no", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        department = request.form.get("department", "").strip()

        if not name or not email or not password:
            flash("All mandatory fields must be completed.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return render_template("register.html")

        existing_user = get_user_by_email(email)
        if existing_user:
            flash("An account registered with this email already exists.", "error")
            return render_template("register.html")

        # Create student account
        user_id = create_user(
            name=name,
            roll_no=roll_no,
            email=email,
            password=password,
            role="student",
            department=department
        )

        session["user_id"] = user_id
        session["user_name"] = name
        session["user_email"] = email
        session["user_role"] = "student"
        session["user_roll"] = roll_no
        session["user_avatar"] = ""

        create_notification(
            user_id=user_id,
            user_email=email,
            title="Welcome to Grievance Desk",
            message="Your account is active. You can now lodge complaints and track AI triage.",
            n_type="admin_announcement",
        )

        log_activity(name, "New student registered", email)
        flash("Account registered successfully! Welcome to your dashboard.", "success")
        return redirect(url_for("main.student_dashboard"))

    return render_template("register.html")


@main_bp.route("/logout")
def logout():
    """Sign out active session."""
    user_name = session.get("user_name", "User")
    log_activity(user_name, "User logged out")
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("main.index"))


@main_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Request 6-digit OTP verification code for password reset."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = get_user_by_email(email)

        if not user:
            flash("If a registered account matches that address, an OTP code has been dispatched.", "info")
            return redirect(url_for("main.reset_password", email=email))

        otp = f"{secrets.randbelow(900000) + 100000}"
        token = secrets.token_hex(16)
        expires_at = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")

        create_password_reset(email=email, otp=otp, token=token, expires_at=expires_at)

        body_p = [
            "A password recovery request was triggered for your Grievance Portal account.",
            f"Your one-time verification code is: <strong><span style='font-size: 24px; letter-spacing: 4px; color: #B45309;'>{otp}</span></strong>",
            "This code will expire in 15 minutes. If you did not initiate this request, you may safely disregard this message.",
        ]
        reset_url = request.host_url.rstrip("/") + url_for("main.reset_password", email=email)
        html_msg = render_html_email(
            title="Password Reset Verification Code",
            recipient_name=user["name"],
            body_paragraphs=body_p,
            cta_text="Reset Password Now",
            cta_url=reset_url,
        )
        send_email(to_email=email, subject="[Security] Password Reset Verification Code", html_content=html_msg)

        flash(f"Verification OTP sent to {email}. (Demo notice: OTP code is {otp})", "info")
        return redirect(url_for("main.reset_password", email=email))

    return render_template("forgot_password.html")


@main_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    """Verify OTP and update user password."""
    email = request.args.get("email", "")

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        otp = request.form.get("otp", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not email or not otp or not new_password:
            flash("All fields are required.", "error")
            return render_template("reset_password.html", email=email)

        if new_password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("reset_password.html", email=email)

        if len(new_password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return render_template("reset_password.html", email=email)

        reset_record = verify_password_reset_otp(email, otp)
        if not reset_record:
            flash("Invalid or expired verification OTP. Please generate a new code.", "error")
            return render_template("reset_password.html", email=email)

        reset_user_password(email, new_password)
        mark_password_reset_used(reset_record["id"])
        log_activity(email, "Password reset successfully via OTP verification")

        flash("Your password has been successfully updated! Please sign in.", "success")
        return redirect(url_for("main.login"))

    return render_template("reset_password.html", email=email)


# --------------------------------------------------------------------------
# User Profile Management
# --------------------------------------------------------------------------
@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """User profile management with avatar upload and activity log."""
    user = get_user_by_id(session["user_id"])

    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            name = request.form.get("name", "").strip() or user["name"]
            phone = request.form.get("phone", "").strip()
            department = request.form.get("department", "").strip()

            # Avatar upload
            avatar_url = user["avatar_url"]
            file = request.files.get("avatar")
            if file and file.filename and allowed_file(file.filename):
                sec_name = secure_filename(file.filename)
                avatar_filename = f"avatar_{user['id']}_{uuid.uuid4().hex[:6]}_{sec_name}"
                upload_dir = os.path.join(current_app.root_path, "static", "uploads")
                os.makedirs(upload_dir, exist_ok=True)
                file.save(os.path.join(upload_dir, avatar_filename))
                avatar_url = f"/static/uploads/{avatar_filename}"
                session["user_avatar"] = avatar_url

            update_user_profile(user["id"], name, phone, department, avatar_url if avatar_url != user["avatar_url"] else None)
            session["user_name"] = name
            log_activity(name, "Updated personal profile information")
            flash("Profile updated successfully.", "success")
            return redirect(url_for("main.profile"))

        elif action == "change_password":
            curr_pass = request.form.get("current_password", "")
            new_pass = request.form.get("new_password", "")
            conf_pass = request.form.get("confirm_password", "")

            if not verify_user(user["email"], curr_pass):
                flash("Current password entered is incorrect.", "error")
                return redirect(url_for("main.profile"))

            if new_pass != conf_pass or len(new_pass) < 6:
                flash("New password must match confirmation and be at least 6 characters.", "error")
                return redirect(url_for("main.profile"))

            update_user_password(user["id"], new_pass)
            log_activity(user["name"], "Changed account password")
            flash("Password changed successfully.", "success")
            return redirect(url_for("main.profile"))

    complaints = get_student_complaints(student_email=user["email"], student_id=user["id"])
    total = len(complaints)
    pending = sum(1 for c in complaints if c["status"] == "Pending")
    in_prog = sum(1 for c in complaints if c["status"] == "In Progress")
    resolved = sum(1 for c in complaints if c["status"] == "Resolved")

    stats = {
        "total": total,
        "pending": pending,
        "in_progress": in_prog,
        "resolved": resolved,
    }

    recent_logs = get_activity_logs(limit=10)

    return render_template(
        "profile.html",
        user=user,
        complaints=complaints,
        stats=stats,
        recent_logs=recent_logs,
    )


# --------------------------------------------------------------------------
# Admin Console (Enterprise Panel)
# --------------------------------------------------------------------------
@main_bp.route("/admin", methods=["GET"])
@admin_required
def admin_dashboard():
    """Enterprise administrator management console with filters & KPI metrics."""
    category_filter = request.args.get("category", "")
    priority_filter = request.args.get("priority", "")
    status_filter = request.args.get("status", "")
    department_filter = request.args.get("department", "")
    search = request.args.get("search", "").strip()
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    complaints = get_complaints(
        search=search,
        category=category_filter,
        priority=priority_filter,
        status=status_filter,
        department=department_filter,
        date_from=date_from,
        date_to=date_to,
    )

    stats = get_complaint_stats()
    users = get_all_users()
    activity_logs = get_activity_logs(limit=25)

    return render_template(
        "admin.html",
        complaints=complaints,
        stats=stats,
        users=users,
        activity_logs=activity_logs,
        status_options=STATUS_OPTIONS,
        priority_options=PRIORITY_OPTIONS,
        categories=list(DEPARTMENT_MAP.keys()),
        departments=list(DEPARTMENT_MAP.values()),
        department_heads=DEPARTMENT_HEADS,
        filters={
            "category": category_filter,
            "priority": priority_filter,
            "status": status_filter,
            "department": department_filter,
            "search": search,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


@main_bp.route("/admin/update/<int:complaint_id>", methods=["POST"])
@admin_required
def update_status(complaint_id):
    """Update grievance status, department routing, priority and resolution notes."""
    complaint = get_complaint_by_id(complaint_id)
    if not complaint:
        flash("Grievance docket not found.", "error")
        return redirect(url_for("main.admin_dashboard"))

    old_status = complaint["status"]
    new_status = request.form.get("status", old_status)
    new_dept = request.form.get("department", complaint["department"])
    new_priority = request.form.get("priority", complaint["priority"])
    admin_notes = request.form.get("admin_notes", "").strip()
    officer = request.form.get("assigned_officer", "").strip()

    update_complaint_details(
        complaint_id=complaint_id,
        department=new_dept,
        priority=new_priority,
        status=new_status,
        notes=admin_notes if admin_notes else None,
        officer=officer if officer else None,
    )

    log_activity(
        session.get("user_name", "Admin"),
        f"Updated docket status to '{new_status}' (Dept: {new_dept}, Prio: {new_priority})",
        complaint["ticket_id"],
    )

    # In-app notification for student
    create_notification(
        user_id=complaint["student_id"],
        user_email=complaint["email"],
        title=f"Grievance Status: {new_status}",
        message=f"Docket {complaint['ticket_id']} has been updated to '{new_status}'. Assigned department: {new_dept}.",
        n_type="status_updated",
        ticket_id=complaint["ticket_id"],
    )

    # Email notification to student
    if complaint["email"]:
        email_body = [
            f"Dear {complaint['student_name']},",
            f"The status of your campus grievance docket <strong>{complaint['ticket_id']}</strong> has been updated.",
            f"Updated Status: <strong>{new_status}</strong> (Previously: {old_status}).",
            f"Assigned Department: <strong>{new_dept}</strong>",
        ]
        if admin_notes:
            email_body.append(f"Official Remarks: <em>\"{admin_notes}\"</em>")
        if new_status == "Resolved":
            email_body.append("Your complaint has been marked as RESOLVED by the designated authority.")

        meta = {
            "Ticket ID": complaint["ticket_id"],
            "Status": new_status,
            "Department": new_dept,
            "Priority": new_priority,
        }
        track_url = request.host_url.rstrip("/") + url_for("main.student_dashboard")
        html_msg = render_html_email(
            title=f"Status Update: {complaint['ticket_id']}",
            recipient_name=complaint["student_name"],
            body_paragraphs=email_body,
            cta_text="Inspect Docket in Portal",
            cta_url=track_url,
            meta_badges=meta,
        )
        send_email(
            to_email=complaint["email"],
            subject=f"[Status Update] Complaint {complaint['ticket_id']} is now {new_status}",
            html_content=html_msg,
        )

    flash(f"Complaint {complaint['ticket_id']} successfully updated to {new_status}.", "success")
    return redirect(url_for("main.admin_dashboard", **request.args))


@main_bp.route("/admin/delete/<int:complaint_id>", methods=["POST"])
@admin_required
def delete_complaint(complaint_id):
    """Delete complaint docket permanently."""
    complaint = get_complaint_by_id(complaint_id)
    if complaint:
        log_activity(session.get("user_name", "Admin"), "Deleted grievance docket", complaint["ticket_id"])
        delete_complaint_by_id(complaint_id)
        flash(f"Complaint {complaint['ticket_id']} permanently removed.", "info")
    return redirect(url_for("main.admin_dashboard", **request.args))


@main_bp.route("/admin/complaint/<ticket_id>")
def complaint_detail(ticket_id):
    """View complete complaint docket with AI triage breakdown and timeline."""
    complaint = get_complaint_by_ticket(ticket_id)
    if not complaint:
        flash(f"Docket {ticket_id} not found.", "error")
        return redirect(url_for("main.student_dashboard"))

    is_admin = session.get("user_role") == "admin"
    is_owner = session.get("user_id") and session.get("user_id") == complaint["student_id"]
    is_email = session.get("user_email") and session.get("user_email").lower() == (complaint["email"] or "").lower()

    if not (is_admin or is_owner or is_email):
        flash("Access denied: You do not hold credentials to view this docket.", "error")
        return redirect(url_for("main.student_dashboard"))

    ai_details = classify_complaint(complaint["complaint_text"])

    return render_template(
        "complaint_detail.html",
        complaint=complaint,
        ai_details=ai_details,
        is_admin=is_admin,
    )


# --------------------------------------------------------------------------
# Analytics Dashboard (6 Chart.js Visualizations)
# --------------------------------------------------------------------------
@main_bp.route("/analytics")
@admin_required
def analytics():
    """Analytics dashboard presenting 6 interactive charts and SLA metrics."""
    stats = get_complaint_stats()
    leaderboard = get_department_leaderboard()
    return render_template(
        "analytics.html",
        stats=stats,
        leaderboard=leaderboard,
        departments=list(DEPARTMENT_MAP.values()),
        categories=list(DEPARTMENT_MAP.keys()),
    )


@main_bp.route("/api/analytics-data")
@admin_required
def api_analytics_data():
    """JSON API serving aggregated data for 6 Chart.js components."""
    department = request.args.get("department", "").strip()
    date_range = request.args.get("date_range", "all").strip()

    data = get_analytics_data(department=department or None, date_range=date_range)
    return jsonify(data)


@main_bp.route("/api/classify", methods=["POST"])
@main_bp.route("/api/live-triage", methods=["POST"])
def api_classify():
    """Real-time complaint classifier for dynamic UI feedback."""
    data = request.get_json(silent=True) or {}
    text = data.get("text", "") or data.get("description", "") or request.form.get("text", "") or request.form.get("description", "")

    if not text.strip():
        return jsonify({"error": "No description text provided", "status": "error"}), 400

    result = classify_complaint(text.strip())
    result["status"] = "ok"
    return jsonify(result)


# --------------------------------------------------------------------------
# Reports System (PDF & Excel)
# --------------------------------------------------------------------------
@main_bp.route("/reports")
@admin_required
def reports():
    """Department and institutional reporting hub with export actions."""
    dept = request.args.get("department", "")
    status = request.args.get("status", "")
    category = request.args.get("category", "")
    priority = request.args.get("priority", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    complaints = get_complaints(
        department=dept,
        status=status,
        category=category,
        priority=priority,
        date_from=date_from,
        date_to=date_to,
    )

    total = len(complaints)
    pending = sum(1 for c in complaints if c["status"] == "Pending")
    in_prog = sum(1 for c in complaints if c["status"] == "In Progress")
    resolved = sum(1 for c in complaints if c["status"] == "Resolved")

    report_stats = {
        "total": total,
        "pending": pending,
        "in_progress": in_prog,
        "resolved": resolved,
        "resolution_rate": round((resolved / total * 100), 1) if total > 0 else 0.0,
    }

    return render_template(
        "reports.html",
        complaints=complaints,
        report_stats=report_stats,
        departments=list(DEPARTMENT_MAP.values()),
        categories=list(DEPARTMENT_MAP.keys()),
        status_options=STATUS_OPTIONS,
        priority_options=PRIORITY_OPTIONS,
        filters={
            "department": dept,
            "status": status,
            "category": category,
            "priority": priority,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


@main_bp.route("/export/pdf/complaint/<ticket_id>")
def export_complaint_pdf(ticket_id):
    """Download individual grievance docket PDF (ReportLab)."""
    complaint = get_complaint_by_ticket(ticket_id)
    if not complaint:
        flash("Complaint record not found.", "error")
        return redirect(url_for("main.admin_dashboard"))

    pdf_bytes = generate_complaint_pdf(complaint)
    filename = f"docket_{ticket_id}.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@main_bp.route("/export/pdf/department/<path:department_name>")
@admin_required
def export_department_pdf(department_name):
    """Download department-level summary audit PDF (ReportLab)."""
    complaints = get_complaints(department=department_name)
    pdf_bytes = generate_department_report_pdf(department_name, complaints)
    safe_name = department_name.replace(" ", "_").replace("&", "and")
    filename = f"department_audit_{safe_name}.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@main_bp.route("/export/pdf/system")
@admin_required
def export_system_pdf():
    """Download institutional university audit report PDF (ReportLab)."""
    complaints = get_complaints()
    stats = get_complaint_stats()
    pdf_bytes = generate_system_report_pdf(stats, complaints)
    filename = f"campus_grievance_audit_{datetime.now().strftime('%Y%m%d')}.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@main_bp.route("/export/excel")
@admin_required
def export_excel():
    """Download filtered complaints dataset as Excel (.xlsx) workbook."""
    dept = request.args.get("department", "")
    status = request.args.get("status", "")
    category = request.args.get("category", "")
    priority = request.args.get("priority", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    complaints = get_complaints(
        department=dept,
        status=status,
        category=category,
        priority=priority,
        date_from=date_from,
        date_to=date_to,
    )
    stats = get_complaint_stats()

    excel_bytes = generate_excel_report(complaints, stats)
    filename = f"campus_complaints_report_{datetime.now().strftime('%Y%m%d')}.xlsx"
    return Response(
        excel_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@main_bp.route("/export/csv")
@admin_required
def export_csv():
    """Download complaints dataset as CSV."""
    complaints = get_complaints(
        department=request.args.get("department", ""),
        status=request.args.get("status", ""),
        category=request.args.get("category", ""),
        priority=request.args.get("priority", ""),
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Ticket ID", "Student Name", "Roll No", "Email", "Category", "Department", "Priority", "Status", "Confidence", "Date Filed", "Grievance Description"])

    for c in complaints:
        writer.writerow([
            c["ticket_id"],
            c["student_name"],
            c["roll_no"] or "",
            c["email"] or "",
            c["category"],
            c["department"],
            c["priority"],
            c["status"],
            f"{c['confidence']}%",
            c["created_at"],
            c["complaint_text"].replace("\n", " "),
        ])

    csv_bytes = output.getvalue().encode("utf-8")
    filename = f"complaints_export_{datetime.now().strftime('%Y%m%d')}.csv"
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# --------------------------------------------------------------------------
# Notifications API
# --------------------------------------------------------------------------
@main_bp.route("/api/notifications")
def api_notifications():
    """Fetch unread count and latest notifications for navbar."""
    is_admin = session.get("user_role") == "admin"
    user_id = session.get("user_id")
    user_email = session.get("user_email")

    if not user_id and not is_admin:
        return jsonify({"unread_count": 0, "notifications": []})

    unread_count = get_unread_notifications_count(user_id=user_id, user_email=user_email, is_admin=is_admin)
    rows = get_notifications(user_id=user_id, user_email=user_email, is_admin=is_admin, limit=8)

    notifs = []
    for r in rows:
        notifs.append({
            "id": r["id"],
            "title": r["title"],
            "message": r["message"],
            "type": r["type"],
            "ticket_id": r["ticket_id"],
            "is_read": bool(r["is_read"]),
            "created_at": r["created_at"],
        })

    return jsonify({"unread_count": unread_count, "notifications": notifs})


@main_bp.route("/api/notifications/read", methods=["POST"])
def api_notifications_read():
    """Mark all active notifications as read."""
    is_admin = session.get("user_role") == "admin"
    user_id = session.get("user_id")
    user_email = session.get("user_email")

    mark_notifications_read(user_id=user_id, user_email=user_email, is_admin=is_admin)
    return jsonify({"status": "success"})


# --------------------------------------------------------------------------
# Contact Form Handler
# --------------------------------------------------------------------------
@main_bp.route("/contact", methods=["POST"])
def contact():
    """Process landing page contact inquiries."""
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    create_notification(
        user_id=None,
        user_email=None,
        title=f"Campus Inquiry: {subject or 'General'}",
        message=f"From {name} ({email}): {message[:140]}",
        n_type="admin_announcement",
    )

    log_activity(name or "Visitor", "Submitted inquiry from landing page", email)
    flash("Thank you! Your message has been routed to the campus administration desk.", "success")
    return redirect(url_for("main.index") + "#contact")
