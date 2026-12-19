"""Small local user memory for DevOps-Agent; stores preferences, never ADO result sets."""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from datetime import datetime, timezone


def _db_path() -> str:
    return os.getenv("DEVOPS_AGENT_MEMORY_DB", "/data/devops-agent-memory.sqlite3")


def _user_key(user_id: str | None) -> str:
    if not user_id or not user_id.strip():
        raise ValueError("A user ID is required for persistent memory")
    return hashlib.sha256(user_id.strip().encode("utf-8")).hexdigest()


def _connect(path: str) -> sqlite3.Connection:
    """Open the local memory DB with owner-only permissions."""
    db = sqlite3.connect(path, timeout=3)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return db


def memory_enabled(user_id: str | None) -> bool:
    """Memory is on by default; a user can disable it with a chat command."""
    if not user_id:
        return False
    path = _db_path()
    if not os.path.exists(path):
        return os.getenv("CHAT_MEMORY_ENABLED", "true").casefold() == "true"
    try:
        with _connect(path) as db:
            try:
                row = db.execute(
                    "SELECT enabled FROM learning_settings WHERE user_key = ?",
                    (_user_key(user_id),),
                ).fetchone()
            except sqlite3.OperationalError as exc:
                if "no such table" not in str(exc).casefold():
                    raise
                return os.getenv("CHAT_MEMORY_ENABLED", "true").casefold() == "true"
        return bool(row[0]) if row else os.getenv("CHAT_MEMORY_ENABLED", "true").casefold() == "true"
    except (sqlite3.Error, ValueError):
        return False


def set_memory_enabled(user_id: str | None, enabled: bool) -> None:
    if not user_id:
        return
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS learning_settings ("
                "user_key TEXT PRIMARY KEY, enabled INTEGER NOT NULL, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO learning_settings (user_key, enabled, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(user_key) DO UPDATE SET enabled=excluded.enabled, updated_at=excluded.updated_at",
                (_user_key(user_id), int(enabled), datetime.now(timezone.utc).isoformat()),
            )
    except (sqlite3.Error, ValueError):
        return


def forget_all(user_id: str | None) -> None:
    """Remove all learned per-user data and disable future memory."""
    if not user_id:
        return
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with _connect(path) as db:
            key = _user_key(user_id)
            for table in ("learned_preferences", "user_context", "agent_issues"):
                exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ?", (table,)
                ).fetchone()
                if exists:
                    db.execute(f"DELETE FROM {table} WHERE user_key = ?", (key,))
            db.execute(
                "CREATE TABLE IF NOT EXISTS learning_settings ("
                "user_key TEXT PRIMARY KEY, enabled INTEGER NOT NULL, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO learning_settings (user_key, enabled, updated_at) VALUES (?, 0, ?) "
                "ON CONFLICT(user_key) DO UPDATE SET enabled=0, updated_at=excluded.updated_at",
                (key, datetime.now(timezone.utc).isoformat()),
            )
    except (sqlite3.Error, ValueError):
        return


def memory_summary(user_id: str | None) -> dict[str, object]:
    """Return only the caller's bounded memory categories, never chat history."""
    if not user_id:
        return {"enabled": False, "items": []}
    path = _db_path()
    enabled = memory_enabled(user_id)
    if not enabled:
        return {"enabled": False, "items": []}
    if not os.path.exists(path):
        return {"enabled": enabled, "items": []}
    try:
        key = _user_key(user_id)
        items: list[str] = []
        with _connect(path) as db:
            try:
                row = db.execute(
                    "SELECT detail_level, response_format FROM learned_preferences WHERE user_key = ?", (key,)
                ).fetchone()
                if row:
                    if row[0] in DETAIL_LEVELS:
                        items.append(f"answer detail: {row[0]}")
                    if row[1] in RESPONSE_FORMATS:
                        items.append(f"format: {row[1]}")
            except sqlite3.Error:
                pass
            try:
                row = db.execute("SELECT last_project, last_topic FROM user_context WHERE user_key = ?", (key,)).fetchone()
                if row:
                    if row[0]:
                        items.append(f"recent ADO project: {row[0]}")
                    if row[1]:
                        items.append(f"recent ADO topic: {row[1]}")
            except sqlite3.Error:
                pass
            try:
                count = db.execute("SELECT COUNT(*) FROM agent_issues WHERE user_key = ?", (key,)).fetchone()
                if count and count[0]:
                    items.append("sanitized ADO error categories (counts only)")
            except sqlite3.Error:
                pass
        return {"enabled": enabled, "items": items}
    except (sqlite3.Error, ValueError):
        return {"enabled": False, "items": []}


# Learning memory is deliberately limited to enums. Never persist extracted
# text, prompts, responses, or arbitrary model-generated memory strings.
DETAIL_LEVELS = {"concise", "detailed"}
RESPONSE_FORMATS = {"markdown", "plain"}


def read_preferences(user_id: str | None) -> dict[str, str]:
    if not user_id or not memory_enabled(user_id):
        return {}
    path = _db_path()
    if not os.path.exists(path):
        return {}
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS learned_preferences ("
                "user_key TEXT PRIMARY KEY, detail_level TEXT, response_format TEXT, updated_at TEXT NOT NULL)"
            )
            row = db.execute(
                "SELECT detail_level, response_format FROM learned_preferences WHERE user_key = ?",
                (_user_key(user_id),),
            ).fetchone()
        if not row:
            return {}
        detail, response_format = row
        result = {}
        if detail in DETAIL_LEVELS:
            result["detail_level"] = detail
        if response_format in RESPONSE_FORMATS:
            result["response_format"] = response_format
        return result
    except (sqlite3.Error, ValueError):
        return {}


def learn_preferences(user_id: str | None, prompt: str) -> None:
    """Learn explicit style preferences as fixed enum values; discard source text."""
    if not user_id or not memory_enabled(user_id):
        return
    normalized = prompt.casefold()
    # Do not learn from a message that resembles a credential disclosure.
    if _looks_sensitive(normalized):
        return
    if not re.search(
        r"\b(i prefer|i like|i want|from now on|always|please (?:be|keep|make|answer|respond|use)|"
        r"keep (?:your |the )?(?:answers|responses|reply)|answer (?:in|with)|respond (?:in|with)|"
        r"be (?:more )?(?:concise|brief|detailed)|more concise|more detailed)\b",
        normalized,
    ):
        return

    detail = None
    if re.search(r"\b(concise|brief|shorter|less detail|keep it short)\b", normalized):
        detail = "concise"
    elif re.search(r"\b(detailed|more detail|explain fully|more thorough)\b", normalized):
        detail = "detailed"

    response_format = None
    if re.search(r"\b(markdown|tables?|bullet points|formatted)\b", normalized):
        response_format = "markdown"
    elif re.search(r"\b(plain text|no formatting|without formatting)\b", normalized):
        response_format = "plain"
    if not detail and not response_format:
        return

    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS learned_preferences ("
                "user_key TEXT PRIMARY KEY, detail_level TEXT, response_format TEXT, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO learned_preferences (user_key, detail_level, response_format, updated_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(user_key) DO UPDATE SET "
                "detail_level = COALESCE(excluded.detail_level, learned_preferences.detail_level), "
                "response_format = COALESCE(excluded.response_format, learned_preferences.response_format), "
                "updated_at = excluded.updated_at",
                (_user_key(user_id), detail, response_format, datetime.now(timezone.utc).isoformat()),
            )
    except (sqlite3.Error, ValueError):
        return


def forget_preferences(user_id: str | None) -> None:
    if not user_id:
        return
    path = _db_path()
    if not os.path.exists(path):
        return
    try:
        with _connect(path) as db:
            db.execute("DELETE FROM learned_preferences WHERE user_key = ?", (_user_key(user_id),))
    except (sqlite3.Error, ValueError):
        return


def _looks_sensitive(value: str) -> bool:
    """Conservative check for common credential markers and secret formats."""
    markers = (
        r"\b(password|passwd|pwd|secret|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|"
        r"personal[_ -]?access[_ -]?token|\bpat\b|client[_ -]?secret|authorization)\b\s*[:=]",
        r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}",
        r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
        r"\bAKIA[0-9A-Z]{16}\b",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    )
    return any(re.search(pattern, value, re.IGNORECASE) for pattern in markers)


def _safe_project_hint(value: str | None) -> str | None:
    """Keep only a short project-name-shaped hint, never arbitrary text or URLs."""
    if not value:
        return None
    candidate = value.strip()
    if len(candidate) > 100 or _looks_sensitive(candidate):
        return None
    if any(char in candidate for char in ("@", ":", "/", "\\", "\n", "\r")):
        return None
    if len(candidate) >= 32 and not re.search(r"[ .()']", candidate):
        return None
    if not re.fullmatch(r"[\w .()'-]+", candidate, flags=re.UNICODE):
        return None
    return candidate


def read_context(user_id: str | None) -> dict[str, str]:
    if not user_id or not memory_enabled(user_id):
        return {}
    path = _db_path()
    if not os.path.exists(path):
        return {}
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS user_context ("
                "user_key TEXT PRIMARY KEY, last_project TEXT, last_topic TEXT)"
            )
            row = db.execute(
                "SELECT last_project, last_topic FROM user_context WHERE user_key = ?",
                (_user_key(user_id),),
            ).fetchone()
        if not row:
            return {}
        return {key: value for key, value in zip(("last_project", "last_topic"), row) if value}
    except (sqlite3.Error, ValueError):
        return {}


def remember_context(user_id: str | None, project: str | None, topic: str | None) -> None:
    """Persist the latest useful project/topic hint for follow-up questions in new chats."""
    if not user_id or not memory_enabled(user_id) or (not project and not topic):
        return
    project = _safe_project_hint(project)
    if not project and not topic:
        return
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS user_context ("
                "user_key TEXT PRIMARY KEY, last_project TEXT, last_topic TEXT)"
            )
            db.execute(
                "INSERT INTO user_context (user_key, last_project, last_topic) VALUES (?, ?, ?) "
                "ON CONFLICT(user_key) DO UPDATE SET "
                "last_project = COALESCE(excluded.last_project, user_context.last_project), "
                "last_topic = COALESCE(excluded.last_topic, user_context.last_topic)",
                (_user_key(user_id), project[:200] if project else None, topic[:60] if topic else None),
            )
    except (sqlite3.Error, ValueError):
        # Memory is helpful context, not a dependency for answering ADO queries.
        return


def remember_agent_issue(user_id: str | None, topic: str, error_kind: str) -> int:
    """Persist a privacy-safe failure signature; never store prompts, tokens, or ADO data."""
    if not user_id or not memory_enabled(user_id):
        return 1
    allowed_topics = {"projects", "project details", "project overview", "repositories", "branches", "pull requests", "policies", "permissions", "access review", "teams", "pipelines", "pipeline runs", "work items", "areas", "iterations", "test plans", "test runs", "feeds", "packages", "agent pools", "library groups", "environments", "release readiness", "delivery flow", "other"}
    allowed_errors = {"unexpected", "network", "rate_limited", "access_denied", "not_found", "invalid_response"}
    topic = topic if topic in allowed_topics else "other"
    error_kind = error_kind if error_kind in allowed_errors else "unexpected"
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with _connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS agent_issues ("
                "user_key TEXT NOT NULL, topic TEXT NOT NULL, error_kind TEXT NOT NULL, "
                "occurrences INTEGER NOT NULL DEFAULT 1, last_seen TEXT NOT NULL, "
                "PRIMARY KEY (user_key, topic, error_kind))"
            )
            db.execute(
                "INSERT INTO agent_issues (user_key, topic, error_kind, occurrences, last_seen) "
                "VALUES (?, ?, ?, 1, ?) ON CONFLICT(user_key, topic, error_kind) DO UPDATE SET "
                "occurrences = occurrences + 1, last_seen = excluded.last_seen",
                (_user_key(user_id), topic, error_kind, datetime.now(timezone.utc).isoformat()),
            )
            row = db.execute(
                "SELECT occurrences FROM agent_issues WHERE user_key = ? AND topic = ? AND error_kind = ?",
                (_user_key(user_id), topic, error_kind),
            ).fetchone()
            return int(row[0]) if row else 1
    except (sqlite3.Error, ValueError):
        return 1


def clear_agent_issue(user_id: str | None, topic: str) -> None:
    """Clear stored failure fingerprints for an operation after it succeeds."""
    path = _db_path()
    if not os.path.exists(path):
        return
    try:
        with _connect(path) as db:
            db.execute("DELETE FROM agent_issues WHERE user_key = ? AND topic = ?", (_user_key(user_id), topic))
    except (sqlite3.Error, ValueError):
        return
