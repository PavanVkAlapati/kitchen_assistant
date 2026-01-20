from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import time

from state.session_store import sessionize, set_state_value, get_state_value, touch_namespace

# Uses your existing shopping tool (you already have this in your project)
from tools.shopping_tools import recommend_purchase_plan

# Uses your recipe search pipeline (you already have these in your project)
from tools.recipe_tools import (
    search_recipes,
    rank_recipes,
)

# -----------------------------
# Session keys (namespaced)
# -----------------------------
FRIDGE_INVENTORY_KEY = "fridge:inventory"      # list[str]
FRIDGE_LEFTOVERS_KEY = "fridge:leftovers"      # list[str]
MEAL_PLAN_KEY = "mealplan:last"                # dict


def _norm_list(xs: Optional[List[Any]]) -> List[str]:
    out = []
    for x in xs or []:
        s = str(x).strip().lower()
        if s:
            out.append(s)
    # unique preserve order
    seen = set()
    uniq = []
    for s in out:
        if s not in seen:
            seen.add(s)
            uniq.append(s)
    return uniq


# -----------------------------
# Stateful setters/getters
# -----------------------------
def set_fridge_inventory(
    inventory: List[str],
    leftovers: Optional[List[str]] = None,
    session_id: str = "default",
    session=None,
) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    inv = _norm_list(inventory)
    lo = _norm_list(leftovers)
    sess.state[FRIDGE_INVENTORY_KEY] = inv
    sess.state[FRIDGE_LEFTOVERS_KEY] = lo
    touch_namespace(session_id, "fridge", session=session)
    return {"status": "success", "inventory": inv, "leftovers": lo}


def get_fridge_state(session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    inv = _norm_list(sess.state.get(FRIDGE_INVENTORY_KEY, []))
    lo = _norm_list(sess.state.get(FRIDGE_LEFTOVERS_KEY, []))
    return {"status": "success", "inventory": inv, "leftovers": lo}


# -----------------------------
# Planning core
# -----------------------------
def _score_recipe(candidate: Dict[str, Any], available: set, carry_over: set) -> Tuple[int, int, int]:
    """
    Higher is better.
    Score tuple:
      (reuse_score, -missing_count, -cooking_time)
    reuse_score gives extra weight to leftovers/carry_over ingredients.
    """
    ings = set(candidate.get("ingredients_list", []) or [])
    missing = len([i for i in ings if i not in available])
    reuse = len([i for i in ings if i in carry_over])  # leftovers bias
    cook = int(candidate.get("cooking_time", 10**9) or 10**9)
    return (reuse, -missing, -cook)


def _pick_recipe_for_day(
    candidates: List[Dict[str, Any]],
    used_names: set,
    available: set,
    carry_over: set,
) -> Optional[Dict[str, Any]]:
    # filter unused if possible
    unused = [c for c in candidates if c.get("name") and c.get("name") not in used_names]
    pool = unused if unused else candidates
    if not pool:
        return None
    pool_sorted = sorted(pool, key=lambda c: _score_recipe(c, available, carry_over), reverse=True)
    return pool_sorted[0]


def build_meal_plan(
    days: int = 7,
    dietary: Optional[List[str]] = None,
    cuisine: Optional[str] = None,
    max_time: Optional[int] = None,
    top_k_candidates: int = 25,
    session_id: str = "default",
    session=None,
) -> Dict[str, Any]:
    """
    Creates a plan that:
    - reuses leftovers/inventory
    - minimizes missing ingredients (proxy for cost)
    - keeps meal variety by avoiding repeats when possible

    Output:
      meal_calendar: list[ {day, recipe, cooking_time_min, missing_ingredients, uses_leftovers} ]
      consolidated_shopping_list: list[str] (unique)
      purchase_plan: recommend_purchase_plan(...) output (optional)
    """
    sess = sessionize(session=session, session_id=session_id)

    days = int(days)
    if days not in {3, 7, 30}:
        # allow arbitrary but keep sane
        days = max(1, min(days, 30))

    fridge = _norm_list(sess.state.get(FRIDGE_INVENTORY_KEY, []))
    leftovers = _norm_list(sess.state.get(FRIDGE_LEFTOVERS_KEY, []))

    # available ingredients = inventory + leftovers
    available = set(fridge) | set(leftovers)

    # If nothing in fridge, we still try, but quality will be poor
    seed_ings = list(available)[:25] if available else []

    # Get recipe candidates based on what the user already has (reduces shopping)
    sr = search_recipes(
        ingredients=seed_ings,
        dietary=_norm_list(dietary),
        max_time=max_time,
        cuisine=cuisine,
        top_k=int(top_k_candidates),
        session_id=session_id,
        session=sess,
    )
    rk = rank_recipes(sr, top_n=min(10, int(top_k_candidates)), session_id=session_id, session=sess)
    ranked_top = rk.get("top", []) or []
    # Also include broader candidates for more variety
    broader = (sr.get("candidates", []) or [])
    candidates = broader if broader else ranked_top

    meal_calendar: List[Dict[str, Any]] = []
    used_names = set()
    consolidated_missing = set()

    carry_over = set(leftovers)  # bias recipes to use leftovers first

    for d in range(1, days + 1):
        choice = _pick_recipe_for_day(candidates, used_names, available, carry_over)
        if not choice:
            meal_calendar.append({
                "day": d,
                "recipe": None,
                "note": "No candidate recipes available. Add more items to fridge inventory or expand recipe DB.",
            })
            continue

        name = choice.get("name")
        used_names.add(name)

        ings = _norm_list(choice.get("ingredients_list", []))
        missing = [i for i in ings if i not in available]
        for m in missing:
            consolidated_missing.add(m)

        uses_leftovers = len([i for i in ings if i in carry_over]) > 0

        meal_calendar.append({
            "day": d,
            "recipe": name,
            "cuisine": choice.get("cuisine_norm"),
            "cooking_time_min": choice.get("cooking_time"),
            "match_score": choice.get("match_score", 0),
            "uses_leftovers": uses_leftovers,
            "missing_ingredients": missing,
        })

        # Simple leftover handling:
        # after day 1-2, leftover priority reduces (assume they get consumed)
        if d <= 2 and uses_leftovers:
            # assume leftovers partly consumed
            carry_over = set()

    consolidated_list = sorted(consolidated_missing)

    # Estimate shopping plan / cost (ShoppingAgent tool)
    purchase_plan = None
    if consolidated_list:
        purchase_plan = recommend_purchase_plan(
            ingredients=consolidated_list,
            city=str(sess.state.get("user:city", "worcester_ma")),
            strategy=str(sess.state.get("shopping:strategy", "cheapest_split")),
        )

    plan = {
        "status": "success",
        "days": days,
        "fridge_inventory": sorted(list(available)),
        "meal_calendar": meal_calendar,
        "consolidated_shopping_list": consolidated_list,
        "purchase_plan": purchase_plan,
        "generated_at": time.time(),
    }

    sess.state[MEAL_PLAN_KEY] = plan
    touch_namespace(session_id, "mealplan", session=sess)

    return plan


def get_last_meal_plan(session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    plan = sess.state.get(MEAL_PLAN_KEY)
    if not plan:
        return {"status": "error", "message": "No saved meal plan in session."}
    return {"status": "success", "meal_plan": plan}


# Convenience wrappers required by your request
def plan_3_day(session_id: str = "default", session=None, dietary: Optional[List[str]] = None) -> Dict[str, Any]:
    return build_meal_plan(days=3, dietary=dietary, session_id=session_id, session=session)

def plan_7_day(session_id: str = "default", session=None, dietary: Optional[List[str]] = None) -> Dict[str, Any]:
    return build_meal_plan(days=7, dietary=dietary, session_id=session_id, session=session)

def plan_30_day(session_id: str = "default", session=None, dietary: Optional[List[str]] = None) -> Dict[str, Any]:
    return build_meal_plan(days=30, dietary=dietary, session_id=session_id, session=session)
