"""Minimal corporate users and roles for KARDON BOX.

Corporate mode is optional: desktop installations keep working without login.
Passwords use scrypt with per-user salt; sessions are opaque tokens stored as
SHA-256 hashes with expiry. This is deliberately small, not an enterprise IAM.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from kardon.core import platform as pf

ROLES: dict[str, dict[str, Any]] = {
    "owner": {"label": "Владелец предприятия", "permissions": ["*"]},
    "admin": {"label": "Администратор", "permissions": ["*"]},
    "agronomist": {"label": "Агроном", "permissions": ["view", "edit_memory", "edit_land", "edit_production", "edit_documents", "import"]},
    "engineer": {"label": "Инженер", "permissions": ["view", "edit_memory", "edit_equipment", "edit_documents", "import"]},
    "economist": {"label": "Экономист", "permissions": ["view", "edit_memory", "edit_production", "edit_land", "edit_documents", "import"]},
    "observer": {"label": "Наблюдатель", "permissions": ["view"]},
}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _hash_password(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32).hex()


def _public(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item.pop("password_hash", None)
    item.pop("salt", None)
    item["role_label"] = ROLES.get(str(item.get("role")), {}).get("label", item.get("role"))
    item["active"] = bool(item.get("active"))
    return item


def permissions_for(role: str) -> list[str]:
    return list(ROLES.get(role, {}).get("permissions", ["view"]))


def has_permission(role: str, action: str) -> bool:
    perms = permissions_for(role)
    return "*" in perms or "view" in perms and action == "view" or action in perms


def auth_status(enterprise_id: str = "") -> dict[str, Any]:
    cfg = pf.load_config()
    enabled = bool(cfg.get("corporate_auth", False))
    users_count = 0
    try:
        with pf.get_db() as (db, mode):
            if enterprise_id:
                users_count = int(pf._q(db, "SELECT COUNT(*) AS c FROM platform_users WHERE enterprise_id = ? AND active = 1", (enterprise_id,))[0]["c"])
    except Exception:  # noqa: BLE001
        pass
    return {"enabled": enabled, "users_count": users_count, "roles": {key: value["label"] for key, value in ROLES.items()}, "note": "Корпоративный вход выключен по умолчанию для автономной desktop-редакции."}


def set_corporate_auth(enabled: bool, actor: str = "") -> dict[str, Any]:
    cfg = pf.load_config()
    cfg["corporate_auth"] = bool(enabled)
    pf.save_config(cfg)
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event("", "auth", "info", "Корпоративный режим пользователей изменён", f"enabled={bool(enabled)}", actor)
    except Exception:  # noqa: BLE001
        pass
    return auth_status()


def list_users(enterprise_id: str) -> list[dict[str, Any]]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_users WHERE enterprise_id = ? ORDER BY role, display_name, username", (enterprise_id,))
    return [_public(row) for row in rows]


def create_user(enterprise_id: str, payload: dict[str, Any], actor: str = "") -> dict[str, Any]:
    username = str(payload.get("username") or "").strip().lower()
    password = str(payload.get("password") or "")
    role = str(payload.get("role") or "observer")
    if len(username) < 2:
        raise ValueError("Имя пользователя должно содержать не менее 2 символов.")
    if len(password) < 6:
        raise ValueError("Пароль должен содержать не менее 6 символов.")
    if role not in ROLES:
        raise ValueError("Неизвестная роль пользователя.")
    salt = secrets.token_hex(16)
    now = _now()
    user_id = pf._new_id("usr")
    display_name = str(payload.get("display_name") or username)[:160]
    with pf.get_db() as (db, mode):
        pf._require_enterprise(db, enterprise_id)
        if pf._q(db, "SELECT id FROM platform_users WHERE enterprise_id = ? AND username = ?", (enterprise_id, username)):
            raise ValueError("Пользователь с таким именем уже существует.")
        pf._x(db, "INSERT INTO platform_users (id, enterprise_id, username, display_name, role, password_hash, salt, active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (user_id, enterprise_id, username, display_name, role, _hash_password(password, salt), salt, 1, now))
        row = pf._q(db, "SELECT * FROM platform_users WHERE id = ?", (user_id,))[0]
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event(enterprise_id, "auth", "info", "Создан пользователь", f"{username} · {role}", actor)
    except Exception:  # noqa: BLE001
        pass
    return _public(row)


def update_user(user_id: str, payload: dict[str, Any], actor: str = "") -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_users WHERE id = ?", (user_id,))
        if not rows:
            raise LookupError("Пользователь не найден.")
        current = rows[0]
        role = str(payload.get("role") or current["role"])
        if role not in ROLES:
            raise ValueError("Неизвестная роль пользователя.")
        display_name = str(payload.get("display_name") if payload.get("display_name") is not None else current["display_name"])[:160]
        active = int(bool(payload.get("active")) if payload.get("active") is not None else bool(current["active"]))
        pf._x(db, "UPDATE platform_users SET display_name=?, role=?, active=? WHERE id=?", (display_name, role, active, user_id))
        if payload.get("password"):
            password = str(payload["password"])
            if len(password) < 6:
                raise ValueError("Пароль должен содержать не менее 6 символов.")
            salt = secrets.token_hex(16)
            pf._x(db, "UPDATE platform_users SET password_hash=?, salt=? WHERE id=?", (_hash_password(password, salt), salt, user_id))
        if not active:
            pf._x(db, "DELETE FROM platform_sessions WHERE user_id = ?", (user_id,))
        row = pf._q(db, "SELECT * FROM platform_users WHERE id = ?", (user_id,))[0]
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event(str(row.get("enterprise_id") or ""), "auth", "info", "Пользователь изменён", f"{row['username']} · {row['role']} · active={bool(row['active'])}", actor)
    except Exception:  # noqa: BLE001
        pass
    return _public(row)


def delete_user(user_id: str, actor: str = "") -> dict[str, Any]:
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_users WHERE id = ?", (user_id,))
        if not rows:
            raise LookupError("Пользователь не найден.")
        if rows[0]["role"] == "owner" and int(pf._q(db, "SELECT COUNT(*) AS c FROM platform_users WHERE enterprise_id = ? AND role = 'owner' AND active = 1", (rows[0]["enterprise_id"],))[0]["c"]) <= 1:
            raise ValueError("Нельзя удалить единственного владельца предприятия.")
        pf._x(db, "DELETE FROM platform_sessions WHERE user_id = ?", (user_id,))
        pf._x(db, "DELETE FROM platform_users WHERE id = ?", (user_id,))
        eid = str(rows[0].get("enterprise_id") or "")
        username = str(rows[0].get("username") or "")
    try:
        from kardon.core import platform_genesis as gen

        gen.log_event(eid, "auth", "warning", "Пользователь удалён", username, actor)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True}


def login(enterprise_id: str, username: str, password: str) -> dict[str, Any]:
    username = username.strip().lower()
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT * FROM platform_users WHERE enterprise_id = ? AND username = ? AND active = 1", (enterprise_id, username))
        if not rows or _hash_password(password, rows[0]["salt"]) != rows[0]["password_hash"]:
            raise PermissionError("Неверное имя пользователя или пароль.")
        user = rows[0]
        token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        expires = (now + timedelta(hours=12)).isoformat(timespec="seconds")
        pf._x(db, "INSERT INTO platform_sessions (id, user_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)", (pf._new_id("ses"), user["id"], hashlib.sha256(token.encode("utf-8")).hexdigest(), now.isoformat(timespec="seconds"), expires))
        pf._x(db, "UPDATE platform_users SET last_login = ? WHERE id = ?", (now.isoformat(timespec="seconds"), user["id"]))
        pf._x(db, "DELETE FROM platform_sessions WHERE expires_at < ?", (now.isoformat(timespec="seconds"),))
    return {"ok": True, "token": token, "expires_at": expires, "user": _public(user), "permissions": permissions_for(str(user["role"]))}


def logout(token: str) -> dict[str, Any]:
    if token:
        with pf.get_db() as (db, mode):
            pf._x(db, "DELETE FROM platform_sessions WHERE token_hash = ?", (hashlib.sha256(token.encode("utf-8")).hexdigest(),))
    return {"ok": True}


def authenticate(token: str) -> dict[str, Any] | None:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with pf.get_db() as (db, mode):
        rows = pf._q(db, "SELECT s.expires_at, u.* FROM platform_sessions s JOIN platform_users u ON u.id = s.user_id WHERE s.token_hash = ? AND u.active = 1", (token_hash,))
        if not rows:
            return None
        row = rows[0]
        if str(row.get("expires_at") or "") < _now():
            pf._x(db, "DELETE FROM platform_sessions WHERE token_hash = ?", (token_hash,))
            return None
    user = _public(row)
    return {"user": user, "permissions": permissions_for(str(user["role"]))}


def required_action(method: str, path: str) -> str:
    if method.upper() in {"GET", "HEAD", "OPTIONS"}:
        return "view"
    if "/users" in path or "/auth/" in path:
        return "manage_users"
    if "/box/backup" in path or "/box/restore" in path or "/integrations/postgres" in path:
        return "settings"
    if "/integrations/" in path:
        return "integrations"
    if "/memory" in path or "/documents" in path or "/observations" in path:
        return "edit_memory" if "/memory" in path else "edit_documents"
    if "/equipment" in path or "/safety/" in path:
        return "edit_equipment"
    if "/parcels" in path or "/fields" in path or "/departments" in path:
        return "edit_land"
    if "/production" in path:
        return "edit_production"
    if "/import" in path or "/adapters" in path:
        return "import"
    return "settings"


def authorize(method: str, path: str, token: str) -> dict[str, Any] | None:
    """Return session if the request is authorized; None if unauthenticated."""
    session = authenticate(token)
    if not session:
        return None
    if has_permission(str(session["user"]["role"]), required_action(method, path)):
        return session
    raise PermissionError("Недостаточно прав для этого действия.")
