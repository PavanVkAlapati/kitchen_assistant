from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, List


@dataclass
class SimpleSession:
    session_id: str
    state: Dict[str, Any] = field(default_factory=dict)
    touched_at: float = field(default_factory=lambda: time.time())

    def touch(self) -> None:
        self.touched_at = time.time()


# Global in-memory store (stateful within the same Python process)
_SESSION_STORE: Dict[str, SimpleSession] = {}


def get_session(session_id: str = "default") -> SimpleSession:
    sid = (session_id or "default").strip() or "default"
    sess = _SESSION_STORE.get(sid)
    if sess is None:
        sess = SimpleSession(session_id=sid)
        _SESSION_STORE[sid] = sess
    sess.touch()
    return sess


def sessionize(session=None, session_id: str = "default") -> SimpleSession:
    """
    If ADK/runtime passes a session-like object with `.state`, use it.
    Otherwise use our in-memory SimpleSession.
    """
    if session is not None and hasattr(session, "state"):
        return session  # type: ignore
    return get_session(session_id=session_id)


def cleanup_sessions(max_idle_seconds: int = 3600) -> int:
    """Optional: remove sessions not touched recently. Returns number removed."""
    now = time.time()
    dead = [sid for sid, s in _SESSION_STORE.items() if (now - s.touched_at) > max_idle_seconds]
    for sid in dead:
        del _SESSION_STORE[sid]
    return len(dead)


# -----------------------
# Convenience helpers
# -----------------------

def get_state_value(session_id: str, key: str, default: Any = None, session=None) -> Any:
    sess = sessionize(session=session, session_id=session_id)
    return sess.state.get(key, default)


def set_state_value(session_id: str, key: str, value: Any, session=None) -> None:
    sess = sessionize(session=session, session_id=session_id)
    sess.state[key] = value


def del_state_value(session_id: str, key: str, session=None) -> bool:
    sess = sessionize(session=session, session_id=session_id)
    if key in sess.state:
        del sess.state[key]
        return True
    return False


def append_unique_list(session_id: str, key: str, items: List[Any], session=None) -> List[Any]:
    """
    Append items into a list at sess.state[key], ensuring uniqueness.
    Returns updated list.
    """
    sess = sessionize(session=session, session_id=session_id)
    cur = sess.state.get(key, [])
    if not isinstance(cur, list):
        cur = []
    seen = set()
    out = []
    for x in cur:
        hx = repr(x)
        if hx not in seen:
            seen.add(hx)
            out.append(x)
    for x in items or []:
        hx = repr(x)
        if hx not in seen:
            seen.add(hx)
            out.append(x)
    sess.state[key] = out
    return out


def touch_namespace(session_id: str, namespace: str, session=None) -> None:
    """
    Store a timestamp under a namespace marker: e.g. 'fridge:last_sync_ts'
    """
    sess = sessionize(session=session, session_id=session_id)
    sess.state[f"{namespace}:last_touch_ts"] = time.time()
