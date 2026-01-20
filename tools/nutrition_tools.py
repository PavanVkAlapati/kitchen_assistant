from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from state.session_store import sessionize


# ============================================================
# MOCK FACT DB (for testing)
# Per 100 grams (approximate)
# ============================================================

NUTRITION_DB_PER_100G: Dict[str, Dict[str, float]] = {
    "rice": {"kcal": 130, "protein_g": 2.7, "carbs_g": 28.0, "fat_g": 0.3},
    "lentils": {"kcal": 116, "protein_g": 9.0, "carbs_g": 20.0, "fat_g": 0.4},
    "beans": {"kcal": 127, "protein_g": 8.7, "carbs_g": 22.8, "fat_g": 0.5},
    "pasta": {"kcal": 131, "protein_g": 5.0, "carbs_g": 25.0, "fat_g": 1.1},
    "bread": {"kcal": 265, "protein_g": 9.0, "carbs_g": 49.0, "fat_g": 3.2},

    "chicken": {"kcal": 165, "protein_g": 31.0, "carbs_g": 0.0, "fat_g": 3.6},
    "eggs": {"kcal": 155, "protein_g": 13.0, "carbs_g": 1.1, "fat_g": 11.0},
    "tofu": {"kcal": 76, "protein_g": 8.0, "carbs_g": 1.9, "fat_g": 4.8},
    "paneer": {"kcal": 265, "protein_g": 18.0, "carbs_g": 1.2, "fat_g": 20.0},

    "olive oil": {"kcal": 884, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 100.0},
    "butter": {"kcal": 717, "protein_g": 0.9, "carbs_g": 0.1, "fat_g": 81.0},

    "onion": {"kcal": 40, "protein_g": 1.1, "carbs_g": 9.3, "fat_g": 0.1},
    "tomato": {"kcal": 18, "protein_g": 0.9, "carbs_g": 3.9, "fat_g": 0.2},
    "spinach": {"kcal": 23, "protein_g": 2.9, "carbs_g": 3.6, "fat_g": 0.4},

    "milk": {"kcal": 42, "protein_g": 3.4, "carbs_g": 5.0, "fat_g": 1.0},
    "cheese": {"kcal": 402, "protein_g": 25.0, "carbs_g": 1.3, "fat_g": 33.0},

    "salt": {"kcal": 0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0},
    "pepper": {"kcal": 251, "protein_g": 10.0, "carbs_g": 64.0, "fat_g": 3.3},
}

ALLERGEN_MAP: Dict[str, List[str]] = {
    "milk": ["dairy"],
    "cheese": ["dairy"],
    "paneer": ["dairy"],
    "butter": ["dairy"],
    "eggs": ["egg"],
    "bread": ["gluten"],
    "pasta": ["gluten"],
    "tofu": ["soy"],
}

DIET_FLAGS: Dict[str, Dict[str, bool]] = {
    "chicken": {"vegan": False, "vegetarian": False},
    "eggs": {"vegan": False, "vegetarian": True},
    "milk": {"vegan": False, "vegetarian": True},
    "cheese": {"vegan": False, "vegetarian": True},
    "paneer": {"vegan": False, "vegetarian": True},
    "butter": {"vegan": False, "vegetarian": True},

    "tofu": {"vegan": True, "vegetarian": True},
    "lentils": {"vegan": True, "vegetarian": True},
    "beans": {"vegan": True, "vegetarian": True},
    "olive oil": {"vegan": True, "vegetarian": True},
    "rice": {"vegan": True, "vegetarian": True},
}

GRAMS_PER_UNIT: Dict[str, float] = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "lb": 453.592,
    "lbs": 453.592,
    "oz": 28.3495,
    "cup": 200.0,
    "tbsp": 14.0,
    "tsp": 4.0,
    "piece": 50.0,
    "clove": 3.0,
}


@dataclass
class IngredientQty:
    name: str
    qty: float
    unit: str
    grams: float


def _normalize_ingredient_name(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


def _to_grams(qty: float, unit: str) -> float:
    u = (unit or "").strip().lower()
    if not u:
        return float(qty)
    if u in GRAMS_PER_UNIT:
        return float(qty) * GRAMS_PER_UNIT[u]
    return float(qty)  # unknown unit -> assume grams


def _hash_payload(obj: Any) -> str:
    raw = repr(obj).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ============================================================
# SESSION OPTIONS (optional)
# ============================================================

def set_nutrition_source(source: str = "local", session_id: str = "default", session=None) -> Dict[str, Any]:
    """
    source: 'local' now; later you can store 'tavily'
    """
    sess = sessionize(session=session, session_id=session_id)
    src = (source or "local").strip().lower()
    if src not in {"local", "tavily"}:
        src = "local"
    sess.state["nutrition_source"] = src
    return {"status": "success", "nutrition_source": src}


def get_nutrition_source(session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    return {"status": "success", "nutrition_source": sess.state.get("nutrition_source", "local")}


# ============================================================
# TOOL 1: parse structured ingredients
# ============================================================

def parse_ingredients_quantities(ingredients: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Accepts:
      [{"name":"rice","qty":200,"unit":"g"}, {"name":"olive oil","qty":1,"unit":"tbsp"}]
    Returns:
      parsed = [{"name":..., "qty":..., "unit":..., "grams":...}]
    """
    parsed: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for idx, item in enumerate(ingredients or []):
        name = _normalize_ingredient_name(str(item.get("name", "")))
        qty = _safe_float(item.get("qty", 0))
        unit = str(item.get("unit", "g")).strip().lower() or "g"

        if not name:
            errors.append({"index": str(idx), "error": "Missing ingredient name"})
            continue
        if qty <= 0:
            errors.append({"index": str(idx), "ingredient": name, "error": "qty must be > 0"})
            continue

        grams = _to_grams(qty, unit)
        parsed.append({"name": name, "qty": qty, "unit": unit, "grams": round(grams, 2)})

    return {"status": "success", "parsed": parsed, "errors": errors}


# ============================================================
# TOOL 2: compute nutrition summary (stateless)
# ============================================================

def compute_nutrition_summary(ingredients: List[Dict[str, Any]], servings: int = 1) -> Dict[str, Any]:
    servings = int(servings) if int(servings) > 0 else 1

    totals = {"kcal": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    unknown: List[str] = []

    for item in ingredients or []:
        name = _normalize_ingredient_name(str(item.get("name", "")))
        grams = _safe_float(item.get("grams", 0.0))

        if not name or grams <= 0:
            continue

        ref = NUTRITION_DB_PER_100G.get(name)
        if not ref:
            unknown.append(name)
            continue

        factor = grams / 100.0
        totals["kcal"] += ref["kcal"] * factor
        totals["protein_g"] += ref["protein_g"] * factor
        totals["carbs_g"] += ref["carbs_g"] * factor
        totals["fat_g"] += ref["fat_g"] * factor

    per_serving = {k: round(v / servings, 2) for k, v in totals.items()}
    totals_rounded = {k: round(v, 2) for k, v in totals.items()}

    return {
        "status": "success",
        "servings": servings,
        "totals": totals_rounded,
        "per_serving": per_serving,
        "unknown_ingredients": sorted(list(set(unknown))),
        "note": "Approximate values (mock DB). Replace with Tavily facts when hosted.",
    }


# ============================================================
# TOOL 3: detect allergens (stateless)
# ============================================================

def detect_allergens(ingredients: List[Dict[str, Any]]) -> Dict[str, Any]:
    found = set()
    per_item: List[Dict[str, Any]] = []

    for item in ingredients or []:
        name = _normalize_ingredient_name(str(item.get("name", "")))
        tags = ALLERGEN_MAP.get(name, [])
        if tags:
            for t in tags:
                found.add(t)
            per_item.append({"ingredient": name, "allergens": tags})

    return {"status": "success", "allergens_found": sorted(found), "details": per_item}


# ============================================================
# TOOL 4: dietary compliance (stateless)
# ============================================================

def check_dietary_compliance(ingredients: List[Dict[str, Any]], dietary: Optional[List[str]] = None) -> Dict[str, Any]:
    dietary = [d.strip().lower() for d in (dietary or []) if str(d).strip()]
    violations: List[Dict[str, Any]] = []

    def violates(name: str, rule: str) -> bool:
        flags = DIET_FLAGS.get(name)
        if not flags:
            return False  # unknown -> can't guarantee, but don't block
        if rule == "vegan":
            return flags.get("vegan") is False
        if rule == "vegetarian":
            return flags.get("vegetarian") is False
        return False

    for item in ingredients or []:
        name = _normalize_ingredient_name(str(item.get("name", "")))
        if not name:
            continue
        for rule in dietary:
            if violates(name, rule):
                violations.append({"ingredient": name, "rule": rule})

    return {"status": "success", "dietary": dietary, "compliant": len(violations) == 0, "violations": violations}


# ============================================================
# TOOL 5: diet profile (stateful)
# ============================================================

def set_user_diet_profile(
    dietary: Optional[List[str]] = None,
    allergies: Optional[List[str]] = None,
    session_id: str = "default",
    session=None,
) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)

    dietary_norm = sorted({d.strip().lower() for d in (dietary or []) if str(d).strip()})
    allergies_norm = sorted({a.strip().lower() for a in (allergies or []) if str(a).strip()})

    sess.state["diet_profile"] = {"dietary": dietary_norm, "allergies": allergies_norm}
    return {"status": "success", "diet_profile": sess.state["diet_profile"]}


def get_user_diet_profile(session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    return {"status": "success", "diet_profile": sess.state.get("diet_profile", {"dietary": [], "allergies": []})}


# ============================================================
# TOOL 6: health warnings (stateless)
# ============================================================

def health_warnings(
    nutrition_summary: Dict[str, Any],
    allergens_found: List[str],
    user_allergies: Optional[List[str]] = None,
) -> Dict[str, Any]:
    warnings: List[str] = []

    totals = nutrition_summary.get("totals", {}) or {}
    kcal = _safe_float(totals.get("kcal", 0.0))
    fat = _safe_float(totals.get("fat_g", 0.0))

    if kcal >= 900:
        warnings.append("High calorie meal (>= 900 kcal). Consider reducing oil/portion size.")
    if fat >= 50:
        warnings.append("High fat content (>= 50g). Oil/dairy may be heavy.")

    user_allergies = [a.strip().lower() for a in (user_allergies or []) if str(a).strip()]
    overlap = sorted(set(allergens_found) & set(user_allergies))
    if overlap:
        warnings.append(f"Allergen risk: contains {', '.join(overlap)}.")

    return {"status": "success", "warnings": warnings}


# ============================================================
# TOOL 7 (recommended): full analysis wrapper + optional session cache
# ============================================================

def analyze_nutrition(
    ingredients: List[Dict[str, Any]],
    servings: int = 1,
    dietary: Optional[List[str]] = None,
    session_id: str = "default",
    session=None,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    End-to-end nutrition analysis:
    - parse -> summary -> allergens -> diet compliance -> warnings
    - optionally uses session diet profile + session cache
    """
    sess = sessionize(session=session, session_id=session_id)

    # Merge user profile dietary/allergies (if present)
    profile = sess.state.get("diet_profile", {"dietary": [], "allergies": []})
    prof_dietary = profile.get("dietary", []) or []
    prof_allergies = profile.get("allergies", []) or []

    merged_dietary = sorted({*(dietary or []), *prof_dietary})

    cache_key = None
    if use_cache:
        cache_key = _hash_payload({"ingredients": ingredients, "servings": servings, "dietary": merged_dietary, "profile": profile})
        if sess.state.get("nutrition:last_key") == cache_key and sess.state.get("nutrition:last_result") is not None:
            out = dict(sess.state["nutrition:last_result"])
            out["cached"] = True
            return out

    parsed = parse_ingredients_quantities(ingredients)
    parsed_list = parsed.get("parsed", [])

    summary = compute_nutrition_summary(parsed_list, servings=servings)
    allergens = detect_allergens(parsed_list)
    compliance = check_dietary_compliance(parsed_list, dietary=merged_dietary)
    warns = health_warnings(
        nutrition_summary=summary,
        allergens_found=allergens.get("allergens_found", []),
        user_allergies=prof_allergies,
    )

    result = {
        "status": "success",
        "nutrition_source": sess.state.get("nutrition_source", "local"),
        "parsed": parsed_list,
        "parse_errors": parsed.get("errors", []),
        "nutrition_summary": summary,
        "allergens": allergens,
        "dietary_compliance": compliance,
        "warnings": warns,
        "cached": False,
    }

    if use_cache and cache_key:
        sess.state["nutrition:last_key"] = cache_key
        sess.state["nutrition:last_result"] = result

    return result
