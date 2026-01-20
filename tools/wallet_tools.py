from __future__ import annotations

import uuid
from typing import Any, Dict

from state.session_store import sessionize

def _wallet_init(sess) -> None:
    sess.state.setdefault("wallet", {"balance": 50.00, "currency": "USD"})
    sess.state.setdefault("wallet_ledger", [])
    sess.state.setdefault("wallet_auths", {})  # auth_id -> {"amount":..., "merchant":...}

def wallet_get_balance(session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    _wallet_init(sess)
    return {"status": "success", "balance": sess.state["wallet"]["balance"], "currency": sess.state["wallet"]["currency"]}

def wallet_quote_purchase(total_amount: float, merchant: str, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    _wallet_init(sess)
    total = float(total_amount)
    return {"status": "success", "total": round(total, 2), "merchant": merchant, "currency": sess.state["wallet"]["currency"]}

def wallet_authorize_purchase(total_amount: float, merchant: str, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    _wallet_init(sess)

    total = float(total_amount)
    if total <= 0:
        return {"status": "error", "message": "total_amount must be > 0."}

    balance = float(sess.state["wallet"]["balance"])
    if balance < total:
        return {"status": "declined", "reason": "insufficient_funds", "total": round(total, 2), "balance": round(balance, 2)}

    auth_id = str(uuid.uuid4())
    sess.state["wallet_auths"][auth_id] = {"amount": round(total, 2), "merchant": merchant}
    return {"status": "approved", "auth_id": auth_id, "total": round(total, 2), "merchant": merchant}

def wallet_capture_purchase(auth_id: str, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    _wallet_init(sess)

    auths = sess.state.get("wallet_auths", {})
    if auth_id not in auths:
        return {"status": "error", "message": "Invalid or expired auth_id"}

    auth = auths[auth_id]
    total = float(auth["amount"])
    merchant = auth["merchant"]

    balance = float(sess.state["wallet"]["balance"])
    if balance < total:
        return {"status": "declined", "reason": "insufficient_funds", "total": round(total, 2), "balance": round(balance, 2)}

    sess.state["wallet"]["balance"] = round(balance - total, 2)
    sess.state["wallet_ledger"].append({"type": "debit", "amount": round(total, 2), "merchant": merchant, "auth_id": auth_id})

    del auths[auth_id]

    return {"status": "success", "captured": round(total, 2), "merchant": merchant, "balance": sess.state["wallet"]["balance"]}

def wallet_get_ledger(last_n: int = 10, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    _wallet_init(sess)

    try:
        n = int(last_n)
    except Exception:
        n = 10
    n = max(1, min(n, 100))

    tx = sess.state.get("wallet_ledger", [])
    return {"status": "success", "count": min(len(tx), n), "transactions": tx[-n:]}
