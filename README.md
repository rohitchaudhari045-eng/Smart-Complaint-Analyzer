# AI-Based Smart Complaint Analyzer

Flask + SQLite + Scikit-Learn (Multinomial Naive Bayes) complaint intake, classification, and admin tracking system.

---

## Folder Structure

```text
Smart-Complaint-Analyzer/
├── app.py                # [ASK: exact role of app.py]
├── models.py             # [ASK: exact role of models.py]
├── routes.py             # [ASK: exact role of routes.py]
├── database.py           # [ASK: exact role of database.py]
├── utils.py              # [ASK: exact role of utils.py]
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

## Setup

```bash
git clone [https://github.com/rohitchaudhari045-eng/Smart-Complaint-Analyzer.git](https://github.com/rohitchaudhari045-eng/Smart-Complaint-Analyzer.git)
cd Smart-Complaint-Analyzer
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open:
- **Student portal:** `http://127.0.0.1:5000/`
- **Admin dashboard:** `http://127.0.0.1:5000/admin`

The SQLite database (`complaints.db`) and its table are created automatically the first time `app.py` runs. The two Naive Bayes models (category and priority) are trained in memory at startup from the seed dataset — no separate training step or model file is required.

---

## Workflow (Text)

```text
Student Portal -> TF-IDF + Multinomial Naive Bayes -> Department & Priority Check -> SQLite (complaints.db) -> Admin Dashboard
```

---

## How the AI Classification Works

1. **TF-IDF + Multinomial Naive Bayes** — Two independent pipelines (`TfidfVectorizer → MultinomialNB`) are trained on a seed corpus of ~60 labeled example complaints covering six categories: *Academic, Hostel, Infrastructure, IT/Technical, Administration,* and *Ragging/Harassment*.
2. **Category → Department Mapping** — Each predicted category is routed to a fixed department (see `DEPARTMENT_MAP`).
3. **Priority Detection** — The priority model predicts High/Medium/Low from wording, then a keyword safety-net (`URGENT_OVERRIDE_KEYWORDS`) force-escalates anything mentioning harassment, safety hazards, threats, etc. to High, regardless of the model's own prediction.
4. **Confidence Score** — The category model's class probability is shown to the student on their ticket for transparency.

---

## Extending It

- **Improve accuracy:** Replace/expand `TRAINING_DATA` with real historical complaints — the more labeled examples per category, the better the classifier generalizes. Retraining happens automatically on restart.
- **Add authentication:** The admin dashboard has no login gate in this build. Wrap `/admin*` routes with `flask-login` or a simple session check before deploying publicly.
- **Persist trained models:** For larger datasets, train once and pickle the pipelines instead of retraining on every app start.
- **Notifications:** Hook an email/SMS send into `submit_complaint()` and `update_status()` to notify students automatically.

---

## Production Notes

- Set a real, secret `app.secret_key` via an environment variable.
- Run behind a WSGI server (`gunicorn`/`uwsgi`) instead of `app.run(debug=True)`.
- Consider migrating from SQLite to PostgreSQL/MySQL for concurrent write loads at scale.
