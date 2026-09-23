<<<<<<< HEAD
# AI-Based Smart Complaint Analyzer

Flask + SQLite + Scikit-Learn (Multinomial Naive Bayes) complaint intake,
classification, and admin tracking system.

## Folder structure

```
complaint_analyzer/
├── app.py                # Flask app, ML training, routes, SQLite access
├── requirements.txt
├── complaints.db          # created automatically on first run
├── templates/
│   ├── index.html          # student submission + tracking page
│   └── admin.html          # admin dashboard
└── static/
    └── style.css
```

## Setup

```bash
cd complaint_analyzer
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open:
- Student portal: http://127.0.0.1:5000/
- Admin dashboard: http://127.0.0.1:5000/admin

The SQLite database (`complaints.db`) and its table are created automatically
the first time `app.py` runs. The two Naive Bayes models (category and
priority) are trained in memory at startup from the seed dataset in `app.py`
— no separate training step or model file is required.

## How the AI classification works

1. **TF-IDF + Multinomial Naive Bayes** — two independent pipelines
   (`TfidfVectorizer` → `MultinomialNB`) are trained on a seed corpus of ~60
   labeled example complaints covering six categories: Academic, Hostel,
   Infrastructure, IT/Technical, Administration, and Ragging/Harassment.
2. **Category → Department mapping** — each predicted category is routed to
   a fixed department (see `DEPARTMENT_MAP` in `app.py`).
3. **Priority detection** — the priority model predicts High/Medium/Low from
   wording, then a keyword safety-net (`URGENT_OVERRIDE_KEYWORDS`) force-
   escalates anything mentioning harassment, safety hazards, threats, etc.
   to High, regardless of the model's own prediction.
4. **Confidence score** — the category model's class probability is shown to
   the student on their ticket for transparency.

## Extending it

- **Improve accuracy**: replace/expand `TRAINING_DATA` in `app.py` with real
  historical complaints — the more labeled examples per category, the better
  the classifier generalizes. Retraining happens automatically on restart.
- **Add authentication**: the admin dashboard has no login gate in this
  build. Wrap `/admin*` routes with `flask-login` or a simple session check
  before deploying publicly.
- **Persist trained models**: for larger datasets, train once and pickle the
  pipelines instead of retraining on every app start.
- **Notifications**: hook an email/SMS send into `submit_complaint()` and
  `update_status()` to notify students automatically.

## Production notes

- Set a real, secret `app.secret_key` via an environment variable.
- Run behind a WSGI server (gunicorn/uwsgi) instead of `app.run(debug=True)`.
- Consider migrating from SQLite to PostgreSQL/MySQL for concurrent write
  loads at scale.
=======
# Smart-Complaint-Analyzer
AI-powered complaint management system using Flask, SQLite, TF-IDF and Multinomial Naive Bayes.
>>>>>>> 289ba363cb84d13e1fb34f4a17442f951a498b76
