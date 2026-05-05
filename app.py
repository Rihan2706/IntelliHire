from flask import Flask, render_template, request, redirect, session
import sqlite3
import os
import time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from werkzeug.utils import secure_filename

from resume_matcher import extract_text, match_resume
from utils.otp import generate_otp
from utils.email import send_email

app = Flask(__name__)
app.secret_key = "secret123"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

def get_db():
    return sqlite3.connect(DB_PATH)

def add_column_if_missing(conn, table, column, definition):
    existing = [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

def init_database():
    conn = get_db()

    conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        email TEXT,
        password TEXT,
        role TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY,
        title TEXT,
        description TEXT,
        experience_years INTEGER,
        education TEXT,
        job_type TEXT,
        salary TEXT,
        note TEXT,
        employer_id INTEGER
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY,
        job_id INTEGER,
        applicant_email TEXT,
        resume TEXT,
        score REAL,
        status TEXT
    )
    """)

    add_column_if_missing(conn, "jobs", "experience_years", "INTEGER DEFAULT 0")
    add_column_if_missing(conn, "jobs", "education", "TEXT DEFAULT 'graduate'")
    add_column_if_missing(conn, "jobs", "job_type", "TEXT DEFAULT 'full time'")
    add_column_if_missing(conn, "jobs", "salary", "TEXT DEFAULT 'Not specified'")
    add_column_if_missing(conn, "jobs", "note", "TEXT DEFAULT ''")
    add_column_if_missing(conn, "applications", "applicant_email", "TEXT DEFAULT ''")

    conn.commit()
    conn.close()

init_database()

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/signup", methods=["POST"])
def signup():
    email = request.form["email"]
    password = request.form["password"]
    role = request.form["role"]

    conn = get_db()
    existing_user = conn.execute(
        "SELECT * FROM users WHERE email=? AND role=?",
        (email, role)
    ).fetchone()
    conn.close()

    if existing_user:
        return "Account already exists. Please login instead."

    otp = generate_otp()
    session["otp"] = otp
    session["email"] = email
    session["password"] = password
    session["signup_role"] = role

    send_email(email, "Your OTP", f"Your OTP is {otp}")
    return render_template("verify.html")

@app.route("/verify", methods=["POST"])
def verify():
    if request.form["otp"] == session.get("otp"):
        conn = get_db()
        conn.execute(
            "INSERT INTO users (email, password, role) VALUES (?, ?, ?)",
            (session["email"], session["password"], session["signup_role"])
        )
        conn.commit()
        conn.close()

        send_email(
            session["email"],
            "IntelliHire Signup Successful",
            f"""You have signed up successfully.

Email: {session["email"]}
Password: {session["password"]}
Role: {session["signup_role"]}

You can now login using this email, password, and role."""
        )

        session["user"] = session["email"]
        session["role"] = session["signup_role"]
        return redirect("/dashboard")

    return "Invalid OTP"

@app.route("/login", methods=["POST"])
def login():
    email = request.form["email"]
    password = request.form["password"]
    role = request.form["role"]

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE email=? AND password=? AND role=?",
        (email, password, role)
    ).fetchone()
    conn.close()

    if user:
        session["user"] = email
        session["role"] = user[3]
        return redirect("/dashboard")

    return "Invalid Login"

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    conn = get_db()

    if session["role"] == "applicant":
        jobs = conn.execute("SELECT * FROM jobs").fetchall()
        conn.close()
        return render_template("applicant.html", jobs=jobs)

    jobs = conn.execute("SELECT * FROM jobs WHERE employer_id=1").fetchall()
    applications = conn.execute("""
        SELECT applications.id, applications.applicant_email, applications.resume,
               applications.score, applications.status, jobs.title
        FROM applications
        JOIN jobs ON applications.job_id = jobs.id
        WHERE jobs.employer_id=1
        ORDER BY applications.id DESC
    """).fetchall()
    conn.close()

    return render_template("employer.html", jobs=jobs, applications=applications)

@app.route("/post_job", methods=["POST"])
def post_job():
    if session.get("role") != "employer":
        return redirect("/")

    conn = get_db()
    conn.execute("""
        INSERT INTO jobs
        (title, description, experience_years, education, job_type, salary, note, employer_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        request.form["title"],
        request.form["description"],
        request.form["experience_years"],
        request.form["education"],
        request.form["job_type"],
        request.form["salary"],
        request.form.get("note", ""),
        1
    ))
    conn.commit()
    conn.close()

    return redirect("/dashboard")

@app.route("/apply/<int:job_id>", methods=["POST"])
def apply(job_id):
    if session.get("role") != "applicant":
        return redirect("/")

    file = request.files["resume"]
    filename = f"{int(time.time())}_{secure_filename(file.filename)}"

    resumes_dir = os.path.join(app.static_folder, "resumes")
    os.makedirs(resumes_dir, exist_ok=True)

    resume_path = os.path.join(resumes_dir, filename)
    file.save(resume_path)

    with open(resume_path, "rb") as saved_file:
        resume_text = extract_text(saved_file)

    conn = get_db()
    row = conn.execute("""
        SELECT title, description, experience_years, education, job_type, salary, note
        FROM jobs WHERE id=?
    """, (job_id,)).fetchone()
    conn.close()

    if not row:
        return "Job not found"

    job = {
        "title": row[0],
        "description": row[1],
        "experience_years": row[2],
        "education": row[3],
        "job_type": row[4],
        "salary": row[5],
        "note": row[6]
    }

    result = match_resume(resume_text, job)
    score = result["score"]

    charts_dir = os.path.join(app.static_folder, "charts")
    os.makedirs(charts_dir, exist_ok=True)

    chart_filename = f"charts/match_{job_id}_{int(time.time())}.png"
    chart_path = os.path.join(app.static_folder, chart_filename)

    plt.figure(figsize=(5, 5))
    plt.pie(
        [score, max(0, 100 - score)],
        labels=["Matched", "Missing"],
        colors=["#2457d6", "#e6ebf3"],
        startangle=90,
        autopct="%1.1f%%",
        wedgeprops={"width": 0.42, "edgecolor": "white"}
    )
    plt.title("Resume Match Score")
    plt.tight_layout()
    plt.savefig(chart_path, transparent=True)
    plt.close()

    session["pending_application"] = {
        "job_id": job_id,
        "resume": filename,
        "score": score
    }

    return render_template(
        "result.html",
        score=score,
        found=result["found"],
        missing=result["missing"],
        resume_experience=result["resume_experience"],
        required_experience=job["experience_years"],
        experience_passed=result["experience_passed"],
        education_passed=result["education_passed"],
        required_education=job["education"],
        chart_filename=chart_filename,
        can_apply=True
    )

@app.route("/confirm_apply", methods=["POST"])
def confirm_apply():
    if session.get("role") != "applicant":
        return redirect("/")

    pending = session.get("pending_application")
    if not pending:
        return redirect("/dashboard")

    conn = get_db()
    conn.execute("""
        INSERT INTO applications
        (job_id, applicant_email, resume, score, status)
        VALUES (?, ?, ?, ?, ?)
    """, (
        pending["job_id"],
        session["user"],
        pending["resume"],
        pending["score"],
        "pending"
    ))
    conn.commit()
    conn.close()

    session.pop("pending_application", None)
    return render_template("application_submitted.html")

@app.route("/update/<int:app_id>/<status>")
def update(app_id, status):
    if session.get("role") != "employer":
        return redirect("/")

    conn = get_db()
    application = conn.execute(
        "SELECT applicant_email FROM applications WHERE id=?",
        (app_id,)
    ).fetchone()

    conn.execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
    conn.commit()
    conn.close()

    if application:
        send_email(application[0], "Application Update", f"Your application has been {status}.")

    return redirect("/dashboard")

if __name__ == "__main__":
    app.run(debug=True)