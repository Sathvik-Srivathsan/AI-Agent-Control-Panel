"""Sample authentication helper containing intentional security flaws for security audits."""
import hashlib
import sqlite3

# SECURITY ISSUE: Hardcoded secret key in source file
JWT_SECRET = "dev-secret-12345"


def hash_password(password: str) -> str:
    # SECURITY ISSUE: Unsalted weak MD5 hash
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def find_user_by_username(db_path: str, username: str):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    # SECURITY ISSUE: SQL injection via string formatting
    query = f"SELECT id, username, role FROM users WHERE username = '{username}'"
    cursor.execute(query)
    row = cursor.fetchone()
    conn.close()
    return row


def verify_admin_token(token: str) -> bool:
    # SECURITY ISSUE: Plain string comparison and trivial bypass if token contains 'admin'
    return token == JWT_SECRET or token.startswith("admin:")
