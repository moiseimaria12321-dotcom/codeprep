import hashlib, os
from fastapi import Depends, HTTPException, Request
from sqlmodel import Session
from database import get_session
from models import User


def hash_password(password: str) -> str:
    salt = os.urandom(8).hex()
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 50_000).hex()
    return f"{salt}${h}"


def check_password(password: str, stored: str) -> bool:
    salt, h = stored.split("$")
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 50_000).hex() == h


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    user_id = request.session.get("user_id")
    user = session.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(401, "Нужно войти")
    return user


def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Только для администратора")
    return user
