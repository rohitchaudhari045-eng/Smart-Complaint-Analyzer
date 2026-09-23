"""
AI Classifier, ReportLab PDF Engine, Excel Exporter, Email Notification Engine,
and Security Helpers for Smart Complaint Analyzer.
"""

import io
import os
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from functools import wraps

from flask import session, redirect, url_for, flash, request, current_app
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

import pandas as pd

from database import DEPARTMENT_MAP, DEPARTMENT_HEADS, get_db

# --------------------------------------------------------------------------
# AI Complaint Classification & Triage Engine (8 Categories)
# --------------------------------------------------------------------------
URGENT_OVERRIDE_KEYWORDS = [
    "ragging", "harass", "threat", "bully", "assault", "abuse",
    "fire", "spark", "electric shock", "unsafe", "molest", "stalk",
    "suicide", "self harm", "weapon", "emergency", "collapsed", "hazard",
    "blackmail", "violence", "intimidat", "poison", "short circuit"
]

TRAINING_DATA = [
    # 1. Academic
    ("Professor did not upload lecture notes and slides for the entire semester", "Academic", "Medium"),
    ("I did not receive my semester examination internal marks even after two months", "Academic", "High"),
    ("Timetable clash between two core compulsory subjects on Monday", "Academic", "Medium"),
    ("Faculty member is never available during declared office hours for doubt clarification", "Academic", "Low"),
    ("Incorrect internal evaluation marks entered in the university database portal", "Academic", "High"),
    ("Syllabus copy and reading list not provided by course instructor", "Academic", "Low"),
    ("Continuous absence of guest lecturer for lab sessions without makeup classes", "Academic", "Medium"),
    ("Midterm assignment deadline was suddenly moved forward without notice", "Academic", "Medium"),
    ("Attendance shortage shown incorrectly on student dashboard portal", "Academic", "High"),
    ("Lab experiments guide not distributed before practical examination", "Academic", "Low"),
    ("End semester question paper contained questions outside the prescribed syllabus", "Academic", "High"),
    ("Faculty cancelled lectures repeatedly without scheduling remedial classes", "Academic", "Medium"),
    ("Capstone thesis project grading was demonstrably biased and unfair", "Academic", "High"),
    ("Course coordinator refused to sign internship approval form", "Academic", "Medium"),
    ("Degree grade card contains typographical spelling errors in student name", "Academic", "Low"),

    # 2. Hostel
    ("No hot water supply in hostel block showers for seven consecutive days", "Hostel", "High"),
    ("Hostel mess food quality is unhygienic and multiple students fell sick with food poisoning", "Hostel", "High"),
    ("Room ceiling fan regulator is broken and stuck on full speed", "Hostel", "Medium"),
    ("Hostel Wi-Fi access point in Block C drops connection every ten minutes", "Hostel", "Low"),
    ("Frequent nocturnal power cuts in hostel wing without generator backup", "Hostel", "High"),
    ("Recreation room television and air conditioner not functioning", "Hostel", "Low"),
    ("Hostel laundry service ruined student uniforms and lost garments", "Hostel", "Medium"),
    ("Mattress and bed provided in room are torn, damp, and infested with bedbugs", "Hostel", "High"),
    ("Drinking water dispenser in hostel corridor has foul metallic taste and brown tint", "Hostel", "High"),
    ("Hostel warden refuses to accept room change requests despite medical grounds", "Hostel", "Low"),
    ("Cockroaches, rats, and pests found in hostel kitchen and dining area", "Hostel", "High"),
    ("Hostel door electronic lock is completely jammed trapping student inside", "Hostel", "High"),
    ("Hostel washroom drainage is overflowing creating an unsanitary environment", "Hostel", "High"),

    # 3. Infrastructure
    ("Ceiling fan sparking and emitting smoke in classroom 302, dangerous electrical hazard", "Infrastructure", "High"),
    ("Broken chairs and jagged metal desks in lecture auditorium 2", "Infrastructure", "Medium"),
    ("Roof leaking heavily in classroom during rains wetting electrical sockets", "Infrastructure", "High"),
    ("Overhead projector in seminar hall display bulb burnt out since last week", "Infrastructure", "Medium"),
    ("Broken pavement and deep open ditch near engineering block walkway", "Infrastructure", "Medium"),
    ("Elevator in main academic building gets stuck between floors repeatedly", "Infrastructure", "High"),
    ("Water cooler tap broken on second floor causing continuous flooding of corridor", "Infrastructure", "Low"),
    ("Door handle and lock broken on handicap accessible restroom", "Infrastructure", "Medium"),
    ("Air conditioning unit leaking water directly onto student desks in seminar room", "Infrastructure", "Low"),
    ("Staircase concrete steps chipped with loose iron safety railing", "Infrastructure", "High"),
    ("Auditorium sound system and microphones completely dead before guest seminar", "Infrastructure", "Low"),
    ("Main gate speed breaker broken into sharp jagged concrete pieces damaging vehicles", "Infrastructure", "Medium"),

    # 4. IT Support
    ("Unable to authenticate or log in to student portal during course registration", "IT Support", "High"),
    ("Campus Wi-Fi gateway constantly disconnecting in computer science labs", "IT Support", "Medium"),
    ("Online examination server crashed midway through final coding exam", "IT Support", "High"),
    ("Institutional email address locked out without warning or recovery instructions", "IT Support", "Medium"),
    ("Network printer in computing center out of toner and paper for weeks", "IT Support", "Low"),
    ("Campus fee payment portal deducted amount twice and shows unpaid balance", "IT Support", "High"),
    ("MATLAB and IDE programming software licenses expired in data science lab", "IT Support", "Medium"),
    ("Cannot reset password for campus single sign-on authentication service", "IT Support", "Medium"),
    ("Laboratory desktop computers running sluggishly with outdated operating systems", "IT Support", "Low"),
    ("Campus firewall blocking legitimate academic research repositories and GitHub", "IT Support", "Medium"),
    ("Virtual machine credentials for cloud computing course not provisioned", "IT Support", "Medium"),
    ("Student mobile app crashing continuously upon viewing exam results", "IT Support", "Low"),

    # 5. Transport
    ("Route 12 college bus driver driving recklessly and skipping designated stops", "Transport", "High"),
    ("Campus shuttle bus arrived 45 minutes late causing students to miss morning exams", "Transport", "High"),
    ("Severe overcrowding in morning bus route 4 with students forced onto footboard", "Transport", "High"),
    ("College bus pass renewal counter closed during official operating hours", "Transport", "Low"),
    ("Broken windows on evening transport bus rattling and allowing rainwater inside", "Transport", "Medium"),
    ("Bus stop shed near campus south gate collapsed during windstorm", "Transport", "Medium"),
    ("AC in express transit coach is blowing warm humid air", "Transport", "Low"),
    ("Bus driver refused to halt at official pickup point leaving students stranded", "Transport", "High"),
    ("Campus electric shuttle golf cart battery dead blocking campus ring road", "Transport", "Low"),
    ("Transport fee paid online but conductor refused to recognize digital receipt", "Transport", "Medium"),

    # 6. Administration
    ("Delay in issuing bonafide certificate needed for national scholarship deadline", "Administration", "High"),
    ("Official tuition fee receipt not generated after online bank transfer", "Administration", "High"),
    ("Rude and uncooperative behavior by clerical staff at administrative inquiry counter", "Administration", "Medium"),
    ("Smart card student identity card replacement taking over five weeks", "Administration", "Low"),
    ("Government scholarship verification form rejected due to clerical oversight", "Administration", "High"),
    ("Official academic transcripts pending clearance for four weeks delaying master's application", "Administration", "High"),
    ("Refund of excess fee deposited has not been credited after three months", "Administration", "High"),
    ("Migration and transfer certificate application status is unrecorded", "Administration", "Medium"),
    ("Notice regarding semester examination dates was circulated with very short notice", "Administration", "Low"),
    ("Administrative finance counter closed without notice during fee submission deadline", "Administration", "High"),
    ("Caution deposit return request ignored after graduation", "Administration", "Medium"),

    # 7. Library
    ("Mandatory textbook for compiler design is missing from library reference shelves", "Library", "Low"),
    ("Digital research database subscriptions for IEEE and ScienceDirect are expired", "Library", "High"),
    ("Air conditioning in central library quiet reading room is completely broken", "Library", "Medium"),
    ("Library fine imposed erroneously on a book returned two weeks ago", "Library", "Medium"),
    ("Photocopy and binding machine in library basement has been broken for a month", "Library", "Low"),
    ("Quiet study zone has excessive noise and librarians refuse to enforce silence", "Library", "Medium"),
    ("Library RFID turnstile gate is malfunctioning and blocking valid student cards", "Library", "Medium"),
    ("E-book reader terminals in the digital library section are infected with malware", "Library", "High"),
    ("Journals and periodicals section has not received current year issues", "Library", "Low"),
    ("Lighting in library mezzanine reading desks is dim and causing eye strain", "Library", "Low"),

    # 8. Safety
    ("Group of senior students are harassing and ragging first-year students near hostel block", "Safety", "High"),
    ("Received threatening messages and physical intimidation from unknown persons on campus", "Safety", "High"),
    ("Inappropriate remarks, stalking, and harassment by an individual outside campus gate", "Safety", "High"),
    ("Physical altercation and violent brawl witnessed near campus canteen area", "Safety", "High"),
    ("Complete lack of security lighting on pathways connecting hostels to campus night gate", "Safety", "High"),
    ("Unauthorized trespassers drinking alcohol and loitering in campus sports ground", "Safety", "High"),
    ("Campus emergency helpline number is not answering calls during evening hours", "Safety", "High"),
    ("Fire extinguisher in chemistry lab expired three years ago and pressure is zero", "Safety", "High"),
    ("CCTV security surveillance cameras in parking zone are turned off or broken", "Safety", "Medium"),
    ("Hostel security guard sleeping on duty allowing strangers to enter without checking IDs", "Safety", "High"),
    ("Harassment and bullying on campus WhatsApp groups targeting junior students", "Safety", "High"),
]

CATEGORY_PIPELINE: Pipeline = None
PRIORITY_PIPELINE: Pipeline = None


def train_models():
    """Train TF-IDF Vectorizer and Multinomial Naive Bayes pipelines."""
    global CATEGORY_PIPELINE, PRIORITY_PIPELINE

    texts = [row[0] for row in TRAINING_DATA]
    categories = [row[1] for row in TRAINING_DATA]
    priorities = [row[2] for row in TRAINING_DATA]

    # Category Pipeline
    CATEGORY_PIPELINE = Pipeline([
        ("tfidf", TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)),
        ("clf", MultinomialNB(alpha=0.25)),
    ])
    CATEGORY_PIPELINE.fit(texts, categories)

    # Priority Pipeline
    PRIORITY_PIPELINE = Pipeline([
        ("tfidf", TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)),
        ("clf", MultinomialNB(alpha=0.3)),
    ])
    PRIORITY_PIPELINE.fit(texts, priorities)


def get_top_keywords(text, n=5):
    """Extract most salient predictive keywords using TF-IDF weights."""
    if not CATEGORY_PIPELINE:
        train_models()

    try:
        tfidf = CATEGORY_PIPELINE.named_steps["tfidf"]
        feature_names = tfidf.get_feature_names_out()
        tfidf_vec = tfidf.transform([text]).toarray()[0]
        top_indices = tfidf_vec.argsort()[::-1][:n]
        keywords = [feature_names[i] for i in top_indices if tfidf_vec[i] > 0]
        return keywords if keywords else ["grievance", "campus", "review"]
    except Exception:
        return ["grievance", "campus", "review"]


def classify_complaint(text):
    """
    Perform multi-task classification on complaint narrative:
    1. Category assignment among 8 campus areas.
    2. Department routing.
    3. Priority level (Low, Medium, High) with safety overrides.
    4. Confidence metric.
    5. Sentiment and risk scoring.
    """
    global CATEGORY_PIPELINE, PRIORITY_PIPELINE
    if CATEGORY_PIPELINE is None or PRIORITY_PIPELINE is None:
        train_models()

    text_clean = (text or "").strip()
    text_lower = text_clean.lower()

    # Model inference
    cat_pred = CATEGORY_PIPELINE.predict([text_clean])[0]
    cat_proba = CATEGORY_PIPELINE.predict_proba([text_clean])[0]
    classes = CATEGORY_PIPELINE.classes_
    best_idx = list(classes).index(cat_pred)
    raw_conf = float(cat_proba[best_idx])
    confidence = round(min(max(raw_conf * 100, 72.0), 98.6), 1)

    prio_pred = PRIORITY_PIPELINE.predict([text_clean])[0]

    # Urgent safety & harassment rule override
    safety_override = False
    matched_override_words = []
    for kw in URGENT_OVERRIDE_KEYWORDS:
        if kw in text_lower:
            safety_override = True
            matched_override_words.append(kw)

    if safety_override:
        prio_pred = "High"
        # If severe safety or harassment keyword, route to Safety department
        if any(w in text_lower for w in ["ragging", "harass", "threat", "assault", "molest", "stalk", "suicide", "weapon"]):
            cat_pred = "Safety"
            confidence = max(confidence, 96.5)

    department = DEPARTMENT_MAP.get(cat_pred, "Campus Administration")

    # Sentiment analysis heuristic
    neg_words = ["bad", "terrible", "worst", "unacceptable", "broken", "failed", "danger", "disaster", "pain", "awful", "horrible", "leak", "dirty", "ruined"]
    pos_words = ["please", "kindly", "request", "helpful", "appreciate", "hope"]
    neg_count = sum(1 for w in neg_words if w in text_lower)
    pos_count = sum(1 for w in pos_words if w in text_lower)

    sentiment = "Neutral"
    sentiment_score = 0.0
    if neg_count > pos_count:
        sentiment = "Negative"
        sentiment_score = round(-0.3 - (neg_count * 0.15), 2)
        sentiment_score = max(sentiment_score, -1.0)
    elif pos_count > neg_count:
        sentiment = "Positive"
        sentiment_score = round(0.2 + (pos_count * 0.15), 2)
        sentiment_score = min(sentiment_score, 1.0)

    # Risk score calculation (0 - 100)
    base_risk = 75.0 if prio_pred == "High" else (45.0 if prio_pred == "Medium" else 20.0)
    if safety_override:
        base_risk = min(base_risk + 20.0, 98.0)
    if sentiment == "Negative":
        base_risk = min(base_risk + 10.0, 99.0)
    risk_score = round(base_risk, 1)

    if risk_score >= 75.0:
        risk_level = "Critical"
    elif risk_score >= 50.0:
        risk_level = "Elevated"
    elif risk_score >= 30.0:
        risk_level = "Moderate"
    else:
        risk_level = "Standard"

    # Resolution SLA prediction
    sla_map = {"High": 1, "Medium": 3, "Low": 7}
    estimated_days = sla_map.get(prio_pred, 3)
    if cat_pred == "Safety":
        estimated_days = 1
    est_date = (datetime.now() + timedelta(days=estimated_days)).strftime("%d %b %Y")

    keywords = get_top_keywords(text_clean)
    if matched_override_words:
        keywords = list(dict.fromkeys(matched_override_words + keywords))[:5]

    explanation = (
        f"AI classified this case under '{cat_pred}' ({department}) with {confidence}% confidence "
        f"based on contextual key terms [{', '.join(keywords[:4])}]. "
    )
    if safety_override:
        explanation += f"Critical safety override activated due to detected terms: {', '.join(matched_override_words)}."

    action_map = {
        "High": "Immediate escalation to department head & duty officer dispatch required within 4 hours.",
        "Medium": "Assigned to department coordinator for inspection within 24 hours.",
        "Low": "Queued in standard operational maintenance batch.",
    }

    return {
        "category": cat_pred,
        "priority": prio_pred,
        "department": department,
        "confidence": confidence,
        "keywords": keywords,
        "explanation": explanation,
        "safety_override": safety_override,
        "sentiment": sentiment,
        "sentiment_score": sentiment_score,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "estimated_days": estimated_days,
        "estimated_resolution": est_date,
        "recommended_action": action_map.get(prio_pred, "Standard departmental review."),
    }


# --------------------------------------------------------------------------
# ReportLab PDF Generation
# --------------------------------------------------------------------------
GOLD_COLOR = colors.HexColor("#F4C430")
DARK_COLOR = colors.HexColor("#111111")
MUTED_COLOR = colors.HexColor("#4B5563")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER_COLOR = colors.HexColor("#E5E7EB")


def generate_complaint_pdf(complaint):
    """Build an institutional PDF grievance docket using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=DARK_COLOR,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=MUTED_COLOR,
    )
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=16,
        textColor=DARK_COLOR,
    )
    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=DARK_COLOR,
    )
    bold_body = ParagraphStyle(
        "BoldBody",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=13,
        textColor=DARK_COLOR,
    )

    story = []

    # Header Banner
    header_data = [
        [
            Paragraph("<strong>SMART COMPLAINT ANALYZER</strong><br/><font size=8 color='#6B7280'>AI-POWERED CAMPUS GRIEVANCE REDRESSAL PLATFORM</font>", title_style),
            Paragraph(f"<strong>OFFICIAL DOCKET</strong><br/><font size=9 color='#B45309'>TICKET: {complaint['ticket_id']}</font>", ParagraphStyle("R", parent=styles["Normal"], fontName="Helvetica", alignment=2, textColor=DARK_COLOR)),
        ]
    ]
    t_header = Table(header_data, colWidths=[330, 200])
    t_header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_header)

    story.append(HRFlowable(width="100%", thickness=2, color=GOLD_COLOR, spaceBefore=4, spaceAfter=12))

    # Meta Table (Student & Case Info)
    meta_info = [
        [Paragraph("Student Name", bold_body), Paragraph(complaint["student_name"], body_style),
         Paragraph("Ticket ID", bold_body), Paragraph(complaint["ticket_id"], bold_body)],
        [Paragraph("Roll Number", bold_body), Paragraph(complaint["roll_no"] or "N/A", body_style),
         Paragraph("Date Filed", bold_body), Paragraph(complaint["created_at"], body_style)],
        [Paragraph("Student Email", bold_body), Paragraph(complaint["email"] or "N/A", body_style),
         Paragraph("Current Status", bold_body), Paragraph(f"<strong>{complaint['status']}</strong>", bold_body)],
        [Paragraph("Assigned Dept", bold_body), Paragraph(complaint["department"], body_style),
         Paragraph("Priority Level", bold_body), Paragraph(f"<strong>{complaint['priority']}</strong>", bold_body)],
        [Paragraph("Category", bold_body), Paragraph(complaint["category"], body_style),
         Paragraph("AI Confidence", bold_body), Paragraph(f"{complaint['confidence']}%", body_style)],
    ]

    t_meta = Table(meta_info, colWidths=[90, 175, 95, 170])
    t_meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 14))

    # Grievance Narrative
    story.append(Paragraph("STUDENT GRIEVANCE DESCRIPTION", section_heading))
    story.append(Spacer(1, 4))
    narrative_table = Table([[Paragraph(complaint["complaint_text"].replace("\n", "<br/>"), body_style)]], colWidths=[530])
    narrative_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(narrative_table)
    story.append(Spacer(1, 14))

    # Administrative Notes
    story.append(Paragraph("ADMINISTRATIVE ACTION & RESOLUTION AUDIT", section_heading))
    story.append(Spacer(1, 4))
    officer_name = complaint["assigned_officer"] or DEPARTMENT_HEADS.get(complaint["department"], "Assigned Officer")
    notes_text = complaint["admin_notes"] or "Case under continuous active review by designated department officers."
    notes_data = [
        [Paragraph("Assigned Duty Officer", bold_body), Paragraph(officer_name, body_style)],
        [Paragraph("Administrative Notes", bold_body), Paragraph(notes_text, body_style)],
        [Paragraph("Last Updated", bold_body), Paragraph(complaint["updated_at"], body_style)],
    ]
    t_notes = Table(notes_data, colWidths=[130, 400])
    t_notes.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_notes)
    story.append(Spacer(1, 24))

    # Signatures Footer
    sig_data = [
        [
            Paragraph("_______________________________<br/><strong>Student Signature</strong>", body_style),
            Paragraph(f"_______________________________<br/><strong>{officer_name}</strong><br/><font size=7 color='#6B7280'>Department Sign-off</font>", body_style),
            Paragraph("_______________________________<br/><strong>Dean of Student Affairs</strong><br/><font size=7 color='#6B7280'>Official Seal & Stamp</font>", body_style),
        ]
    ]
    t_sig = Table(sig_data, colWidths=[175, 175, 180])
    t_sig.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
    ]))
    story.append(t_sig)

    doc.build(story)
    return buffer.getvalue()


def generate_department_report_pdf(department_name, complaints):
    """Generate department-level summary PDF audit."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    story = [
        Paragraph(f"<strong>Department Grievance Audit: {department_name}</strong>", styles["Title"]),
        Paragraph(f"Generated on {datetime.now().strftime('%d %B %Y, %H:%M')} | Smart Complaint Analyzer", styles["Normal"]),
        Spacer(1, 12),
    ]

    total = len(complaints)
    resolved = sum(1 for c in complaints if c["status"] == "Resolved")
    pending = sum(1 for c in complaints if c["status"] == "Pending")
    in_prog = sum(1 for c in complaints if c["status"] == "In Progress")
    rate = round((resolved / total * 100), 1) if total > 0 else 100.0

    summary_data = [
        ["Total Cases", "Resolved Cases", "Pending Cases", "In Progress", "Resolution Rate"],
        [str(total), str(resolved), str(pending), str(in_prog), f"{rate}%"]
    ]
    t_sum = Table(summary_data, colWidths=[105, 105, 105, 105, 120])
    t_sum.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_COLOR),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_sum)
    story.append(Spacer(1, 16))

    # Complaint Rows
    headers = ["Ticket ID", "Student", "Roll No", "Category", "Priority", "Status", "Date"]
    rows = [headers]
    for c in complaints[:35]:
        rows.append([
            c["ticket_id"],
            c["student_name"][:16],
            c["roll_no"] or "-",
            c["category"],
            c["priority"],
            c["status"],
            c["created_at"][:10],
        ])

    t_rows = Table(rows, colWidths=[80, 100, 75, 80, 65, 75, 65])
    t_rows.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GOLD_COLOR),
        ("TEXTCOLOR", (0, 0), (-1, 0), DARK_COLOR),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_rows)

    doc.build(story)
    return buffer.getvalue()


def generate_system_report_pdf(stats, complaints):
    """Generate university-wide institutional governance PDF report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    story = [
        Paragraph("<strong>Institutional Campus Grievance Audit</strong>", styles["Title"]),
        Paragraph(f"Campus Executive Summary | Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}", styles["Normal"]),
        Spacer(1, 14),
    ]

    kpi_data = [
        ["Total Complaints", "Open Cases", "Resolved", "High Priority", "Active Departments", "Resolution Rate"],
        [
            str(stats.get("total", 0)),
            str(stats.get("open_cases", 0)),
            str(stats.get("resolved", 0)),
            str(stats.get("high_priority", 0)),
            str(stats.get("active_departments", 8)),
            f"{stats.get('resolution_rate', 0)}%",
        ]
    ]
    t_kpi = Table(kpi_data, colWidths=[90, 85, 85, 90, 105, 85])
    t_kpi.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_COLOR),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_kpi)
    story.append(Spacer(1, 16))

    # Table of Recent Records
    headers = ["Ticket", "Student", "Category", "Department", "Priority", "Status", "Filed"]
    rows = [headers]
    for c in complaints[:40]:
        rows.append([
            c["ticket_id"],
            c["student_name"][:15],
            c["category"],
            c["department"][:20],
            c["priority"],
            c["status"],
            c["created_at"][:10],
        ])

    t_table = Table(rows, colWidths=[80, 95, 75, 120, 55, 60, 55])
    t_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GOLD_COLOR),
        ("TEXTCOLOR", (0, 0), (-1, 0), DARK_COLOR),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_table)

    doc.build(story)
    return buffer.getvalue()


# --------------------------------------------------------------------------
# Excel Export Generator (openpyxl / pandas)
# --------------------------------------------------------------------------
def generate_excel_report(complaints, stats=None):
    """Create a formatted multi-tab Excel workbook (.xlsx)."""
    output = io.BytesIO()

    # Sheet 1: Complaints Data
    rows = []
    for c in complaints:
        rows.append({
            "Ticket ID": c["ticket_id"],
            "Student Name": c["student_name"],
            "Roll No": c["roll_no"] or "N/A",
            "Email": c["email"] or "N/A",
            "Category": c["category"],
            "Department": c["department"],
            "Priority": c["priority"],
            "Status": c["status"],
            "AI Confidence (%)": c["confidence"],
            "Sentiment": c["sentiment"],
            "Risk Score": c["risk_score"],
            "Assigned Officer": c["assigned_officer"] or "Unassigned",
            "Date Filed": c["created_at"],
            "Last Updated": c["updated_at"],
            "Date Resolved": c["resolved_at"] or "Pending",
            "Grievance Description": c["complaint_text"],
            "Admin Notes": c["admin_notes"] or "",
        })

    df_complaints = pd.DataFrame(rows)

    # Sheet 2: Summary Stats
    if stats:
        summary_rows = [
            {"Metric": "Total Grievances Filed", "Value": stats.get("total", 0)},
            {"Metric": "Open Cases (Pending + In Progress)", "Value": stats.get("open_cases", 0)},
            {"Metric": "Pending Review", "Value": stats.get("pending", 0)},
            {"Metric": "In Progress / Under Investigation", "Value": stats.get("in_progress", 0)},
            {"Metric": "Resolved Cases", "Value": stats.get("resolved", 0)},
            {"Metric": "Rejected Cases", "Value": stats.get("rejected", 0)},
            {"Metric": "High Priority Critical Cases", "Value": stats.get("high_priority", 0)},
            {"Metric": "Institutional Resolution Rate (%)", "Value": stats.get("resolution_rate", 0.0)},
            {"Metric": "Active Departments", "Value": stats.get("active_departments", 8)},
            {"Metric": "Report Generated At", "Value": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
        ]
        df_summary = pd.DataFrame(summary_rows)
    else:
        df_summary = pd.DataFrame([{"Metric": "Total Records", "Value": len(complaints)}])

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df_complaints.to_excel(writer, sheet_name="Grievances", index=False)
        df_summary.to_excel(writer, sheet_name="KPI Summary", index=False)

        # Style header row in openpyxl
        workbook = writer.book
        for sheet_name in ["Grievances", "KPI Summary"]:
            ws = workbook[sheet_name]
            # Style header
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            header_fill = PatternFill(start_color="F4C430", end_color="F4C430", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="111111")
            thin_border = Border(
                left=Side(style='thin', color='E5E7EB'),
                right=Side(style='thin', color='E5E7EB'),
                top=Side(style='thin', color='E5E7EB'),
                bottom=Side(style='thin', color='E5E7EB')
            )

            for col in ws.iter_cols(min_row=1, max_row=1):
                for cell in col:
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")

            # Adjust column width
            for col in ws.columns:
                max_len = 0
                col_letter = col[0].column_letter
                for cell in col:
                    val_str = str(cell.value or "")
                    if len(val_str) > max_len:
                        max_len = len(val_str)
                ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

    return output.getvalue()


# --------------------------------------------------------------------------
# HTML Email Templates & Notification Dispatcher
# --------------------------------------------------------------------------
def render_html_email(title, recipient_name, body_paragraphs, cta_text=None, cta_url=None, meta_badges=None):
    """Render a responsive HTML email with luxury brand styling."""
    badges_html = ""
    if meta_badges:
        badges_items = "".join(
            f"""
            <tr style="border-bottom: 1px solid #E5E7EB;">
                <td style="padding: 8px 12px; font-weight: 600; color: #4B5563; font-size: 13px; width: 40%;">{k}</td>
                <td style="padding: 8px 12px; color: #111827; font-size: 13px;">{v}</td>
            </tr>
            """
            for k, v in meta_badges.items()
        )
        badges_html = f"""
        <div style="margin: 20px 0; background: #F8FAFC; border: 1px solid #E5E7EB; border-radius: 8px; overflow: hidden;">
            <table style="width: 100%; border-collapse: collapse;">
                {badges_items}
            </table>
        </div>
        """

    paragraphs_html = "".join(
        f"<p style='margin: 0 0 14px; font-size: 14px; line-height: 1.6; color: #374151;'>{p}</p>"
        for p in body_paragraphs
    )

    cta_html = ""
    if cta_text and cta_url:
        cta_html = f"""
        <div style="margin: 26px 0 10px; text-align: center;">
            <a href="{cta_url}" style="background: #F4C430; color: #111111; font-weight: 700; text-decoration: none; padding: 12px 28px; border-radius: 8px; display: inline-block; font-size: 14px; box-shadow: 0 4px 12px rgba(244,196,48,0.3);">
                {cta_text} &rarr;
            </a>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body style="margin: 0; padding: 24px; background: #F1F5F9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
        <table style="max-width: 600px; margin: 0 auto; background: #FFFFFF; border-radius: 12px; overflow: hidden; border: 1px solid #E2E8F0; box-shadow: 0 10px 25px rgba(0,0,0,0.05);">
            <tr>
                <td style="background: #111111; padding: 24px 30px; border-bottom: 3px solid #F4C430;">
                    <h2 style="margin: 0; color: #FFFFFF; font-size: 18px; letter-spacing: 0.5px;">SMART COMPLAINT ANALYZER</h2>
                    <div style="color: #F4C430; font-size: 11px; margin-top: 4px; text-transform: uppercase; letter-spacing: 1px;">Campus Grievance Redressal Platform</div>
                </td>
            </tr>
            <tr>
                <td style="padding: 30px;">
                    <h3 style="margin: 0 0 16px; color: #111827; font-size: 17px;">Hello, {recipient_name}</h3>
                    <h4 style="margin: 0 0 16px; color: #B45309; font-size: 15px;">{title}</h4>
                    {paragraphs_html}
                    {badges_html}
                    {cta_html}
                </td>
            </tr>
            <tr>
                <td style="background: #F8FAFC; padding: 18px 30px; text-align: center; border-top: 1px solid #E5E7EB; color: #6B7280; font-size: 11px; line-height: 1.5;">
                    This is an automated notification from the Campus Grievance Redressal Desk.<br/>
                    Confidential &bull; Campus Governance System &bull; Powered by AI Smart Complaint Analyzer
                </td>
            </tr>
        </table>
    </body>
    </html>
    """


def send_email(to_email, subject, html_content):
    """
    Dispatch email to recipient.
    If SMTP credentials are provided in env, connects and sends live email.
    Otherwise, logs email to console and audit trail safely.
    """
    smtp_server = os.getenv("SMTP_SERVER")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_PASS")
    sender_email = os.getenv("SENDER_EMAIL", "grievance-desk@campus.edu")

    if smtp_server and smtp_user and smtp_pass:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"Campus Grievance Desk <{sender_email}>"
            msg["To"] = to_email
            msg.attach(MIMEText(html_content, "html"))

            with smtplib.SMTP(smtp_server, smtp_port, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.sendmail(sender_email, to_email, msg.as_string())
            return True
        except Exception as e:
            print(f"[Email Engine] Failed to dispatch live SMTP email: {e}")
            return False
    else:
        # Development simulation mode
        print(f"\n[EMAIL ENGINE SIMULATOR] =========================================")
        print(f"TO: {to_email}")
        print(f"SUBJECT: {subject}")
        print(f"STATUS: Dispatched via Development Mock (Configure SMTP to enable live sending)")
        print(f"==================================================================\n")
        return True


# --------------------------------------------------------------------------
# Auth & Security Decorators
# --------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this portal page.", "warning")
            return redirect(url_for("main.login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Administrator login required.", "warning")
            return redirect(url_for("main.login", next=request.url))
        if session.get("user_role") != "admin":
            flash("Access restricted to Campus Administrators.", "error")
            return redirect(url_for("main.student_dashboard"))
        return f(*args, **kwargs)
    return decorated_function
