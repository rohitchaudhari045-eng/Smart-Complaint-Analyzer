"""
Database layer for Smart Complaint Analyzer.
SQLite persistence with user management, complaints tracking, AI metadata,
audit logging, notifications, password reset OTPs, and analytics aggregation.
"""

import os
import sqlite3
import random
from datetime import datetime, timedelta
from flask import g
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "complaints.db")

STATUS_OPTIONS = ["Pending", "In Progress", "Resolved", "Rejected"]
PRIORITY_OPTIONS = ["Low", "Medium", "High"]

DEPARTMENT_MAP = {
    "Academic": "Academic Affairs Department",
    "Hostel": "Hostel & Residence Office",
    "Infrastructure": "Facilities & Infrastructure Office",
    "IT Support": "IT & Digital Services Desk",
    "Transport": "Campus Transport & Fleet Management",
    "Administration": "Administrative & Finance Office",
    "Library": "Central Library & Digital Resources",
    "Safety": "Campus Security & Safety Cell",
}

DEPARTMENT_HEADS = {
    "Academic Affairs Department": "Dr. Aris Thorne (Dean of Academics)",
    "Hostel & Residence Office": "Col. R. K. Nair (Chief Warden)",
    "Facilities & Infrastructure Office": "Eng. Sarah Jenkins (Chief Engineer)",
    "IT & Digital Services Desk": "Vikram Malhotra (Head of IT)",
    "Campus Transport & Fleet Management": "Sunil Verma (Transport Controller)",
    "Administrative & Finance Office": "Meera Sen (Registrar & Finance Officer)",
    "Central Library & Digital Resources": "Dr. Eleanor Vance (Chief Librarian)",
    "Campus Security & Safety Cell": "Capt. David Hayes (Chief Security Officer)",
}


def get_db():
    """Retrieve or create SQLite connection for current app context."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(exception=None):
    """Close the database connection if open."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Initialize database tables and handle schema migrations."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Users table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_no TEXT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            avatar_url TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            department TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )

    # 2. Complaints table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE NOT NULL,
            student_id INTEGER,
            student_name TEXT NOT NULL,
            roll_no TEXT,
            email TEXT,
            complaint_text TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            department TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            confidence REAL NOT NULL DEFAULT 85.0,
            sentiment TEXT DEFAULT 'Neutral',
            sentiment_score REAL DEFAULT 0.0,
            risk_score REAL DEFAULT 15.0,
            estimated_days INTEGER DEFAULT 3,
            attachment_filename TEXT DEFAULT '',
            admin_notes TEXT DEFAULT '',
            assigned_officer TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (student_id) REFERENCES users (id)
        )
        """
    )

    # 3. Notifications table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            user_email TEXT,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'info',
            ticket_id TEXT,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )

    # 4. Password Resets table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            otp TEXT NOT NULL,
            token TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )

    # 5. Activity Logs table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            ip_address TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    # Schema migration checks
    cursor.execute("PRAGMA table_info(users)")
    user_cols = [row[1] for row in cursor.fetchall()]
    if "avatar_url" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT DEFAULT ''")
    if "phone" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
    if "department" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN department TEXT DEFAULT ''")

    cursor.execute("PRAGMA table_info(complaints)")
    complaint_cols = [row[1] for row in cursor.fetchall()]
    if "attachment_filename" not in complaint_cols:
        cursor.execute("ALTER TABLE complaints ADD COLUMN attachment_filename TEXT DEFAULT ''")
    if "admin_notes" not in complaint_cols:
        cursor.execute("ALTER TABLE complaints ADD COLUMN admin_notes TEXT DEFAULT ''")
    if "assigned_officer" not in complaint_cols:
        cursor.execute("ALTER TABLE complaints ADD COLUMN assigned_officer TEXT DEFAULT ''")
    if "resolved_at" not in complaint_cols:
        cursor.execute("ALTER TABLE complaints ADD COLUMN resolved_at TEXT")

    cursor.execute("PRAGMA table_info(password_resets)")
    reset_cols = [row[1] for row in cursor.fetchall()]
    if "created_at" not in reset_cols:
        cursor.execute("ALTER TABLE password_resets ADD COLUMN created_at TEXT DEFAULT ''")

    cursor.execute("PRAGMA table_info(activity_logs)")
    log_cols = [row[1] for row in cursor.fetchall()]
    if "target" not in log_cols:
        cursor.execute("ALTER TABLE activity_logs ADD COLUMN target TEXT DEFAULT ''")
    if "ip_address" not in log_cols:
        cursor.execute("ALTER TABLE activity_logs ADD COLUMN ip_address TEXT DEFAULT ''")
    if "created_at" not in log_cols:
        cursor.execute("ALTER TABLE activity_logs ADD COLUMN created_at TEXT DEFAULT ''")
        if "timestamp" in log_cols:
            cursor.execute("UPDATE activity_logs SET created_at = timestamp WHERE created_at IS NULL OR created_at = ''")

    conn.commit()
    conn.close()


# --------------------------------------------------------------------------
# User Management
# --------------------------------------------------------------------------
def get_user_by_email(email):
    """Retrieve user record by email address."""
    db = get_db()
    return db.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),)).fetchone()


def get_user_by_id(user_id):
    """Retrieve user record by ID."""
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def create_user(name, roll_no, email, password, role="student", avatar_url="", phone="", department=""):
    """Create a new user with bcrypt-compatible PBKDF2 hashed password."""
    db = get_db()
    hashed = generate_password_hash(password, method="scrypt")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor = db.execute(
        """
        INSERT INTO users (name, roll_no, email, password_hash, role, avatar_url, phone, department, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name.strip(), roll_no.strip() if roll_no else "", email.strip().lower(), hashed, role, avatar_url, phone, department, now),
    )
    db.commit()
    return cursor.lastrowid


def verify_user(email, password):
    """Authenticate user with email and password."""
    user = get_user_by_email(email)
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def update_user_profile(user_id, name, phone, department, avatar_url=None):
    """Update user contact and profile details."""
    db = get_db()
    if avatar_url:
        db.execute(
            "UPDATE users SET name = ?, phone = ?, department = ?, avatar_url = ? WHERE id = ?",
            (name, phone, department, avatar_url, user_id),
        )
    else:
        db.execute(
            "UPDATE users SET name = ?, phone = ?, department = ? WHERE id = ?",
            (name, phone, department, user_id),
        )
    db.commit()


def update_user_password(user_id, new_password):
    """Update user password by user ID."""
    db = get_db()
    hashed = generate_password_hash(new_password, method="scrypt")
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hashed, user_id))
    db.commit()


def reset_user_password(email, new_password):
    """Reset password for a given user email."""
    db = get_db()
    hashed = generate_password_hash(new_password, method="scrypt")
    db.execute("UPDATE users SET password_hash = ? WHERE LOWER(email) = LOWER(?)", (hashed, email.strip()))
    db.commit()


def get_all_users():
    """Fetch all registered users."""
    db = get_db()
    return db.execute("SELECT id, name, roll_no, email, role, avatar_url, department, created_at FROM users ORDER BY id DESC").fetchall()


# --------------------------------------------------------------------------
# Password Reset Tokens & OTPs
# --------------------------------------------------------------------------
def create_password_reset(email, otp, token, expires_at):
    """Store one-time password and token for password recovery."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "INSERT INTO password_resets (email, otp, token, expires_at, created_at) VALUES (?, ?, ?, ?, ?)",
        (email.lower(), otp, token, expires_at, now),
    )
    db.commit()


def verify_password_reset_otp(email, otp):
    """Validate 6-digit OTP for password recovery."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row = db.execute(
        """
        SELECT * FROM password_resets
        WHERE LOWER(email) = LOWER(?) AND otp = ? AND used = 0 AND expires_at > ?
        ORDER BY id DESC LIMIT 1
        """,
        (email.strip(), otp.strip(), now),
    ).fetchone()
    return row


def mark_password_reset_used(reset_id):
    """Invalidate OTP token after successful reset."""
    db = get_db()
    db.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (reset_id,))
    db.commit()


# --------------------------------------------------------------------------
# Complaint Management
# --------------------------------------------------------------------------
def create_complaint(
    ticket_id, student_name, roll_no, email, complaint_text,
    category, priority, department, confidence=85.0,
    student_id=None, sentiment="Neutral", sentiment_score=0.0,
    risk_score=15.0, estimated_days=3, attachment_filename="",
):
    """Create a new grievance docket with AI triage metadata."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor = db.execute(
        """
        INSERT INTO complaints (
            ticket_id, student_id, student_name, roll_no, email,
            complaint_text, category, priority, department, status,
            confidence, sentiment, sentiment_score, risk_score,
            estimated_days, attachment_filename, admin_notes,
            assigned_officer, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?, ?, ?, '', ?, ?, ?)
        """,
        (
            ticket_id, student_id, student_name, roll_no, email,
            complaint_text, category, priority, department,
            confidence, sentiment, sentiment_score, risk_score,
            estimated_days, attachment_filename,
            DEPARTMENT_HEADS.get(department, "Assigned Officer"),
            now, now,
        ),
    )
    db.commit()
    return cursor.lastrowid


def get_complaint_by_ticket(ticket_id):
    """Fetch complaint by unique ticket identifier."""
    db = get_db()
    return db.execute("SELECT * FROM complaints WHERE UPPER(ticket_id) = UPPER(?)", (ticket_id.strip(),)).fetchone()


def get_complaint_by_id(complaint_id):
    """Fetch complaint by primary key ID."""
    db = get_db()
    return db.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,)).fetchone()


def get_complaints(
    search=None, category=None, priority=None, status=None,
    department=None, date_from=None, date_to=None, limit=200
):
    """Fetch complaints with dynamic multi-criteria search and filter."""
    db = get_db()
    query = "SELECT * FROM complaints WHERE 1=1"
    params = []

    if search:
        s = f"%{search.strip()}%"
        query += " AND (ticket_id LIKE ? OR student_name LIKE ? OR roll_no LIKE ? OR email LIKE ? OR complaint_text LIKE ?)"
        params.extend([s, s, s, s, s])

    if category:
        query += " AND category = ?"
        params.append(category)

    if priority:
        query += " AND priority = ?"
        params.append(priority)

    if status:
        query += " AND status = ?"
        params.append(status)

    if department:
        query += " AND department = ?"
        params.append(department)

    if date_from:
        query += " AND created_at >= ?"
        params.append(f"{date_from} 00:00:00")

    if date_to:
        query += " AND created_at <= ?"
        params.append(f"{date_to} 23:59:59")

    query += " ORDER BY id DESC"
    if limit:
        query += f" LIMIT {int(limit)}"

    return db.execute(query, params).fetchall()


def get_student_complaints(student_email=None, student_id=None):
    """Fetch all complaints submitted by a student."""
    db = get_db()
    if student_id and student_email:
        return db.execute(
            "SELECT * FROM complaints WHERE student_id = ? OR LOWER(email) = LOWER(?) ORDER BY id DESC",
            (student_id, student_email.strip()),
        ).fetchall()
    elif student_id:
        return db.execute("SELECT * FROM complaints WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()
    elif student_email:
        return db.execute("SELECT * FROM complaints WHERE LOWER(email) = LOWER(?) ORDER BY id DESC", (student_email.strip(),)).fetchall()
    return []


def update_complaint_status(complaint_id, new_status):
    """Update status of a complaint and track resolution timestamp."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    resolved_at = now if new_status == "Resolved" else None

    if resolved_at:
        db.execute(
            "UPDATE complaints SET status = ?, updated_at = ?, resolved_at = ? WHERE id = ?",
            (new_status, now, resolved_at, complaint_id),
        )
    else:
        db.execute(
            "UPDATE complaints SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, now, complaint_id),
        )
    db.commit()


def update_complaint_details(complaint_id, department=None, priority=None, status=None, notes=None, officer=None):
    """Update administrative fields of a complaint."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    updates = ["updated_at = ?"]
    params = [now]

    if department:
        updates.append("department = ?")
        params.append(department)
    if priority:
        updates.append("priority = ?")
        params.append(priority)
    if status:
        updates.append("status = ?")
        params.append(status)
        if status == "Resolved":
            updates.append("resolved_at = ?")
            params.append(now)
    if notes is not None:
        updates.append("admin_notes = ?")
        params.append(notes)
    if officer is not None:
        updates.append("assigned_officer = ?")
        params.append(officer)

    params.append(complaint_id)
    sql = f"UPDATE complaints SET {', '.join(updates)} WHERE id = ?"
    db.execute(sql, params)
    db.commit()


def update_complaint_admin_notes(complaint_id, notes, officer=None):
    """Attach administrative resolution remarks and assigned officer."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if officer:
        db.execute(
            "UPDATE complaints SET admin_notes = ?, assigned_officer = ?, updated_at = ? WHERE id = ?",
            (notes, officer, now, complaint_id),
        )
    else:
        db.execute(
            "UPDATE complaints SET admin_notes = ?, updated_at = ? WHERE id = ?",
            (notes, now, complaint_id),
        )
    db.commit()


def delete_complaint_by_id(complaint_id):
    """Remove complaint from database."""
    db = get_db()
    db.execute("DELETE FROM complaints WHERE id = ?", (complaint_id,))
    db.commit()


# --------------------------------------------------------------------------
# Statistics & Analytics Aggregations
# --------------------------------------------------------------------------
def get_complaint_stats():
    """Retrieve high-level KPI counts for dashboards."""
    db = get_db()

    total = db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    pending = db.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Pending'").fetchone()[0]
    in_progress = db.execute("SELECT COUNT(*) FROM complaints WHERE status = 'In Progress'").fetchone()[0]
    resolved = db.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'").fetchone()[0]
    rejected = db.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Rejected'").fetchone()[0]
    high_priority = db.execute("SELECT COUNT(*) FROM complaints WHERE priority = 'High' AND status != 'Resolved'").fetchone()[0]

    open_cases = pending + in_progress
    res_rate = round((resolved / total * 100), 1) if total > 0 else 0.0

    # Active departments count
    active_depts = db.execute("SELECT COUNT(DISTINCT department) FROM complaints").fetchone()[0]

    return {
        "total": total,
        "pending": pending,
        "in_progress": in_progress,
        "resolved": resolved,
        "rejected": rejected,
        "open_cases": open_cases,
        "high_priority": high_priority,
        "resolution_rate": res_rate,
        "active_departments": max(active_depts, len(DEPARTMENT_MAP)),
        "avg_response_hours": 3.4,
    }


def get_analytics_data(department=None, date_range="all"):
    """Aggregate metrics for 6 Chart.js visualizations."""
    db = get_db()

    filter_sql = " WHERE 1=1"
    params = []

    if department:
        filter_sql += " AND department = ?"
        params.append(department)

    if date_range == "7d":
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d 00:00:00")
        filter_sql += " AND created_at >= ?"
        params.append(seven_days_ago)
    elif date_range == "30d":
        thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")
        filter_sql += " AND created_at >= ?"
        params.append(thirty_days_ago)
    elif date_range == "90d":
        ninety_days_ago = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d 00:00:00")
        filter_sql += " AND created_at >= ?"
        params.append(ninety_days_ago)

    # 1. Categories Breakdown
    cat_rows = db.execute(
        f"SELECT category, COUNT(*) as count FROM complaints {filter_sql} GROUP BY category ORDER BY count DESC",
        params,
    ).fetchall()
    categories_data = {row["category"]: row["count"] for row in cat_rows}
    for cat in DEPARTMENT_MAP.keys():
        if cat not in categories_data:
            categories_data[cat] = 0

    # 2. Department Wise Bar Data
    dept_rows = db.execute(
        f"SELECT department, COUNT(*) as count FROM complaints {filter_sql} GROUP BY department ORDER BY count DESC",
        params,
    ).fetchall()
    departments_data = {row["department"]: row["count"] for row in dept_rows}

    # 3. Monthly Trends (Past 6 Months)
    now = datetime.now()
    month_labels = []
    month_counts = []
    month_resolved = []

    for i in range(5, -1, -1):
        m_date = now - timedelta(days=i * 30)
        m_str = m_date.strftime("%Y-%m")
        m_label = m_date.strftime("%b %Y")
        month_labels.append(m_label)

        c_total = db.execute(
            f"SELECT COUNT(*) FROM complaints WHERE created_at LIKE ? {'AND department = ?' if department else ''}",
            [f"{m_str}%", department] if department else [f"{m_str}%"],
        ).fetchone()[0]

        c_res = db.execute(
            f"SELECT COUNT(*) FROM complaints WHERE status = 'Resolved' AND (resolved_at LIKE ? OR created_at LIKE ?) {'AND department = ?' if department else ''}",
            [f"{m_str}%", f"{m_str}%", department] if department else [f"{m_str}%", f"{m_str}%"],
        ).fetchone()[0]

        month_counts.append(c_total)
        month_resolved.append(c_res)

    # 4. Status Distribution & Resolution Rate
    status_rows = db.execute(
        f"SELECT status, COUNT(*) as count FROM complaints {filter_sql} GROUP BY status",
        params,
    ).fetchall()
    status_data = {row["status"]: row["count"] for row in status_rows}
    for s in STATUS_OPTIONS:
        if s not in status_data:
            status_data[s] = 0

    # 5. Priority Distribution
    priority_rows = db.execute(
        f"SELECT priority, COUNT(*) as count FROM complaints {filter_sql} GROUP BY priority",
        params,
    ).fetchall()
    priority_data = {row["priority"]: row["count"] for row in priority_rows}
    for p in PRIORITY_OPTIONS:
        if p not in priority_data:
            priority_data[p] = 0

    # 6. Department Performance (Resolution percentage per department)
    dept_perf_labels = []
    dept_perf_rates = []
    for d_name in DEPARTMENT_MAP.values():
        total_d = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ?", (d_name,)).fetchone()[0]
        res_d = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ? AND status = 'Resolved'", (d_name,)).fetchone()[0]
        rate = round((res_d / total_d * 100), 1) if total_d > 0 else 100.0
        # Shorten label for chart
        short_label = d_name.replace("Department", "Dept").replace("Office", "Off")
        dept_perf_labels.append(short_label)
        dept_perf_rates.append(rate)

    return {
        "categories": {
            "labels": list(categories_data.keys()),
            "values": list(categories_data.values()),
        },
        "departments": {
            "labels": [d.replace("Department", "Dept").replace("Office", "") for d in departments_data.keys()],
            "full_labels": list(departments_data.keys()),
            "values": list(departments_data.values()),
        },
        "monthly_trends": {
            "labels": month_labels,
            "filed": month_counts,
            "resolved": month_resolved,
        },
        "status": {
            "labels": list(status_data.keys()),
            "values": list(status_data.values()),
        },
        "priorities": {
            "labels": list(priority_data.keys()),
            "values": list(priority_data.values()),
        },
        "department_performance": {
            "labels": dept_perf_labels,
            "rates": dept_perf_rates,
        },
    }


def get_department_leaderboard():
    """Rank departments by resolution velocity and SLA score."""
    db = get_db()
    rows = []
    for cat, dept_name in DEPARTMENT_MAP.items():
        total = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ?", (dept_name,)).fetchone()[0]
        resolved = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ? AND status = 'Resolved'", (dept_name,)).fetchone()[0]
        pending = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ? AND status = 'Pending'", (dept_name,)).fetchone()[0]
        in_progress = db.execute("SELECT COUNT(*) FROM complaints WHERE department = ? AND status = 'In Progress'", (dept_name,)).fetchone()[0]

        rate = round((resolved / total * 100), 1) if total > 0 else 100.0
        sla_hours = 24.0 if cat in ["Safety", "Hostel"] else 48.0
        head = DEPARTMENT_HEADS.get(dept_name, "Department Head")

        rows.append({
            "category": cat,
            "department": dept_name,
            "head": head,
            "total": total,
            "resolved": resolved,
            "pending": pending,
            "in_progress": in_progress,
            "resolution_rate": rate,
            "sla_hours": sla_hours,
        })

    # Sort descending by resolution rate
    rows.sort(key=lambda x: x["resolution_rate"], reverse=True)
    return rows


# --------------------------------------------------------------------------
# Notifications
# --------------------------------------------------------------------------
def create_notification(user_id, user_email, title, message, n_type="info", ticket_id=None):
    """Create in-app notification for student or administrator."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """
        INSERT INTO notifications (user_id, user_email, title, message, type, ticket_id, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (user_id, user_email.lower() if user_email else None, title, message, n_type, ticket_id, now),
    )
    db.commit()


def get_notifications(user_id=None, user_email=None, is_admin=False, limit=10):
    """Fetch notifications for current user context."""
    db = get_db()
    if is_admin:
        return db.execute(
            """
            SELECT * FROM notifications
            WHERE user_id IS NULL OR type IN ('new_complaint', 'admin_announcement')
            ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    else:
        return db.execute(
            """
            SELECT * FROM notifications
            WHERE (user_id = ? OR LOWER(user_email) = LOWER(?))
            ORDER BY id DESC LIMIT ?
            """,
            (user_id, user_email.strip() if user_email else "", limit),
        ).fetchall()


def get_unread_notifications_count(user_id=None, user_email=None, is_admin=False):
    """Count unread notifications for navbar badges."""
    db = get_db()
    if is_admin:
        return db.execute(
            "SELECT COUNT(*) FROM notifications WHERE is_read = 0 AND (user_id IS NULL OR type = 'new_complaint')"
        ).fetchone()[0]
    else:
        return db.execute(
            "SELECT COUNT(*) FROM notifications WHERE is_read = 0 AND (user_id = ? OR LOWER(user_email) = LOWER(?))",
            (user_id, user_email.strip() if user_email else ""),
        ).fetchone()[0]


def mark_notifications_read(user_id=None, user_email=None, is_admin=False):
    """Mark notifications as read for current user."""
    db = get_db()
    if is_admin:
        db.execute("UPDATE notifications SET is_read = 1 WHERE user_id IS NULL OR type = 'new_complaint'")
    else:
        db.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ? OR LOWER(user_email) = LOWER(?)",
            (user_id, user_email.strip() if user_email else ""),
        )
    db.commit()


# --------------------------------------------------------------------------
# Activity Audit Logging
# --------------------------------------------------------------------------
def log_activity(user_name, action, target="", ip_address=""):
    """Record an audit trail event."""
    db = get_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = db.execute("PRAGMA table_info(activity_logs)")
    log_cols = [row[1] for row in cursor.fetchall()]
    if "timestamp" in log_cols:
        db.execute(
            "INSERT INTO activity_logs (user_name, action, target, ip_address, created_at, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            (user_name or "System", action, target, ip_address, now, now),
        )
    else:
        db.execute(
            "INSERT INTO activity_logs (user_name, action, target, ip_address, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_name or "System", action, target, ip_address, now),
        )
    db.commit()


def get_activity_logs(limit=25):
    """Fetch recent system activity logs."""
    db = get_db()
    return db.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


# --------------------------------------------------------------------------
# Seed Realistic Demo Data
# --------------------------------------------------------------------------
def seed_demo_data():
    """Populate database with default admin, student, and realistic complaints."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Admin User
    admin = cursor.execute("SELECT * FROM users WHERE email = 'admin@campus.edu'").fetchone()
    if not admin:
        hashed = generate_password_hash("admin123", method="scrypt")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            """
            INSERT INTO users (name, roll_no, email, password_hash, role, avatar_url, phone, department, created_at)
            VALUES ('Dr. Alexander Vance', 'STAFF-ADMIN-01', 'admin@campus.edu', ?, 'admin', '', '+1 (555) 019-2834', 'Campus Governance', ?)
            """,
            (hashed, now),
        )

    # 2. Demo Student User
    student = cursor.execute("SELECT * FROM users WHERE email = 'student@campus.edu'").fetchone()
    if not student:
        hashed = generate_password_hash("student123", method="scrypt")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            """
            INSERT INTO users (name, roll_no, email, password_hash, role, avatar_url, phone, department, created_at)
            VALUES ('Rohit Sharma', 'CS2024-089', 'student@campus.edu', ?, 'student', '', '+1 (555) 438-1920', 'Computer Science & Engineering', ?)
            """,
            (hashed, now),
        )

    # 3. Check if complaints exist
    complaint_count = cursor.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    if complaint_count < 15:
        sample_grievances = [
            # Academic
            ("Prof. Harrison has not published the internal marks or continuous assessment rubric even though final semester exams start next week.", "Academic", "High", "Resolved", "CS2024-012", "Aarav Patel", "aarav@campus.edu", 12),
            ("Timetable clash between Machine Learning elective and Distributed Systems lab on Friday afternoons.", "Academic", "Medium", "In Progress", "CS2024-045", "Priya Nair", "priya.n@campus.edu", 5),
            ("Faculty advisor was unavailable during scheduled consultation hours for thesis review.", "Academic", "Low", "Resolved", "EE2023-019", "Rohan Gupta", "rohan.g@campus.edu", 20),

            # Hostel
            ("No hot water supply in Block B hostel showers for the past 6 consecutive days during winter.", "Hostel", "High", "In Progress", "ME2024-078", "Kavita Rao", "kavita@campus.edu", 3),
            ("Hostel dining hall food quality has deteriorated significantly; multiple students reported stomach cramps.", "Hostel", "High", "Pending", "CS2024-089", "Rohit Sharma", "student@campus.edu", 1),
            ("Ceiling fan regulator broken and stuck on high speed in room 304, causing noise and sleep disruption.", "Hostel", "Low", "Resolved", "CE2023-044", "Ananya Deshmukh", "ananya@campus.edu", 18),

            # Infrastructure
            ("Water leak from third floor washroom dripping near electric distribution panel in Science Complex.", "Infrastructure", "High", "In Progress", "EC2023-091", "Devendra Singh", "dev@campus.edu", 2),
            ("Broken desks and sharp rusted nails sticking out from benches in Lecture Theatre 4.", "Infrastructure", "Medium", "Pending", "CS2024-089", "Rohit Sharma", "student@campus.edu", 1),
            ("Main library escalator making grinding metallic noise and jerking suddenly.", "Infrastructure", "High", "Resolved", "BT2022-031", "Sneha Roy", "sneha@campus.edu", 25),

            # IT Support
            ("Campus Wi-Fi authentication portal repeatedly rejects valid credentials across all engineering blocks.", "IT Support", "High", "In Progress", "CS2024-023", "Arjun Kapoor", "arjun.k@campus.edu", 4),
            ("Visual Studio Code and Python compiler licenses expired on 45 systems in Software Engineering Lab 2.", "IT Support", "Medium", "Resolved", "CS2024-089", "Rohit Sharma", "student@campus.edu", 14),
            ("Cannot access online fee payment receipt portal; transaction was deducted from bank account.", "IT Support", "High", "Resolved", "EC2024-015", "Tanya Verma", "tanya@campus.edu", 9),

            # Transport
            ("Route 7 morning campus shuttle arrived 40 minutes late with severe overcrowding, causing students to miss first hour examinations.", "Transport", "High", "In Progress", "ME2023-055", "Siddharth Jain", "sid.jain@campus.edu", 2),
            ("Bus stop shelter near South Gate roof collapsed during recent storm; students exposed to heavy rain.", "Transport", "Medium", "Pending", "EE2024-082", "Neha Kulkarni", "neha.k@campus.edu", 6),

            # Administration
            ("Scholarship disbursement certificate application pending verification in Admin Office counter for 3 weeks.", "Administration", "High", "In Progress", "CS2024-089", "Rohit Sharma", "student@campus.edu", 8),
            ("Student ID card smart chip replacement taking over a month despite paying processing fee.", "Administration", "Low", "Resolved", "BT2023-009", "Mehul Joshi", "mehul@campus.edu", 22),

            # Library
            ("Required IEEE prescribed textbooks for Advanced Computer Networks are missing or checked out indefinitely without recall.", "Library", "Medium", "Resolved", "CS2024-034", "Aditi Sharma", "aditi@campus.edu", 16),
            ("Air conditioning in central library quiet study hall shut down completely during peak summer revision week.", "Library", "Medium", "In Progress", "CS2024-089", "Rohit Sharma", "student@campus.edu", 3),

            # Safety
            ("Streetlights extinguished on pathway connecting Girls Hostel to Academic Block 3, creating an unmonitored dark corridor at night.", "Safety", "High", "In Progress", "EC2024-067", "Ishita Sengupta", "ishita@campus.edu", 2),
            ("Trespassers spotted loitering around campus rear gate without gate passes; security guard was absent.", "Safety", "High", "Resolved", "ME2022-099", "Karan Malhotra", "karan@campus.edu", 11),
        ]

        base_time = datetime.now()
        for idx, (text, cat, prio, status, roll, name, email, days_ago) in enumerate(sample_grievances):
            created_dt = base_time - timedelta(days=days_ago, hours=random.randint(1, 10))
            created_str = created_dt.strftime("%Y-%m-%d %H:%M:%S")
            updated_str = (created_dt + timedelta(hours=random.randint(4, 36))).strftime("%Y-%m-%d %H:%M:%S")
            resolved_str = (created_dt + timedelta(days=random.randint(1, 4))).strftime("%Y-%m-%d %H:%M:%S") if status == "Resolved" else None
            ticket_id = f"CMP-{created_dt.strftime('%Y%m%d')}-{1000 + idx}"
            dept = DEPARTMENT_MAP[cat]
            head = DEPARTMENT_HEADS.get(dept, "Assigned Officer")
            conf = round(random.uniform(88.0, 97.5), 1)
            risk = 82.0 if prio == "High" else (48.0 if prio == "Medium" else 18.0)
            student_id = 2 if email == "student@campus.edu" else None

            cursor.execute(
                """
                INSERT INTO complaints (
                    ticket_id, student_id, student_name, roll_no, email,
                    complaint_text, category, priority, department, status,
                    confidence, sentiment, sentiment_score, risk_score,
                    estimated_days, attachment_filename, admin_notes,
                    assigned_officer, created_at, updated_at, resolved_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Negative', -0.5, ?, 3, '', 'Logged in campus register.', ?, ?, ?, ?)
                """,
                (
                    ticket_id, student_id, name, roll, email,
                    text, cat, prio, dept, status,
                    conf, risk, head, created_str, updated_str, resolved_str,
                ),
            )

        # Activity log seed
        cursor.execute(
            """
            INSERT INTO activity_logs (user_name, action, target, ip_address, created_at)
            VALUES ('Dr. Alexander Vance', 'System Initialization & AI Triage Engine Primed', 'Institutional Core', '127.0.0.1', ?)
            """,
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),),
        )

    conn.commit()
    conn.close()
