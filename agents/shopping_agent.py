import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from tools.shopping_tools import get_market_prices, recommend_purchase_plan
from tools.state_tools import get_selected_recipe, compute_missing_ingredients, update_pantry

load_dotenv()

shopping_agent = Agent(
    name="ShoppingAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Plans where to buy missing ingredients and updates pantry.",
    instruction=(
        "You are ShoppingAgent.\n"
        "Goal: help user buy missing ingredients.\n"
        "Use get_selected_recipe + compute_missing_ingredients + recommend_purchase_plan.\n"
        "Ask 1–2 clarifying questions only if needed (city, strategy).\n"
        "Do not output raw JSON.\n"
    ),
    tools=[
        get_selected_recipe,
        compute_missing_ingredients,
        update_pantry,
        get_market_prices,
        recommend_purchase_plan,
    ],
)

agent = shopping_agent
