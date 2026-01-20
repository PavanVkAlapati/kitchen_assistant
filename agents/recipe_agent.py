import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from tools.recipe_tools import (
    extract_ingredients_from_text,
    extract_preferences_from_text,
    search_recipes,
    rank_recipes,
    generate_recommendation,
)
from tools.state_tools import select_recipe

load_dotenv()

recipe_agent = Agent(
    name="RecipeAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Finds recipes based on ingredients + preferences and lets the user select one.",
    instruction=(
        "You are RecipeAgent.\n"
        "Use tools to extract ingredients/preferences, search recipes, rank them, and recommend top results.\n"
        "If user picks a recipe, call select_recipe.\n"
        "Do not dump raw JSON; summarize cleanly.\n"
        "Few-shot examples:\n"
        "- User: 'I have chicken and rice, want something under 30 min' -> extract -> search -> rank -> recommend.\n"
        "- User: 'I'll pick the first one' -> select_recipe.\n"
    ),
    tools=[
        extract_ingredients_from_text,
        extract_preferences_from_text,
        search_recipes,
        rank_recipes,
        generate_recommendation,
        select_recipe,
    ],
)

agent = recipe_agent
