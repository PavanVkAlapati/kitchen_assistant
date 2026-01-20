from __future__ import annotations

from typing import Any, Dict, List, Optional

# Mock store data
MARKETS = {
    "spicehub": {
        "store_name": "SpiceHub Market",
        "distance_miles": 6.2,
        "inventory": {
            "lentils": {"price": 2.29, "unit": "lb"},
            "rice": {"price": 1.49, "unit": "lb"},
        },
    },
    "valuegrocer": {
        "store_name": "ValueGrocer",
        "distance_miles": 3.4,
        "inventory": {
            "lentils": {"price": 2.49, "unit": "lb"},
            "olive oil": {"price": 7.49, "unit": "bottle"},
            "paneer": {"price": 4.99, "unit": "pack"},
            "beans": {"price": 1.99, "unit": "lb"},
        },
    },
}

def get_market_prices(ingredients: List[str], city: str = "worcester_ma") -> Dict[str, Any]:
    req = [i.strip().lower() for i in ingredients if i and str(i).strip()]
    out = []
    for store_id, s in MARKETS.items():
        inv = s["inventory"]
        items = []
        for ing in req:
            rec = inv.get(ing)
            if rec:
                items.append({"ingredient": ing, "in_stock": True, **rec})
            else:
                items.append({"ingredient": ing, "in_stock": False, "price": 0.0, "unit": ""})
        out.append({
            "store_id": store_id,
            "store_name": s["store_name"],
            "distance_miles": s["distance_miles"],
            "items": items,
        })
    return {"status": "success", "city": city, "stores": out}

def recommend_purchase_plan(
    ingredients: List[str],
    city: str = "worcester_ma",
    strategy: str = "cheapest_split",
) -> Dict[str, Any]:
    req = [i.strip().lower() for i in ingredients if i and str(i).strip()]

    def plan_for_store(store_id: str) -> Dict[str, Any]:
        s = MARKETS[store_id]
        inv = s["inventory"]
        items = []
        for ing in req:
            rec = inv.get(ing)
            if rec:
                items.append({"ingredient": ing, "in_stock": True, "price": float(rec["price"]), "unit": rec.get("unit", "")})
            else:
                items.append({"ingredient": ing, "in_stock": False, "price": 0.0, "unit": "", "reason": "not_listed"})
        estimated_total = sum(i["price"] for i in items if i["in_stock"])
        available_count = sum(1 for i in items if i["in_stock"])
        return {
            "store_id": store_id,
            "store_name": s["store_name"],
            "distance_miles": s["distance_miles"],
            "available_count": available_count,
            "requested_count": len(req),
            "estimated_total": round(estimated_total, 2),
            "items": items,
        }

    store_ids = list(MARKETS.keys())
    details = [plan_for_store(sid) for sid in store_ids]

    if strategy == "single_store":
        best = max(details, key=lambda d: (d["available_count"], -d["estimated_total"]))
        return {
            "status": "success",
            "strategy": strategy,
            "recommended_stores": [{"store_id": best["store_id"], "store_name": best["store_name"]}],
            "details": [best],
        }

    # cheapest_split: pick cheapest store per ingredient among those in stock
    chosen = {}
    for ing in req:
        candidates = []
        for sid in store_ids:
            inv = MARKETS[sid]["inventory"]
            if ing in inv:
                candidates.append((sid, float(inv[ing]["price"])))
        if candidates:
            sid, price = min(candidates, key=lambda x: x[1])
            chosen.setdefault(sid, []).append(ing)

    breakdown = []
    total = 0.0
    for sid, ings in chosen.items():
        s = MARKETS[sid]
        inv = s["inventory"]
        items = [{"ingredient": ing, "price": float(inv[ing]["price"]), "unit": inv[ing].get("unit", ""), "in_stock": True} for ing in ings]
        sub = sum(i["price"] for i in items)
        total += sub
        breakdown.append({
            "store_id": sid,
            "store_name": s["store_name"],
            "distance_miles": s["distance_miles"],
            "items": items,
            "estimated_total": round(sub, 2),
        })

    return {
        "status": "success",
        "strategy": strategy,
        "recommended_stores": [{"store_id": b["store_id"], "store_name": b["store_name"]} for b in breakdown],
        "estimated_total": round(total, 2),
        "details": details,
        "breakdown": breakdown,
    }
