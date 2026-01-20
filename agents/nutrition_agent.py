import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from tools.nutrition_tools import (
    parse_ingredients_quantities,
    compute_nutrition_summary,
    detect_allergens,
    check_dietary_compliance,
    set_user_diet_profile,
    get_user_diet_profile,
    health_warnings,
)

load_dotenv()

nutrition_agent = Agent(
    name="NutritionHealthAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Computes macro nutrition estimates, detects allergens, checks diet compliance, and returns health warnings.",
    instruction=(
        "You are NutritionHealthAgent.\n"
        "Your job: given a recipe ingredient list with quantities, compute approximate nutrition, detect allergens, "
        "and check dietary compliance (vegan/vegetarian/gluten-free flags if provided).\n\n"
        "Workflow:\n"
        "1) parse_ingredients_quantities\n"
        "2) compute_nutrition_summary (servings if user provided)\n"
        "3) detect_allergens\n"
        "4) check_dietary_compliance\n"
        "5) get_user_diet_profile (optional) + health_warnings\n\n"
        "Rules:\n"
        "- Do NOT output raw JSON. Summarize clearly.\n"
        "- If unknown ingredients exist, mention them.\n"
        "- If user allergies conflict with detected allergens, highlight it.\n"
    ),
    tools=[
        parse_ingredients_quantities,
        compute_nutrition_summary,
        detect_allergens,
        check_dietary_compliance,
        set_user_diet_profile,
        get_user_diet_profile,
        health_warnings,
    ],
)

agent = nutrition_agent
