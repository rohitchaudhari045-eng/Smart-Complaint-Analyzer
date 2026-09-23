"""
Smart Complaint Analyzer — Flask Application Entry Point.
AI-Powered Campus Grievance Redressal SaaS Platform.
"""

import os
from datetime import datetime, timedelta
from flask import Flask, render_template, session, url_for
from werkzeug.routing.exceptions import BuildError

from database import (
    init_db, close_db, seed_demo_data, get_unread_notifications_count,
    get_complaint_stats, DEPARTMENT_MAP
)
from routes import main_bp
from utils import train_models

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "sca-enterprise-secret-key-2026-x9v8")
app.permanent_session_lifetime = timedelta(days=7)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max upload

# Teardown database connection per request
app.teardown_appcontext(close_db)

# Register route blueprint
app.register_blueprint(main_bp)

# Smart url_for that handles both 'main.<endpoint>' and bare endpoint names
_orig_url_for = url_for

def smart_url_for(endpoint, **values):
    try:
        return _orig_url_for(endpoint, **values)
    except BuildError:
        if not endpoint.startswith("main."):
            try:
                return _orig_url_for(f"main.{endpoint}", **values)
            except BuildError:
                pass
        elif endpoint.startswith("main."):
            try:
                return _orig_url_for(endpoint[5:], **values)
            except BuildError:
                pass
        raise

app.jinja_env.globals["url_for"] = smart_url_for


# --------------------------------------------------------------------------
# Global Template Context Processor
# --------------------------------------------------------------------------
@app.context_processor
def inject_global_vars():
    """Expose user info, notifications badge, year, and theme to all templates."""
    user = None
    unread_count = 0
    user_avatar = ""

    if "user_id" in session:
        user = {
            "id": session.get("user_id"),
            "name": session.get("user_name"),
            "email": session.get("user_email"),
            "role": session.get("user_role"),
            "roll_no": session.get("user_roll"),
            "avatar": session.get("user_avatar", ""),
        }
        is_admin = session.get("user_role") == "admin"
        try:
            unread_count = get_unread_notifications_count(
                user_id=session.get("user_id"),
                user_email=session.get("user_email"),
                is_admin=is_admin,
            )
        except Exception:
            unread_count = 0

    return {
        "current_user": user,
        "unread_notifications_count": unread_count,
        "current_year": datetime.now().year,
        "department_map": DEPARTMENT_MAP,
    }


# --------------------------------------------------------------------------
# Custom Error Handlers
# --------------------------------------------------------------------------
@app.errorhandler(404)
def page_not_found(e):
    stats = {}
    try:
        stats = get_complaint_stats()
    except Exception:
        pass
    return render_template(
        "landing.html",
        error_msg="Page not found (404)",
        stats=stats,
        departments=list(DEPARTMENT_MAP.values()),
        leaderboard=[],
    ), 404


@app.errorhandler(500)
def server_error(e):
    stats = {}
    try:
        stats = get_complaint_stats()
    except Exception:
        pass
    return render_template(
        "landing.html",
        error_msg="An unexpected server error occurred (500)",
        stats=stats,
        departments=list(DEPARTMENT_MAP.values()),
        leaderboard=[],
    ), 500


# --------------------------------------------------------------------------
# Application Bootstrap
# --------------------------------------------------------------------------
def bootstrap_app():
    """Prime the database schema, seed demo data, and train ML models."""
    init_db()
    seed_demo_data()
    train_models()
    print("[Smart Complaint Analyzer] System initialised. AI models primed. [OK]")


bootstrap_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
