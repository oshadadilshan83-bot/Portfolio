"""Portfolio contact form using Gmail SMTP and an App Password."""
import os
import re
import smtplib
import ssl
import sys
import time
from collections import defaultdict, deque
from email.message import EmailMessage
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory, redirect

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env", override=False)
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 32768

GMAIL_HOST = "smtp.gmail.com"
RATE_LOCK = Lock()
ATTEMPTS = defaultdict(deque)
GLOBAL = deque()


def close_smtp(smtp):
    # Gmail may have accepted the message even if QUIT fails.
    try:
        smtp.quit()
    except (OSError, smtplib.SMTPException):
        pass
    finally:
        smtp.close()


def secure_smtp(port, timeout=15):
    """Connect and verify TLS before ever sending credentials."""
    context = ssl.create_default_context()
    smtp = None
    try:
        print(f"Port {port}: connecting to Gmail...", flush=True)
        if port == 465:
            smtp = smtplib.SMTP_SSL(GMAIL_HOST, 465, timeout=timeout, context=context)
            print("SMTP greeting and SSL/TLS OK", flush=True)
        elif port == 587:
            smtp = smtplib.SMTP(GMAIL_HOST, 587, timeout=timeout)
            print("SMTP greeting OK", flush=True)
        else:
            raise ValueError("Only 465 and 587 are supported.")

        code, _ = smtp.ehlo()
        if code != 250:
            raise smtplib.SMTPHeloError(code, b"EHLO rejected")
        print("EHLO OK", flush=True)
        if port == 587:
            print("Starting secure TLS...", flush=True)
            smtp.starttls(context=context)
            code, _ = smtp.ehlo()
            if code != 250:
                raise smtplib.SMTPHeloError(code, b"EHLO after TLS rejected")
        print(f"Port {port}: secure SMTP ready", flush=True)
        return smtp
    except (OSError, smtplib.SMTPException, ValueError):
        if smtp is not None:
            smtp.close()
        raise


def connect_smtp():
    setting = os.getenv("SMTP_PORT", "auto").strip().lower()
    ports = (587, 465) if setting == "auto" else (465,) if setting == "465" else (587,) if setting == "587" else ()
    if not ports:
        raise ValueError("SMTP_PORT must be auto, 465 or 587.")
    for port in ports:
        try:
            return secure_smtp(port)
        except (OSError, smtplib.SMTPException) as error:
            print(f"Port {port} failed before login: {type(error).__name__}", flush=True)
    raise ConnectionError("No secure Gmail SMTP connection.")


def send_gmail(message, sender, password):
    # Fall back between ports only before login/send. Never resend a message
    # automatically after an uncertain delivery attempt.
    smtp = connect_smtp()
    try:
        print("Authenticating with Gmail...", flush=True)
        smtp.login(sender, password)
        print("Sending email...", flush=True)
        smtp.send_message(message)
        print("Gmail accepted the email.", flush=True)
    finally:
        close_smtp(smtp)


def check_smtp():
    """Test both SMTP modes without accessing a password or sending email."""
    ready = []
    for port in (587, 465):
        try:
            smtp = secure_smtp(port)
            close_smtp(smtp)
            ready.append(port)
            print(f"PORT {port}: PASS", flush=True)
        except (OSError, smtplib.SMTPException) as error:
            print(f"PORT {port}: FAIL - {type(error).__name__}", flush=True)
    if not ready:
        print("Neither SMTP connection reached secure TLS. Check whether the VPN/network permits Gmail SMTP.", flush=True)
        return 1
    print("Working secure SMTP port(s):", ", ".join(map(str, ready)), flush=True)
    return 0


def clean_env(name):
    """Read an .env value, ignoring stray whitespace/quotes/non-breaking spaces."""
    return os.getenv(name, "").replace("\u00a0", " ").strip().strip("\"'").strip()


def allowed(ip):
    """Local single-process anti-spam limits: 4 per IP, 30 overall per 10 min."""
    now = time.monotonic()
    with RATE_LOCK:
        for key, queue in list(ATTEMPTS.items()):
            while queue and queue[0] <= now - 600:
                queue.popleft()
            if not queue:
                del ATTEMPTS[key]
        while GLOBAL and GLOBAL[0] <= now - 600:
            GLOBAL.popleft()
        if len(GLOBAL) >= 30 or len(ATTEMPTS.get(ip, ())) >= 4:
            return False
        ATTEMPTS[ip].append(now)
        GLOBAL.append(now)
        return True


@app.route("/")
@app.route("/oshada.html")
def home():
    if os.getenv("VERCEL"):
        return redirect("/oshada.html")
    return send_from_directory(BASE / "public", "oshada.html")


@app.route("/cv.pdf")
def cv():
    return send_from_directory(BASE / "public", "cv.pdf")


@app.post("/api/contact")
def contact():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, message="Invalid request."), 400

    origin = request.headers.get("Origin")
    if origin:
        allowed_origins = {request.host_url.rstrip("/")}
        public = (os.getenv("PUBLIC_ORIGIN") or "").strip().rstrip("/")
        if public:
            allowed_origins.add(public)
        if origin.rstrip("/") not in allowed_origins:
            return jsonify(ok=False, message="Invalid origin."), 403

    keys = ("name", "email", "subject", "message")
    if any(not isinstance(data.get(key), str) for key in keys):
        return jsonify(ok=False, message="Check all form fields."), 400
    name, email, subject, message = [data[key].strip() for key in keys]
    if (
        not all((name, email, subject, message)) or data.get("website")
        or len(name) > 100 or len(email) > 254
        or len(subject) > 150 or len(message) > 3000
        or not re.fullmatch(r"[^\s@<>(),;:\\]+@[^\s@<>(),;:\\]+\.[^\s@<>(),;:\\]+", email)
        or any(c in name + email + subject for c in "\r\n\x00")
    ):
        return jsonify(ok=False, message="Check all form fields."), 400

    sender = clean_env("GMAIL_ADDRESS")
    receiver = clean_env("CONTACT_TO") or sender
    password = "".join(clean_env("GMAIL_APP_PASSWORD").split())
    if not sender or not password or password == "YOUR_APP_PASSWORD":
        print("Set GMAIL_ADDRESS and a real 16-character GMAIL_APP_PASSWORD in .env, then restart.", flush=True)
        return jsonify(ok=False, message="Email is not configured on the server yet."), 503
    if not password.isascii():
        print("GMAIL_APP_PASSWORD contains non-ASCII characters. Copy it again from Google.", flush=True)
        return jsonify(ok=False, message="Email is not configured correctly on the server."), 503

    if not allowed(request.remote_addr or "unknown"):
        return jsonify(ok=False, message="Too many messages. Try again later."), 429

    try:
        msg = EmailMessage()
        msg["Subject"] = f"Portfolio - {subject}"
        msg["From"] = sender
        msg["To"] = receiver
        msg["Reply-To"] = email
        msg.set_content(f"Name: {name}\nEmail: {email}\n\n{message}")
        send_gmail(msg, sender, password)
        return jsonify(ok=True, message="Message accepted for delivery.")
    except smtplib.SMTPAuthenticationError as error:
        print("Gmail rejected the account/App Password. SMTP code:", error.smtp_code, flush=True)
        return jsonify(ok=False, message="Gmail authentication failed."), 503
    except ConnectionError:
        print("Neither configured SMTP connection was ready. Run python app.py --check-smtp.", flush=True)
        return jsonify(ok=False, message="Cannot connect to Gmail from this network."), 503
    except (OSError, smtplib.SMTPException, ValueError) as error:
        print("Email error:", type(error).__name__, flush=True)
        return jsonify(ok=False, message="Could not send the message."), 503


if __name__ == "__main__":
    if "--check-smtp" in sys.argv:
        sys.exit(check_smtp())
    print("Portfolio: http://127.0.0.1:8000/oshada.html", flush=True)
    print("Mail method: Gmail SMTP (App Password)", flush=True)
    app.run(host="127.0.0.1", port=8000, debug=False)