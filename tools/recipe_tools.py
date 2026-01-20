from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

import pandas as pd
from dotenv import load_dotenv

from state.session_store import sessionize
load_dotenv()

CSV_PATH = os.getenv("RECIPE_CSV_PATH", "recipes_db.csv")

def _split_csv_list(cell: Any) -> List[str]:
    if cell is None or (isinstance(cell, float) and pd.isna(cell)):
        return []
    return [x.strip().lower() for x in str(cell).split(",") if x.strip()]

def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"[\s\-]+", "_", regex=True)
    )

    aliases = {
        "cook_time": "cooking_time",
        "time": "cooking_time",
        "diet": "dietary",
        "diet_type": "dietary",
        "ingredient": "ingredients",
        "ingredient_list": "ingredients",
        "recipe": "recipe_name",
        "name": "recipe_name",
        "title": "recipe_name",
        "steps": "instructions",
        "method": "instructions",
    }
    rename_map = {c: aliases[c] for c in df.columns if c in aliases}
    if rename_map:
        df = df.rename(columns=rename_map)
    return df

def _ensure_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = _normalize_columns(df)

    required = {"ingredients", "dietary", "cuisine", "cooking_time"}
    missing = sorted([c for c in required if c not in df.columns])
    if missing:
        raise KeyError(
            f"CSV missing columns: {missing}. Found: {list(df.columns)}. "
            "Fix CSV headers or extend aliases in _normalize_columns()."
        )

    if "cuisine_norm" not in df.columns:
        df["cuisine_norm"] = df["cuisine"].astype(str).str.strip().str.lower()

    if "ingredients_list" not in df.columns:
        df["ingredients_list"] = df["ingredients"].apply(_split_csv_list)

    if "dietary_list" not in df.columns:
        df["dietary_list"] = df["dietary"].apply(_split_csv_list)

    def _to_minutes(x: Any) -> int:
        if x is None or (isinstance(x, float) and pd.isna(x)):
            return 0
        s = str(x).strip().lower()
        m = re.search(r"(\d+)", s)
        return int(m.group(1)) if m else 0

    df["cooking_time"] = df["cooking_time"].apply(_to_minutes).astype(int)
    return df

def load_recipes_db() -> pd.DataFrame:
    tried: List[str] = []
    paths_to_try: List[str] = [CSV_PATH]

    here = os.path.dirname(__file__)
    paths_to_try.append(os.path.join(here, CSV_PATH))
    paths_to_try.append(os.path.join(here, "recipes_mock_100.csv"))

    last_exc: Optional[Exception] = None
    for p in paths_to_try:
        tried.append(p)
        try:
            df = pd.read_csv(p)
            return _ensure_derived_columns(df)
        except FileNotFoundError as e:
            last_exc = e
            continue

    raise FileNotFoundError(f"Could not find recipes CSV. Tried: {tried}") from last_exc

def extract_ingredients_from_text(user_text: str, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    cache = sess.state.setdefault("recipe_cache", {})

    if cache.get("last_ing_text") == user_text and cache.get("ingredients") is not None:
        return {"status": "success", "ingredients": cache["ingredients"], "cached": True}

    df = load_recipes_db()
    tokens = re.findall(r"[a-zA-Z-]+", user_text.lower())

    universe = set(i for row in df["ingredients_list"] for i in row)
    ingredients = [t for t in tokens if t in universe]
    ingredients = list(dict.fromkeys(ingredients))

    cache["last_ing_text"] = user_text
    cache["ingredients"] = ingredients
    return {"status": "success", "ingredients": ingredients, "cached": False}

def extract_preferences_from_text(user_text: str, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    cache = sess.state.setdefault("recipe_cache", {})

    if cache.get("last_pref_text") == user_text and cache.get("preferences") is not None:
        out = dict(cache["preferences"])
        out["cached"] = True
        return out

    df = load_recipes_db()
    txt = user_text.lower()

    dietary = [d for d in ["vegan", "vegetarian", "gluten-free"] if d in txt]

    max_time = None
    m = re.search(r"(\d+)\s*(min|minute|minutes)", txt)
    if m:
        max_time = int(m.group(1))

    cuisine = None
    for c in df["cuisine_norm"].unique():
        if c and re.search(rf"\b{re.escape(str(c))}\b", txt):
            cuisine = str(c)
            break

    prefs = {"status": "success", "dietary": dietary, "max_time": max_time, "cuisine": cuisine}
    cache["last_pref_text"] = user_text
    cache["preferences"] = prefs
    prefs["cached"] = False
    return prefs

def search_recipes(
    ingredients: List[str],
    dietary: Optional[List[str]] = None,
    max_time: Optional[int] = None,
    cuisine: Optional[str] = None,
    top_k: int = 10,
    session_id: str = "default",
    session=None,
) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    cache = sess.state.setdefault("recipe_cache", {})

    dietary = dietary or []
    key = {
        "ingredients": sorted([i.strip().lower() for i in ingredients if i and str(i).strip()]),
        "dietary": sorted([d.strip().lower() for d in dietary if d and str(d).strip()]),
        "max_time": int(max_time) if max_time is not None else None,
        "cuisine": (cuisine.strip().lower() if cuisine else None),
        "top_k": int(top_k),
    }
    if cache.get("last_search_key") == key and cache.get("search_result") is not None:
        out = dict(cache["search_result"])
        out["cached"] = True
        return out

    df = load_recipes_db()

    ing_set = set(i.strip().lower() for i in ingredients if i and str(i).strip())
    dietary_set = set(d.strip().lower() for d in dietary if d and str(d).strip())
    cuisine_norm = cuisine.strip().lower() if cuisine else None

    if cuisine_norm:
        df = df[df["cuisine_norm"] == cuisine_norm]

    if max_time is not None:
        df = df[df["cooking_time"] <= int(max_time)]

    if dietary_set:
        df = df[df["dietary_list"].apply(lambda tags: dietary_set.issubset(set(tags)))]

    df = df.copy()
    df["match_score"] = df["ingredients_list"].apply(lambda r: len(set(r) & ing_set))
    df = df[df["match_score"] > 0]

    df = df.sort_values(["match_score", "cooking_time"], ascending=[False, True]).head(top_k)

    name_col = "recipe_name" if "recipe_name" in df.columns else ("name" if "name" in df.columns else None)
    if not name_col:
        raise KeyError(f"Need recipe name column ('recipe_name' or 'name'). Found: {list(df.columns)}")

    candidates = df[[name_col, "cuisine_norm", "cooking_time", "dietary_list", "ingredients_list", "match_score"]] \
        .rename(columns={name_col: "name"}) \
        .to_dict("records")

    result = {"status": "success", "candidates": candidates}
    cache["last_search_key"] = key
    cache["search_result"] = result

    out = dict(result)
    out["cached"] = False
    return out

def rank_recipes(search_result: Dict[str, Any], top_n: int = 3, session_id: str = "default", session=None) -> Dict[str, Any]:
    sess = sessionize(session=session, session_id=session_id)
    cache = sess.state.setdefault("recipe_cache", {})

    candidates = search_result.get("candidates", [])
    key = {
        "top_n": int(top_n),
        "sig": [(c.get("name"), c.get("match_score"), c.get("cooking_time")) for c in candidates],
    }
    if cache.get("last_rank_key") == key and cache.get("rank_result") is not None:
        out = dict(cache["rank_result"])
        out["cached"] = True
        return out

    ranked = sorted(candidates, key=lambda r: (-r.get("match_score", 0), r.get("cooking_time", 10**9)))
    result = {"status": "success", "top": ranked[:top_n]}

    cache["last_rank_key"] = key
    cache["rank_result"] = result

    out = dict(result)
    out["cached"] = False
    return out

def generate_recommendation(ranked_result: Dict[str, Any], extracted: Dict[str, Any]) -> Dict[str, Any]:
    top = ranked_result.get("top", [])
    user_ings = set(extracted.get("ingredients", []))

    if not top:
        return {
            "status": "no_matches",
            "intent": "recipe_recommendation",
            "data": {"count": 0, "recipes": []},
            "message": "No recipes matched your ingredients or preferences.",
        }

    recipes = []
    for r in top:
        ingredients = r.get("ingredients_list", [])
        matched = [i for i in ingredients if i in user_ings]
        recipes.append({
            "name": r.get("name"),
            "cuisine": r.get("cuisine_norm"),
            "cooking_time_min": r.get("cooking_time"),
            "match_score": r.get("match_score", 0),
            "matched_ingredients": matched,
            "ingredients": ingredients,
        })

    return {
        "status": "success",
        "intent": "recipe_recommendation",
        "data": {"count": len(recipes), "recipes": recipes},
        "message": "Top recipe recommendations generated successfully.",
    }
