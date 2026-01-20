from mcp.server.fastmcp import FastMCP

from tools.recipe_tools import extract_ingredients_from_text, extract_preferences_from_text, search_recipes, rank_recipes, generate_recommendation
from tools.shopping_tools import recommend_purchase_plan
from tools.wallet_tools import wallet_get_balance, wallet_quote_purchase, wallet_authorize_purchase, wallet_capture_purchase, wallet_get_ledger

mcp = FastMCP("VK Agents MCP", json_response=True)

@mcp.tool()
def recipe_recommend(user_text: str, session_id: str = "default"):
    ing = extract_ingredients_from_text(user_text, session_id=session_id)
    pref = extract_preferences_from_text(user_text, session_id=session_id)
    sr = search_recipes(
        ingredients=ing.get("ingredients", []),
        dietary=pref.get("dietary", []),
        max_time=pref.get("max_time"),
        cuisine=pref.get("cuisine"),
        session_id=session_id,
    )
    rk = rank_recipes(sr, top_n=3, session_id=session_id)
    return generate_recommendation(rk, ing)

@mcp.tool()
def shopping_plan(ingredients: list[str], city: str = "worcester_ma", strategy: str = "cheapest_split"):
    return recommend_purchase_plan(ingredients=ingredients, city=city, strategy=strategy)

@mcp.tool()
def wallet_charge(total_amount: float, merchant: str, session_id: str = "default"):
    _ = wallet_get_balance(session_id=session_id)
    _ = wallet_quote_purchase(total_amount=total_amount, merchant=merchant, session_id=session_id)
    au = wallet_authorize_purchase(total_amount=total_amount, merchant=merchant, session_id=session_id)
    if au.get("status") != "approved":
        return au
    cap = wallet_capture_purchase(auth_id=au["auth_id"], session_id=session_id)
    led = wallet_get_ledger(last_n=10, session_id=session_id)
    return {"capture": cap, "ledger": led}

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
