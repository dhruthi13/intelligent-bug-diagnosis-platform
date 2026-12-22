import hashlib
import hmac
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import dotenv_values
from sqlalchemy.orm import Session

from app.models.user import AuthSession, PasswordResetToken, User


PASSWORD_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${derived.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations_text, salt, expected = password_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            int(iterations_text),
        ).hex()
        return hmac.compare_digest(derived, expected)
    except (TypeError, ValueError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User, remember_me: bool = False) -> str:
    token = secrets.token_urlsafe(32)
    ttl = timedelta(days=7) if remember_me else timedelta(hours=12)
    session = AuthSession(
        token_hash=token_hash(token),
        user_id=user.id,
        expires_at=datetime.now(timezone.utc) + ttl,
    )
    db.add(session)
    db.commit()
    return token


def revoke_user_sessions(db: Session, user_id: int) -> None:
    db.query(AuthSession).filter(AuthSession.user_id == user_id).delete()
    db.commit()


def get_user_from_token(db: Session, token: Optional[str]) -> Optional[User]:
    if not token:
        return None
    session = db.query(AuthSession).filter(AuthSession.token_hash == token_hash(token)).first()
    if not session:
        return None
    expires = session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        db.delete(session)
        db.commit()
        return None
    user = db.query(User).filter(User.id == session.user_id, User.is_active == 1).first()
    return user


def create_password_reset_token(db: Session, user: User, ttl_minutes: int = 15) -> str:
    now = datetime.now(timezone.utc)
    # Invalidate prior unused tokens for this user
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now})
    raw_token = secrets.token_urlsafe(32)
    record = PasswordResetToken(
        token_hash=token_hash(raw_token),
        user_id=user.id,
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    db.add(record)
    db.commit()
    return raw_token


def verify_and_consume_reset_token(db: Session, raw_token: str, new_password: str) -> Optional[User]:
    if not raw_token or not new_password:
        return None
    now = datetime.now(timezone.utc)
    record = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash(raw_token.strip()),
        PasswordResetToken.used_at.is_(None),
    ).first()
    if not record:
        return None
    expires = record.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        return None
    user = db.query(User).filter(User.id == record.user_id, User.is_active == 1).first()
    if not user:
        return None
    user.password_hash = hash_password(new_password)
    record.used_at = now
    db.query(AuthSession).filter(AuthSession.user_id == user.id).delete()
    db.commit()
    db.refresh(user)
    return user


SMTP_FILE = Path(__file__).resolve().parents[2] / ".env"


def _mail_settings():
    # Re-read local settings after edits. Explicit deployment variables take priority.
    local = dotenv_values(SMTP_FILE, encoding="utf-8-sig", interpolate=False)
    keys = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_PORT", "SMTP_FROM", "APP_BASE_URL")
    return {key: os.getenv(key) or local.get(key) or "" for key in keys}


def smtp_configured() -> bool:
    settings = _mail_settings()
    return all(settings[key].strip() for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"))


def send_password_reset_email(recipient_email: str, raw_token: str) -> Dict[str, Any]:
    if not smtp_configured():
        return {
            "configured": False,
            "delivered": False,
            "message": "SMTP email delivery is not configured (set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD in .env).",
        }
    settings = _mail_settings()
    host = settings["SMTP_HOST"]
    port = int(settings["SMTP_PORT"] or "587")
    username = settings["SMTP_USER"]
    password = settings["SMTP_PASSWORD"]
    sender = settings["SMTP_FROM"] or username
    base_url = (settings["APP_BASE_URL"] or "http://localhost:5173").rstrip("/")

    msg = EmailMessage()
    msg["Subject"] = "Password Reset — Intelligent Bug Diagnosis Platform"
    msg["From"] = sender
    msg["To"] = recipient_email
    msg.set_content(
        "A password reset was requested for your Intelligent Bug Diagnosis Platform account.\n\n"
        f"Reset token: {raw_token}\n"
        f"Reset link: {base_url}/#reset_token={raw_token}\n\n"
        "This token expires in 15 minutes. If you did not request a reset, ignore this email."
    )
    with smtplib.SMTP(host, port, timeout=15) as server:
        server.starttls()
        server.login(username, password)
        server.send_message(msg)
    return {"configured": True, "delivered": True, "message": "Password reset email sent."}
