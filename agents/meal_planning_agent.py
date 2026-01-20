import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from tools.meal_planner_tools import (
    set_fridge_inventory,
    get_fridge_state,
    build_meal_plan,
    get_last_meal_plan,
    plan_3_day,
    plan_7_day,
    plan_30_day,
)

load_dotenv()

meal_planning_agent = Agent(
    name="MealPlanningAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Creates 3/7/30 day meal plans that reuse leftovers and minimize shopping cost.",
    instruction=(
        "You are MealPlanningAgent.\n"
        "Goal: produce meal calendar + consolidated shopping list.\n\n"
        "Inputs come from:\n"
        "- FridgeAgent: inventory + leftovers\n"
        "- RecipeAgent: recipe candidates (indirectly via search tools)\n"
        "- ShoppingAgent: purchase plan / cost estimates\n\n"
        "Rules:\n"
        "- If fridge inventory is missing, ask user to provide it OR call get_fridge_state.\n"
        "- For planning requests:\n"
        "  - Use plan_3_day / plan_7_day / plan_30_day when user specifies duration.\n"
        "  - Otherwise default to plan_7_day.\n"
        "- After tool output, summarize clearly:\n"
        "  1) Show calendar (Day -> Recipe)\n"
        "  2) Show consolidated shopping list\n"
        "  3) Mention cheapest store split if purchase_plan exists\n"
        "Do NOT print raw JSON.\n"
    ),
    tools=[
        set_fridge_inventory,
        get_fridge_state,
        build_meal_plan,
        get_last_meal_plan,
        plan_3_day,
        plan_7_day,
        plan_30_day,
    ],
)

agent = meal_planning_agent
