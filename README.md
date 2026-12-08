# 🎯 Smart Complaint Analyzer
### AI-Powered Digital Grievance Intake, Classification & Admin Tracking System

**Streamlining Campus & Institutional Complaint Handling with Automated Categorization, Urgency Detection and Transparent Ticket Tracking.**

---

## 📌 About the Project

**Smart Complaint Analyzer** is a web-based grievance management system built with **Flask**, **SQLite**, and **Scikit-Learn** (**Multinomial Naive Bayes**).

Students and users can submit complaints online, receive automatic category and priority predictions along with a confidence score, and track ticket progress while administrators manage and update complaint statuses from a central dashboard.

---

## 🎯 Problem Statement

Manual and unstructured complaint handling often leads to delays and lack of clarity:

- Time-consuming manual sorting and routing of complaints.
- Delayed attention to urgent or sensitive issues.
- Limited visibility for complainants regarding ticket progress.
- Scattered tracking across forms, messages, or paper logs.

---

## 💡 Our Solution

Smart Complaint Analyzer provides a structured workflow from complaint submission to resolution tracking:

- Users submit complaints and track status through the student portal.
- Two independent **TF-IDF + Multinomial Naive Bayes** pipelines classify complaint category and priority automatically.
- Keyword safety rules (`URGENT_OVERRIDE_KEYWORDS`) escalate critical cases to High priority.
- Predicted categories map directly to departments (`DEPARTMENT_MAP`) and persist in SQLite (`complaints.db`).
- Administrators review and update tickets through the admin dashboard.

---

## ✨ Key Features

### 👨‍🎓 1. Student Portal
- Submit new complaints online.
- View automatic category prediction and model confidence score.
- Check assigned priority and department routing.
- Track submitted complaint status.

### 🛡️ 2. Admin Dashboard
- View incoming complaints and assigned categories/priorities.
- Monitor ticket status across the workflow.
- Update complaint resolution progress.

### 🤖 3. Classification & Safety Logic
- **TF-IDF + Multinomial Naive Bayes** pipelines for category and priority prediction.
- Six complaint categories: *Academic, Hostel, Infrastructure, IT/Technical, Administration,* and *Ragging/Harassment*.
- Priority levels (*High, Medium, Low*) paired with `URGENT_OVERRIDE_KEYWORDS` safety escalation.
- Confidence score displayed on student tickets.

---

## 🔄 How It Works

```mermaid
flowchart TD
    A[Student Portal] --> B[Complaint Submitted]
    B --> C[TF-IDF + Multinomial Naive Bayes]
    C --> D[Category & Confidence Score]
    C --> E[Priority Prediction]
    E --> F{URGENT_OVERRIDE_KEYWORDS Match?}
    F -- Yes --> G[Escalate to High Priority]
    F -- No --> H[Keep Predicted Priority]
    D --> I[Department Mapping via DEPARTMENT_MAP]
    G --> J[(SQLite: complaints.db)]
    H --> J
    I --> J
    J --> K[Admin Dashboard Status Tracking & Updates]
```

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    A[Student / Complainants] --> C[Flask Web Application]
    B[Administrator] --> C
    C --> D[Scikit-Learn Pipelines: TfidfVectorizer + MultinomialNB]
    C --> E[DEPARTMENT_MAP & URGENT_OVERRIDE_KEYWORDS]
    C --> F[(SQLite Database: complaints.db)]
```

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Backend & Web Framework | Python, Flask |
| Machine Learning | Scikit-Learn (`TfidfVectorizer`, `MultinomialNB`) |
| Database | SQLite (`complaints.db`) |
| Frontend | HTML templates (`templates/`), CSS (`static/style.css`) |
| Version Control | Git, GitHub |

---

## 📁 Folder Structure

```text
Smart-Complaint-Analyzer/
├── app.py
├── models.py
├── routes.py
├── database.py
├── utils.py
├── requirements.txt
├── complaints.db         # created automatically on first run
├── templates/
│   ├── index.html        # student submission + tracking page
│   └── admin.html        # admin dashboard
├── static/
│   └── style.css
└── docs/                 # documentation, publications & certificates
```

---

## 🚀 Getting Started

### Prerequisites

Make sure the following tools are installed:

- Python 3
- pip
- Git

### 1. Clone the Repository

```bash
git clone [https://github.com/rohitchaudhari045-eng/Smart-Complaint-Analyzer.git](https://github.com/rohitchaudhari045-eng/Smart-Complaint-Analyzer.git)
cd Smart-Complaint-Analyzer
```

### 2. Create & Activate Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

```bash
python app.py
```

Open in your browser:
- **Student Portal:** `http://127.0.0.1:5000/`
- **Admin Dashboard:** `http://127.0.0.1:5000/admin`

The SQLite database (`complaints.db`) and its table are created automatically the first time `app.py` runs. Both Naive Bayes models (category and priority) are trained in memory at startup from the seed dataset (~60 labeled example complaints) with no separate training step or saved model file required.

---

## 🧠 How the AI Classification Works

1. **TF-IDF + Multinomial Naive Bayes** — Two independent pipelines (`TfidfVectorizer → MultinomialNB`) train at startup on a seed corpus of ~60 labeled example complaints across six categories: *Academic, Hostel, Infrastructure, IT/Technical, Administration,* and *Ragging/Harassment*.
2. **Category → Department Mapping** — Each predicted category routes to a department through `DEPARTMENT_MAP`.
3. **Priority Detection & Safety Net** — The priority model predicts High, Medium, or Low priority from complaint text, while `URGENT_OVERRIDE_KEYWORDS` force-escalates mentions of harassment, safety hazards, threats, and similar urgent terms to High priority.
4. **Confidence Score** — The category classifier's probability score is shown on the student's ticket for transparency.

---

## 🚀 Extending It

- **Improve accuracy:** Expand `TRAINING_DATA` with real historical complaints — more labeled samples per category improve generalization, with automatic retraining on restart.
- **Add authentication:** The admin dashboard has no login gate in this build. Protect `/admin*` routes with `flask-login` or session checks before public deployment.
- **Persist trained models:** For larger datasets, train once and serialize pipelines instead of retraining on every startup.
- **Notifications:** Connect email or SMS alerts inside `submit_complaint()` and `update_status()` to notify students automatically.

---

## 🛠️ Production Notes

- Configure a strong, secret `app.secret_key` via an environment variable rather than hardcoding secrets.
- Serve behind a WSGI server (`gunicorn` or `uwsgi`) instead of running `app.run(debug=True)`.
- Migrate from SQLite to PostgreSQL or MySQL if concurrent write traffic scales up.

---

## 📂 Project Repository

GitHub: [Smart Complaint Analyzer Repository](https://github.com/rohitchaudhari045-eng/Smart-Complaint-Analyzer)

---

<p align="center">
  <b>🎯 Built for faster, clearer, and more accountable complaint handling.</b>
  <br>
  <b>Smart Complaint Analyzer</b>
</p>
