import os, secrets, hashlib
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from jose import jwt, JWTError
from passlib.context import CryptContext

load_dotenv()
SECRET = os.getenv("SECRET_KEY", "")
if os.getenv("ENVIRONMENT", "development").lower() == "production":
    if len(SECRET) < 32 or SECRET.lower().startswith(("replace-", "your-", "dev-")):
        raise RuntimeError("Set a unique SECRET_KEY of at least 32 characters before production startup.")
elif not SECRET:
    SECRET = secrets.token_urlsafe(48)  # ephemeral development key; tokens expire on restart
ALGORITHM = "HS256"
pwd = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")

def validate_password(value: str):
    if len(value) < 10 or len(value) > 128:
        raise ValueError("Password must be between 10 and 128 characters.")
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Password must contain at least one letter and one number.")

def hash_password(value):
    validate_password(value)
    return pwd.hash(value)

def verify_password(value, hashed):
    try:
        return pwd.verify(value, hashed)
    except Exception:
        return False

def create_access_token(user_id, token_version=0):
    exp = datetime.now(timezone.utc) + timedelta(minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", "30")))
    return jwt.encode({"sub": str(user_id), "ver": token_version, "type": "access", "exp": exp}, SECRET, algorithm=ALGORITHM)

def decode_token(token):
    try:
        payload = jwt.decode(token, SECRET, algorithms=[ALGORITHM])
        if payload.get("type", "access") != "access": return None
        return int(payload["sub"])
    except (JWTError, ValueError, KeyError, TypeError):
        return None

def create_refresh_token():
    return secrets.token_urlsafe(48)

def hash_refresh_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def decode_access_payload(token):
    try:
        return jwt.decode(token, SECRET, algorithms=[ALGORITHM])
    except JWTError:
        return None
