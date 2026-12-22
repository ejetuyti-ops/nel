import logging
import os
import re
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

import pyodbc
from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.exceptions import BadRequest
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,40}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
ALLOWED_ASSETS = {"index.html", "styles.css", "auth.css", "script.js"}

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=os.environ.get("NOQTA_SECRET_KEY", ""),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("NOQTA_COOKIE_SECURE", "1") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=16 * 1024,
)
app.logger.setLevel(logging.INFO)


def get_connection():
    connection_string = os.environ.get("NOQTA_SQLSERVER_CONNECTION_STRING", "")
    if not connection_string:
        raise RuntimeError("NOQTA_SQLSERVER_CONNECTION_STRING is not configured")
    return pyodbc.connect(connection_string, timeout=5)


def error_response(message, status):
    return jsonify({"error": message}), status


def require_same_origin():
    origin = request.headers.get("Origin")
    if not origin:
        return False
    expected_origin = os.environ.get("NOQTA_PUBLIC_ORIGIN", "").rstrip("/")
    try:
        parsed_origin = urlsplit(origin)
        parsed_host = urlsplit(expected_origin or request.host_url)
    except ValueError:
        return False
    return (
        parsed_origin.scheme in {"http", "https"}
        and parsed_origin.scheme == parsed_host.scheme
        and parsed_origin.netloc.lower() == parsed_host.netloc.lower()
    )


def read_json():
    if not request.is_json:
        return None
    payload = request.get_json(silent=False)
    return payload if isinstance(payload, dict) else None


def database_unavailable(error):
    app.logger.error("SQL Server request failed (%s)", type(error).__name__)
    return error_response("خدمة الحسابات غير متاحة حاليًا.", 503)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    )
    return response


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<path:asset>")
def frontend_asset(asset):
    if asset not in ALLOWED_ASSETS:
        return error_response("الملف غير موجود.", 404)
    return send_from_directory(BASE_DIR, asset)


@app.post("/api/register")
def register():
    if not require_same_origin():
        return error_response("مصدر الطلب غير مسموح.", 403)
    try:
        data = read_json()
    except (BadRequest, TypeError, ValueError):
        return error_response("بيانات الطلب غير صالحة.", 400)
    if data is None:
        return error_response("أرسل البيانات بصيغة JSON.", 400)

    display_name = data.get("displayName")
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    if not all(isinstance(value, str) for value in (display_name, username, email, password)):
        return error_response("تحقق من الحقول المطلوبة.", 400)

    display_name = display_name.strip()
    username = username.strip()
    email = email.strip().lower()
    if not 1 <= len(display_name) <= 80:
        return error_response("الاسم الظاهر يجب أن يكون بين حرف و80 حرفًا.", 400)
    if not USERNAME_RE.fullmatch(username):
        return error_response("اسم المستخدم: 3 إلى 40 من الأحرف اللاتينية أو الأرقام أو الشرطة السفلية.", 400)
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        return error_response("أدخل بريدًا إلكترونيًا صالحًا.", 400)
    if not 8 <= len(password) <= 128 or len(password.encode("utf-8")) > 512:
        return error_response("كلمة المرور يجب أن تكون بين 8 و128 حرفًا.", 400)

    password_hash = generate_password_hash(password, method="scrypt:32768:8:1")
    try:
        with closing(get_connection()) as connection:
            row = connection.cursor().execute(
                """
                INSERT INTO dbo.Users (Username, Email, PasswordHash, DisplayName)
                OUTPUT INSERTED.UserId, INSERTED.Username, INSERTED.DisplayName
                VALUES (?, ?, ?, ?)
                """,
                username, email, password_hash, display_name,
            ).fetchone()
            connection.commit()
    except pyodbc.IntegrityError:
        return error_response("اسم المستخدم أو البريد الإلكتروني مستخدم بالفعل.", 409)
    except (pyodbc.Error, RuntimeError) as error:
        return database_unavailable(error)

    session.clear()
    session.permanent = True
    session["user_id"] = int(row.UserId)
    session["username"] = row.Username
    return jsonify({"user": {"username": row.Username, "displayName": row.DisplayName}}), 201


@app.post("/api/login")
def login():
    if not require_same_origin():
        return error_response("مصدر الطلب غير مسموح.", 403)
    try:
        data = read_json()
    except (BadRequest, TypeError, ValueError):
        return error_response("بيانات الطلب غير صالحة.", 400)
    if data is None:
        return error_response("أرسل البيانات بصيغة JSON.", 400)

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return error_response("تحقق من البريد الإلكتروني وكلمة المرور.", 400)
    email = email.strip().lower()
    if len(email) > 254 or len(password) > 128:
        return error_response("البريد الإلكتروني أو كلمة المرور غير صالحة.", 400)

    try:
        with closing(get_connection()) as connection:
            row = connection.cursor().execute(
                """
                SELECT UserId, Username, DisplayName, PasswordHash
                FROM dbo.Users
                WHERE Email = ? AND IsActive = 1
                """,
                email,
            ).fetchone()
    except (pyodbc.Error, RuntimeError) as error:
        return database_unavailable(error)

    if row is None or not check_password_hash(row.PasswordHash, password):
        return error_response("البريد الإلكتروني أو كلمة المرور غير صحيحة.", 401)

    session.clear()
    session.permanent = True
    session["user_id"] = int(row.UserId)
    session["username"] = row.Username
    return jsonify({"user": {"username": row.Username, "displayName": row.DisplayName}})


@app.get("/api/me")
def current_user():
    if "user_id" not in session:
        return error_response("يلزم تسجيل الدخول.", 401)
    return jsonify({"user": {"username": session["username"]}})


@app.post("/api/logout")
def logout():
    if not require_same_origin():
        return error_response("مصدر الطلب غير مسموح.", 403)
    session.clear()
    return jsonify({"ok": True})


@app.errorhandler(413)
def request_too_large(_error):
    return error_response("حجم الطلب أكبر من المسموح.", 413)


if not app.config["SECRET_KEY"] or len(app.config["SECRET_KEY"]) < 32:
    raise RuntimeError("Set NOQTA_SECRET_KEY to a random secret of at least 32 characters")


if __name__ == "__main__":
    app.run(
        host=os.environ.get("NOQTA_HOST", "127.0.0.1"),
        port=int(os.environ.get("NOQTA_PORT", "5000")),
        debug=False,
    )
