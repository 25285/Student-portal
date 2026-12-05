import csv
import os
import re
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, request, send_from_directory, session

from otp_store import AuthStore, valid_email
from otp_mail import send_code

ROOT = Path(__file__).resolve().parent
ASSETS = {"style.css", "dashboard.css", "script.js", "image.png"}
ROLL = re.compile(r"[A-Za-z0-9_-]{1,32}")

app = Flask(__name__, static_folder=None)
secret = os.environ.get("SESSION_SECRET_KEY", "")
if len(secret) < 32:
    raise RuntimeError("Set SESSION_SECRET_KEY to a random value of at least 32 characters")
app.config.update(SECRET_KEY=secret, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "1") != "0",
                  MAX_CONTENT_LENGTH=8192)
auth = AuthStore(os.environ.get("AUTH_DB_PATH", str(ROOT / "portal-auth.sqlite3")), secret)


def student(roll):
    path = Path(os.environ.get("STUDENTS_CSV_PATH", ROOT / "students.csv"))
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            return next((row for row in csv.DictReader(source)
                         if row["roll"].strip().upper() == roll), None)
    except (OSError, KeyError, AttributeError, UnicodeError, csv.Error):
        app.logger.error("Student roster unavailable or invalid")
        return None


def profile(row):
    return {key: row.get(key, "") for key in ("name", "roll", "branch", "year")}


def error(message, status):
    return jsonify(success=False, message=message), status


@app.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
@app.get("/index.html")
def home():
    return send_from_directory(ROOT, "index.html")


@app.get("/<path:asset>")
def asset_file(asset):
    if asset not in ASSETS:
        abort(404)
    return send_from_directory(ROOT, asset)


@app.get("/dashboard.html")
def dashboard():
    roll = auth.identity(session.get("sid"))
    if not roll or not student(roll):
        return redirect("/")
    return send_from_directory(ROOT, "dashboard.html")


@app.get("/api/me")
def me():
    roll = auth.identity(session.get("sid"))
    row = student(roll) if roll else None
    if not row:
        return error("Sign in required.", 401)
    return jsonify(success=True, user=profile(row))


def body_and_roll():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return {}, ""
    value = data.get("rollNumber")
    return data, value.strip().upper() if isinstance(value, str) else ""


@app.post("/send-otp")
def send_otp():
    data, roll = body_and_roll()
    email = data.get("email")
    if not ROLL.fullmatch(roll) or not valid_email(email):
        return error("Enter a valid roll number and email address.", 400)
    if not auth.reserve("send", roll, request.remote_addr or ""):
        return error("Too many requests. Try again later.", 429)
    if session.get("challenge"):
        auth.discard(session.pop("challenge"))
    row = student(roll)
    if row and row["email"].strip().casefold() == email.casefold():
        ident, code = auth.issue(roll, email.casefold())
        try:
            send_code(row["email"].strip(), code, row.get("name", ""))
        except Exception:
            auth.discard(ident)
            app.logger.warning("OTP mail delivery failed")
        else:
            session["challenge"] = ident
    return jsonify(success=True, message="If the details match, a sign-in code will be sent.")


@app.post("/verify-otp")
def verify_otp():
    data, roll = body_and_roll()
    if not ROLL.fullmatch(roll):
        return error("Enter a valid roll number.", 400)
    if not auth.reserve("verify", roll, request.remote_addr or ""):
        return error("Too many attempts. Try again later.", 429)
    email = auth.verify(session.get("challenge"), roll, data.get("otp"))
    row = student(roll) if email else None
    if not row or row["email"].strip().casefold() != email:
        return error("Invalid or expired sign-in code.", 400)
    auth.end_session(session.get("sid"))
    session.clear()
    session["sid"] = auth.start_session(roll)
    return jsonify(success=True, user=profile(row))


@app.post("/logout")
def logout():
    if not request.is_json:
        abort(415)
    auth.end_session(session.get("sid"))
    session.clear()
    return "", 204


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5000")))
