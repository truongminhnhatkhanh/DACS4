import secrets
import hmac
import hashlib
from datetime import datetime
import bcrypt
from server.config import env
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

def normalize_user(user):
    if not user:
        return None
    res = dict(user)
    pairs = [
        ("anonymousName", "anonymous_name"),
        ("avatarUrl", "avatar_url"),
        ("recoveryEmail", "recovery_email"),
        ("recoveryTokenHash", "recovery_token_hash"),
        ("recoveryCodeHash", "recovery_code_hash"),
        ("passwordHash", "password_hash"),
        ("isGuest", "is_guest"),
        ("lastLoginAt", "last_login_at"),
        ("createdAt", "created_at"),
        ("updatedAt", "updated_at"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c in ["createdAt", "updatedAt", "lastLoginAt"] and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    if "isGuest" in res:
        res["isGuest"] = bool(res["isGuest"])
        res["is_guest"] = bool(res["is_guest"])
    return res

def generate_secure_recovery_code() -> str:
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    code_chars = [secrets.choice(chars) for _ in range(16)]
    parts = [''.join(code_chars[i:i+4]) for i in range(0, 16, 4)]
    return '-'.join(parts)

def hash_recovery_code(plain_code: str) -> str:
    normalized = (plain_code or '').strip().upper()
    cleaned = ''.join(c for c in normalized if c.isalnum())
    return hmac.new(env.RECOVERY_SECRET.encode('utf-8'), cleaned.encode('utf-8'), hashlib.sha256).hexdigest()

def create_user(
    user_id: str,
    anonymous_name: str,
    username: str = None,
    avatar_url: str = None,
    bio: str = None,
    recovery_email: str = None,
    recovery_token_hash: str = None,
    recovery_code_hash: str = None,
    password_hash: str = None,
    role: str = 'user',
    status: str = 'ACTIVE',
    is_guest: bool = False
):
    now = datetime.utcnow()
    clean_email = recovery_email.strip().lower() if recovery_email else None

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO users 
                   (id, username, anonymousName, avatarUrl, bio, recoveryEmail, recoveryTokenHash, recoveryCodeHash, passwordHash, role, status, isGuest, lastLoginAt, createdAt, updatedAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (user_id, username, anonymous_name, avatar_url, bio, clean_email, recovery_token_hash, recovery_code_hash, password_hash, role, status, 1 if is_guest else 0, now, now, now)
            )
        conn.close()
        return normalize_user({
            "id": user_id,
            "username": username,
            "anonymousName": anonymous_name,
            "avatarUrl": avatar_url,
            "bio": bio,
            "recoveryEmail": clean_email,
            "role": role,
            "status": status,
            "isGuest": is_guest,
            "createdAt": now.isoformat()
        })
    else:
        store = get_local_store()
        new_user = {
            "id": user_id,
            "username": username,
            "anonymous_name": anonymous_name,
            "avatar_url": avatar_url,
            "bio": bio,
            "recovery_email": clean_email,
            "recovery_token_hash": recovery_token_hash,
            "recovery_code_hash": recovery_code_hash,
            "password_hash": password_hash,
            "role": role,
            "status": status,
            "is_guest": bool(is_guest),
            "last_login_at": now.isoformat(),
            "created_at": now.isoformat()
        }
        store["users"].append(new_user)
        save_local_store(store)
        return normalize_user(new_user)

def get_user_by_id(user_id: str):
    if not user_id:
        return None
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            row = cur.fetchone()
        conn.close()
        return normalize_user(row)
    else:
        store = get_local_store()
        u = next((u for u in store["users"] if u.get("id") == user_id), None)
        return normalize_user(u)

def find_user_by_username(username: str):
    if not username:
        return None
    clean = username.strip().lower()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE LOWER(username) = %s", (clean,))
            row = cur.fetchone()
        conn.close()
        return normalize_user(row)
    else:
        store = get_local_store()
        u = next((u for u in store["users"] if u.get("username") and u["username"].strip().lower() == clean), None)
        return normalize_user(u)

def find_user_by_recovery_email(email: str):
    if not email:
        return None
    clean = email.strip().lower()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE LOWER(recoveryEmail) = %s AND status != 'DELETED'", (clean,))
            row = cur.fetchone()
        conn.close()
        return normalize_user(row)
    else:
        store = get_local_store()
        u = next((u for u in store["users"] if u.get("recovery_email") and u["recovery_email"].strip().lower() == clean and u.get("status") != 'DELETED'), None)
        return normalize_user(u)

def find_user_by_recovery_code(plain_code: str):
    if not plain_code:
        return None
    clean = ''.join(c for c in plain_code.strip().upper() if c.isalnum())
    token_hash = hash_recovery_code(clean)
    raw_code_upper = plain_code.strip().upper()

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE recoveryTokenHash = %s AND status != 'DELETED'", (token_hash,))
            row = cur.fetchone()
            if row:
                conn.close()
                return normalize_user(row)

            cur.execute("SELECT * FROM users WHERE recoveryTokenHash IS NULL AND recoveryCodeHash IS NOT NULL AND status != 'DELETED' LIMIT 20")
            legacy_rows = cur.fetchall()
            for u in legacy_rows:
                h = (u.get("recoveryCodeHash") or u.get("recovery_code_hash") or "").encode('utf-8')
                match = False
                try:
                    if bcrypt.checkpw(clean.encode('utf-8'), h) or bcrypt.checkpw(raw_code_upper.encode('utf-8'), h):
                        match = True
                except Exception:
                    pass
                if match:
                    cur.execute("UPDATE users SET recoveryTokenHash = %s, recoveryCodeHash = NULL WHERE id = %s", (token_hash, u["id"]))
                    u["recoveryTokenHash"] = token_hash
                    u["recoveryCodeHash"] = None
                    conn.close()
                    return normalize_user(u)
        conn.close()
        return None
    else:
        store = get_local_store()
        match = next((u for u in store["users"] if (u.get("recovery_token_hash") == token_hash or u.get("recoveryTokenHash") == token_hash) and u.get("status") != 'DELETED'), None)
        if match:
            return normalize_user(match)

        for u in store["users"]:
            if not u.get("recovery_token_hash") and u.get("recovery_code_hash") and u.get("status") != 'DELETED':
                h = u["recovery_code_hash"].encode('utf-8')
                is_match = False
                try:
                    if bcrypt.checkpw(clean.encode('utf-8'), h) or bcrypt.checkpw(raw_code_upper.encode('utf-8'), h):
                        is_match = True
                except Exception:
                    pass
                if is_match:
                    u["recovery_token_hash"] = token_hash
                    u["recovery_code_hash"] = None
                    save_local_store(store)
                    return normalize_user(u)
        return None

def regenerate_recovery_code(user_id: str):
    new_plain_code = generate_secure_recovery_code()
    new_hash = hash_recovery_code(new_plain_code)

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET recoveryTokenHash = %s, recoveryCodeHash = NULL WHERE id = %s", (new_hash, user_id))
        conn.close()
    else:
        store = get_local_store()
        u = next((user for user in store["users"] if user.get("id") == user_id), None)
        if u:
            u["recovery_token_hash"] = new_hash
            u["recovery_code_hash"] = None
            save_local_store(store)

    return {"newRecoveryCode": new_plain_code}

def update_user_profile(user_id: str, anonymous_name: str = None, avatar_url: str = None, bio: str = None, recovery_email: str = None):
    clean_email = recovery_email.strip().lower() if recovery_email is not None else None

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        updates = []
        params = []
        if anonymous_name is not None:
            updates.append("anonymousName = %s")
            params.append(anonymous_name)
        if avatar_url is not None:
            updates.append("avatarUrl = %s")
            params.append(avatar_url)
        if bio is not None:
            updates.append("bio = %s")
            params.append(bio)
        if recovery_email is not None:
            updates.append("recoveryEmail = %s")
            params.append(clean_email)

        if updates:
            params.append(user_id)
            sql = f"UPDATE users SET {', '.join(updates)} WHERE id = %s"
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
        conn.close()
        return get_user_by_id(user_id)
    else:
        store = get_local_store()
        user = next((u for u in store["users"] if u.get("id") == user_id), None)
        if user:
            if anonymous_name is not None:
                user["anonymous_name"] = anonymous_name
            if avatar_url is not None:
                user["avatar_url"] = avatar_url
            if bio is not None:
                user["bio"] = bio
            if recovery_email is not None:
                user["recovery_email"] = clean_email
            save_local_store(store)
        return normalize_user(user)

def change_password(user_id: str, new_password_hash: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET passwordHash = %s, updatedAt = NOW() WHERE id = %s", (new_password_hash, user_id))
        conn.close()
        return True
    else:
        store = get_local_store()
        user = next((u for u in store["users"] if u.get("id") == user_id), None)
        if user:
            user["password_hash"] = new_password_hash
            save_local_store(store)
            return True
        return False

def update_user_status(user_id: str, new_status: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET status = %s, updatedAt = NOW() WHERE id = %s", (new_status, user_id))
        conn.close()
        return True
    else:
        store = get_local_store()
        user = next((u for u in store["users"] if u.get("id") == user_id), None)
        if user:
            user["status"] = new_status
            save_local_store(store)
            return True
        return False

def record_last_login(user_id: str):
    now = datetime.utcnow()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET lastLoginAt = %s WHERE id = %s", (now, user_id))
        conn.close()
    else:
        store = get_local_store()
        user = next((u for u in store["users"] if u.get("id") == user_id), None)
        if user:
            user["last_login_at"] = now.isoformat()
            save_local_store(store)

def count_users() -> int:
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM users WHERE role = 'user' AND status = 'ACTIVE'")
            row = cur.fetchone()
        conn.close()
        return row["total"] if row else 0
    else:
        store = get_local_store()
        return len([u for u in store["users"] if u.get("role") == 'user' and u.get("status") == 'ACTIVE'])

def get_all_users_admin():
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, anonymousName, avatarUrl, bio, recoveryEmail, role, status, isGuest, lastLoginAt, createdAt FROM users ORDER BY createdAt DESC"
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_user(r) for r in rows]
    else:
        store = get_local_store()
        result = []
        for u in store["users"]:
            item = dict(u)
            item.pop("password_hash", None)
            item.pop("recovery_code_hash", None)
            item.pop("recovery_token_hash", None)
            result.append(normalize_user(item))
        return result
