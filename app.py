import os
import json
import csv
import io
import secrets
import sqlite3
from datetime import datetime, timedelta
from collections import Counter

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, g, make_response
)
from werkzeug.security import generate_password_hash, check_password_hash
from textblob import TextBlob

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

@app.after_request
def set_language(response):
    response.headers["Content-Language"] = "en-US"
    return response

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "journal.db")

# ---------------------------------------------------------------- template filters
@app.template_filter("fromjson")
def fromjson_filter(value):
    if not value:
        return []
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return []


# ---------------------------------------------------------------- context processors
@app.context_processor
def inject_globals():
    return dict(
        current_user=get_current_user(),
        csrf_token=session.get("_csrf_token", secrets.token_hex(16)),
        now=datetime.utcnow(),
    )

# ---------------------------------------------------------------- database
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT,
            text TEXT NOT NULL,
            mood TEXT NOT NULL,
            tags TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT,
            is_deleted INTEGER DEFAULT 0,
            deleted_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS prompts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            category TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        );
        """)
        # Seed prompts if empty (English only)
        if db.execute("SELECT COUNT(*) FROM prompts").fetchone()[0] == 0:
            seed_prompts = [
                ("What are three things you're grateful for today?", "gratitude"),
                ("What challenged you today, and what did you learn?", "reflection"),
                ("How did you take care of yourself today?", "self-care"),
                ("What intention do you want to set for tomorrow?", "intention"),
                ("Describe a moment when you felt truly present.", "mindfulness"),
            ]
            db.executemany(
                "INSERT INTO prompts (text, category, is_active) VALUES (?, ?, 1)",
                seed_prompts,
            )
        db.commit()

        # Migration: add title column if missing (for existing databases)
        try:
            db.execute("ALTER TABLE entries ADD COLUMN title TEXT")
        except Exception:
            pass  # Column already exists
        db.commit()

# Initialize database on import (works for direct run and WSGI servers)
init_db()


def get_random_prompt():
    db = get_db()
    row = db.execute(
        "SELECT text FROM prompts WHERE is_active = 1 ORDER BY RANDOM() LIMIT 1"
    ).fetchone()
    return row["text"] if row else "What's on your mind today?"

# ---------------------------------------------------------------- auth helpers
def login_required(view):
    from functools import wraps
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def get_current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

@app.context_processor
def inject_globals():
    return dict(
        current_user=get_current_user(),
        csrf_token=session.get("_csrf_token", secrets.token_hex(16)),
        now=datetime.utcnow(),
    )

@app.before_request
def ensure_csrf():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(16)

# ---------------------------------------------------------------- mood
def get_mood(text):
    polarity = TextBlob(text).sentiment.polarity
    if polarity > 0.1:
        return "Positive"
    elif polarity < -0.1:
        return "Negative"
    return "Neutral"

# ---------------------------------------------------------------- routes: auth
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        token = session.pop("_csrf_token", None)
        if not token or token != request.form.get("csrf_token"):
            flash("Invalid security token.", "error")
            return redirect(url_for("register"))

        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if not username or not password:
            flash("Username and password are required.", "error")
            return redirect(url_for("register"))
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return redirect(url_for("register"))

        db = get_db()
        if db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
            flash("Username already taken.", "error")
            return redirect(url_for("register"))

        db.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), datetime.utcnow().isoformat()),
        )
        db.commit()
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        token = session.pop("_csrf_token", None)
        if not token or token != request.form.get("csrf_token"):
            flash("Invalid security token.", "error")
            return redirect(url_for("login"))

        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["_csrf_token"] = secrets.token_hex(16)
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("index"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You've been logged out.", "info")
    return redirect(url_for("login"))

# ---------------------------------------------------------------- routes: entries
@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    user = get_current_user()
    db = get_db()

    if request.method == "POST":
        token = session.pop("_csrf_token", None)
        if not token or token != request.form.get("csrf_token"):
            flash("Invalid security token.", "error")
            return redirect(url_for("index"))

        title = (request.form.get("title") or "").strip()
        text = (request.form.get("entry") or "").strip()
        mood = (request.form.get("mood") or "").strip()
        tags = [t.strip() for t in (request.form.get("tags") or "").split(",") if t.strip()]
        if not text:
            flash("Entry cannot be empty.", "error")
            return redirect(url_for("index"))
        if not mood:
            mood = get_mood(text)

        now = datetime.utcnow().isoformat()
        db.execute(
            "INSERT INTO entries (user_id, title, text, mood, tags, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], title, text, mood, json.dumps(tags), now),
        )
        db.commit()
        flash("Entry saved.", "success")
        return redirect(url_for("index"))

    # Filters
    q = (request.args.get("q") or "").strip()
    mood_filter = request.args.get("mood") or ""
    tag_filter = request.args.get("tag") or ""
    date_filter = request.args.get("date") or ""
    page = int(request.args.get("page") or 1)
    per_page = 10

    params = [user["id"]]
    where = "user_id = ? AND is_deleted = 0"
    if q:
        where += " AND (text LIKE ? OR title LIKE ?)"
        params.append(f"%{q}%")
        params.append(f"%{q}%")
    if mood_filter:
        where += " AND mood = ?"
        params.append(mood_filter)
    if tag_filter:
        where += " AND tags LIKE ?"
        params.append(f'%"{tag_filter}"%')
    if date_filter:
        where += " AND substr(created_at, 1, 10) = ?"
        params.append(date_filter)

    total = db.execute(f"SELECT COUNT(*) FROM entries WHERE {where}", params).fetchone()[0]
    offset = (page - 1) * per_page
    entries = db.execute(
        f"SELECT * FROM entries WHERE {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, offset],
    ).fetchall()

    # Tags for filter dropdown
    all_tags = []
    for row in db.execute("SELECT tags FROM entries WHERE user_id = ? AND is_deleted = 0", (user["id"],)).fetchall():
        if row["tags"]:
            all_tags.extend(json.loads(row["tags"]))
    tag_counts = Counter(all_tags).most_common(10)

    # Streak calculation
    entry_dates = db.execute(
        "SELECT DISTINCT substr(created_at, 1, 10) as d FROM entries WHERE user_id = ? AND is_deleted = 0 ORDER BY d",
        (user["id"],),
    ).fetchall()
    dates = [datetime.strptime(r["d"], "%Y-%m-%d").date() for r in entry_dates]
    streak = 0
    today = datetime.utcnow().date()
    for i in range(len(dates)):
        check_date = today - timedelta(days=i)
        if check_date in dates:
            streak += 1
        else:
            break

    pages = (total + per_page - 1) // per_page
    return render_template(
        "index.html",
        entries=entries,
        q=q, mood_filter=mood_filter, tag_filter=tag_filter,
        page=page, pages=pages, per_page=per_page, total=total,
        tag_counts=tag_counts, streak=streak,
        prompt=get_random_prompt(),
        moods=[("Positive", "Positive"), ("Neutral", "Neutral"), ("Negative", "Negative")],
    )

@app.route("/entries/<int:entry_id>/edit", methods=["GET", "POST"])
@login_required
def edit_entry(entry_id):
    user = get_current_user()
    db = get_db()
    entry = db.execute(
        "SELECT * FROM entries WHERE id = ? AND user_id = ? AND is_deleted = 0",
        (entry_id, user["id"]),
    ).fetchone()
    if not entry:
        flash("Entry not found.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        token = session.pop("_csrf_token", None)
        if not token or token != request.form.get("csrf_token"):
            flash("Invalid security token.", "error")
            return redirect(url_for("edit_entry", entry_id=entry_id))

        text = (request.form.get("entry") or "").strip()
        tags = [t.strip() for t in (request.form.get("tags") or "").split(",") if t.strip()]
        if not text:
            flash("Entry cannot be empty.", "error")
            return redirect(url_for("edit_entry", entry_id=entry_id))

        mood = get_mood(text)
        db.execute(
            "UPDATE entries SET text = ?, mood = ?, tags = ?, updated_at = ? WHERE id = ?",
            (text, mood, json.dumps(tags), datetime.utcnow().isoformat(), entry_id),
        )
        db.commit()
        flash("Entry updated.", "success")
        return redirect(url_for("index"))

    tags_str = ", ".join(json.loads(entry["tags"])) if entry["tags"] else ""
    return render_template("edit_entry.html", entry=entry, tags_str=tags_str)

@app.route("/entries/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_entry(entry_id):
    token = session.pop("_csrf_token", None)
    if not token or token != request.form.get("csrf_token"):
        flash("Invalid security token.", "error")
        return redirect(url_for("index"))

    user = get_current_user()
    db = get_db()
    entry = db.execute(
        "SELECT id FROM entries WHERE id = ? AND user_id = ? AND is_deleted = 0",
        (entry_id, user["id"]),
    ).fetchone()
    if not entry:
        flash("Entry not found.", "error")
        return redirect(url_for("index"))

    db.execute(
        "UPDATE entries SET is_deleted = 1, deleted_at = ? WHERE id = ?",
        (datetime.utcnow().isoformat(), entry_id),
    )
    db.commit()
    flash("Entry moved to trash.", "success")
    return redirect(url_for("index"))

@app.route("/entries/<int:entry_id>")
@login_required
def view_entry(entry_id):
    user = get_current_user()
    db = get_db()
    entry = db.execute(
        "SELECT * FROM entries WHERE id = ? AND user_id = ? AND is_deleted = 0",
        (entry_id, user["id"]),
    ).fetchone()
    if not entry:
        flash("Entry not found.", "error")
        return redirect(url_for("index"))
    return render_template("view_entry.html", entry=entry)

# ---------------------------------------------------------------- routes: dashboard & analytics
@app.route("/dashboard")
@login_required
def dashboard():
    user = get_current_user()
    db = get_db()

    # Mood counts
    mood_rows = db.execute(
        "SELECT mood, COUNT(*) as c FROM entries WHERE user_id = ? AND is_deleted = 0 GROUP BY mood",
        (user["id"],),
    ).fetchall()
    mood_data = {r["mood"]: r["c"] for r in mood_rows}

    # Mood trend last 30 days (for chart)
    thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).isoformat()
    trend_rows = db.execute(
        "SELECT substr(created_at, 1, 10) as d, mood, COUNT(*) as c "
        "FROM entries WHERE user_id = ? AND is_deleted = 0 AND created_at >= ? "
        "GROUP BY d, mood ORDER BY d",
        (user["id"], thirty_days_ago),
    ).fetchall()
    trend_data = [dict(r) for r in trend_rows]

    # Word count stats
    word_rows = db.execute(
        "SELECT text FROM entries WHERE user_id = ? AND is_deleted = 0",
        (user["id"],),
    ).fetchall()
    total_words = sum(len(r["text"].split()) for r in word_rows)
    total_entries = len(word_rows)
    avg_words = round(total_words / total_entries, 1) if total_entries else 0

    # Best/worst day mood insight
    insight = None
    if trend_rows:
        from collections import defaultdict
        daily_mood = defaultdict(lambda: {"Positive": 0, "Neutral": 0, "Negative": 0})
        for r in trend_rows:
            daily_mood[r["d"]][r["mood"]] += r["c"]
        mood_score = {"Positive": 1, "Neutral": 0, "Negative": -1}
        best_day = max(daily_mood.items(), key=lambda x: sum(mood_score[m]*c for m, c in x[1].items()))
        worst_day = min(daily_mood.items(), key=lambda x: sum(mood_score[m]*c for m, c in x[1].items()))
        insight = {
            "best_day": best_day[0],
            "worst_day": worst_day[0],
        }

    # Recent entries
    recent = db.execute(
        "SELECT * FROM entries WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC LIMIT 5",
        (user["id"],),
    ).fetchall()

    return render_template(
        "dashboard.html",
        mood_data=mood_data,
        trend_data=trend_data,
        total_words=total_words,
        total_entries=total_entries,
        avg_words=avg_words,
        insight=insight,
        recent=recent,
    )

# ---------------------------------------------------------------- routes: export
@app.route("/export")
@login_required
def export():
    user = get_current_user()
    db = get_db()
    fmt = request.args.get("format", "json")

    rows = db.execute(
        "SELECT title, text, mood, tags, created_at FROM entries WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC",
        (user["id"],),
    ).fetchall()

    if fmt == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["title", "text", "mood", "tags", "created_at"])
        for r in rows:
            writer.writerow([r["title"] or "", r["text"], r["mood"], r["tags"] or "", r["created_at"]])
        resp = make_response(output.getvalue())
        resp.headers["Content-Disposition"] = "attachment; filename=journal-export.csv"
        resp.headers["Content-Type"] = "text/csv"
        return resp

    if fmt == "pdf":
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import inch

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=letter,
                                    rightMargin=inch, leftMargin=inch,
                                    topMargin=inch, bottomMargin=inch)
            styles = getSampleStyleSheet()
            story = []
            story.append(Paragraph("My Journal Entries", styles["Title"]))
            story.append(Spacer(1, 12))
            for r in rows:
                if r["title"]:
                    story.append(Paragraph(f"<b>{r['title']}</b>", styles["Heading2"]))
                story.append(Paragraph(r["text"], styles["Normal"]))
                story.append(Paragraph(f"<i>Mood: {r['mood']} | {r['created_at']}</i>", styles["Normal"]))
                story.append(Spacer(1, 12))
            doc.build(story)
            buffer.seek(0)
            resp = make_response(buffer.getvalue())
            resp.headers["Content-Disposition"] = "attachment; filename=journal-export.pdf"
            resp.headers["Content-Type"] = "application/pdf"
            return resp
        except ImportError:
            flash("PDF export not available. Install reportlab.", "error")
            return redirect(url_for("index"))

    # JSON default
    data = [dict(r) for r in rows]
    resp = make_response(json.dumps(data, indent=2))
    resp.headers["Content-Disposition"] = "attachment; filename=journal-export.json"
    resp.headers["Content-Type"] = "application/json"
    return resp

@app.route("/profile", methods=["GET", "POST"])
@login_required
def view_profile():
    user = get_current_user()
    db = get_db()

    if request.method == "POST":
        token = session.pop("_csrf_token", None)
        if not token or token != request.form.get("csrf_token"):
            flash("Invalid security token.", "error")
            return redirect(url_for("view_profile"))

        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not username:
            flash("Username cannot be empty.", "error")
            return redirect(url_for("view_profile"))

        existing = db.execute(
            "SELECT id FROM users WHERE username = ? AND id != ?",
            (username, user["id"]),
        ).fetchone()
        if existing:
            flash("That username is already taken.", "error")
            return redirect(url_for("view_profile"))

        if password or confirm_password:
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "error")
                return redirect(url_for("view_profile"))
            if password != confirm_password:
                flash("Passwords do not match.", "error")
                return redirect(url_for("view_profile"))

        if password:
            db.execute(
                "UPDATE users SET username = ?, password_hash = ? WHERE id = ?",
                (username, generate_password_hash(password), user["id"]),
            )
        else:
            db.execute(
                "UPDATE users SET username = ? WHERE id = ?",
                (username, user["id"]),
            )
        db.commit()
        session["username"] = username
        flash("Profile updated.", "success")
        return redirect(url_for("view_profile"))

    entry_count = db.execute(
        "SELECT COUNT(*) FROM entries WHERE user_id = ? AND is_deleted = 0",
        (user["id"],),
    ).fetchone()[0]
    return render_template("profile.html", user=user, entry_count=entry_count)

@app.route("/settings")
@login_required
def settings():
    return render_template("settings.html")

@app.route("/settings/themes")
@login_required
def theme_settings():
    return render_template("themes.html")

@app.route("/privacy")
@login_required
def privacy():
    return render_template("privacy.html")

# ---------------------------------------------------------------- run
if __name__ == "__main__":
    app.run(
        debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true",
        host="127.0.0.1",
        port=5000,
    )