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
    return hashlib.sha256((user_id or "default-user").encode("utf-8")).hexdigest()


# Learning memory is deliberately limited to enums. Never persist extracted
# text, prompts, responses, or arbitrary model-generated memory strings.
DETAIL_LEVELS = {"concise", "detailed"}
RESPONSE_FORMATS = {"markdown", "plain"}


def read_preferences(user_id: str | None) -> dict[str, str]:
    if not user_id:
        return {}
    path = _db_path()
    if not os.path.exists(path):
        return {}
    try:
        with sqlite3.connect(path, timeout=3) as db:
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
    except sqlite3.Error:
        return {}


def learn_preferences(user_id: str | None, prompt: str) -> None:
    """Learn explicit style preferences as fixed enum values; discard source text."""
    if not user_id:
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
        with sqlite3.connect(path, timeout=3) as db:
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
    except sqlite3.Error:
        return


def forget_preferences(user_id: str | None) -> None:
    if not user_id:
        return
    path = _db_path()
    if not os.path.exists(path):
        return
    try:
        with sqlite3.connect(path, timeout=3) as db:
            db.execute("DELETE FROM learned_preferences WHERE user_key = ?", (_user_key(user_id),))
    except sqlite3.Error:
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


def read_context(user_id: str | None) -> dict[str, str]:
    path = _db_path()
    if not os.path.exists(path):
        return {}
    try:
        with sqlite3.connect(path, timeout=3) as db:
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
    except sqlite3.Error:
        return {}


def remember_context(user_id: str | None, project: str | None, topic: str | None) -> None:
    """Persist the latest useful project/topic hint for follow-up questions in new chats."""
    if not project and not topic:
        return
    if project and _looks_sensitive(project):
        project = None
    if not project and not topic:
        return
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with sqlite3.connect(path, timeout=3) as db:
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
    except sqlite3.Error:
        # Memory is helpful context, not a dependency for answering ADO queries.
        return


def remember_agent_issue(user_id: str | None, topic: str, error_kind: str) -> int:
    """Persist a privacy-safe failure signature; never store prompts, tokens, or ADO data."""
    allowed_topics = {"projects", "project details", "project overview", "repositories", "branches", "pull requests", "policies", "permissions", "access review", "teams", "pipelines", "pipeline runs", "work items", "areas", "iterations", "test plans", "test runs", "feeds", "packages", "agent pools", "library groups", "environments", "release readiness", "delivery flow", "other"}
    allowed_errors = {"unexpected", "network", "rate_limited", "access_denied", "not_found", "invalid_response"}
    topic = topic if topic in allowed_topics else "other"
    error_kind = error_kind if error_kind in allowed_errors else "unexpected"
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
    try:
        with sqlite3.connect(path, timeout=3) as db:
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
    except sqlite3.Error:
        return 1


def clear_agent_issue(user_id: str | None, topic: str) -> None:
    """Clear stored failure fingerprints for an operation after it succeeds."""
    path = _db_path()
    if not os.path.exists(path):
        return
    try:
        with sqlite3.connect(path, timeout=3) as db:
            db.execute("DELETE FROM agent_issues WHERE user_key = ? AND topic = ?", (_user_key(user_id), topic))
    except sqlite3.Error:
        return
