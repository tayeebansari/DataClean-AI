import os, secrets
DATA = os.path.abspath(os.getenv("DATA_DIR") or os.path.join(os.path.dirname(__file__), "instance"))
os.makedirs(DATA, exist_ok=True)

def secret():
    path = os.path.join(DATA, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as fh: fh.write(secrets.token_hex(32))
    with open(path) as fh: return fh.read()

class Config:
    DATA_DIR = DATA
    SECRET_KEY = os.getenv("SECRET_KEY") or secret()
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_UPLOAD_MB', 10)) * 1024 * 1024
    SESSION_COOKIE_SECURE = os.getenv('COOKIE_SECURE') == '1'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
