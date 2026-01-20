import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from agents.recipe_agent import recipe_agent
#from agents.shopping_agent import shopping_agent
#from agents.wallet_agent import wallet_pay_agent
from agents.checkout_flow import agent as checkout_flow_agent
from agents.remote_agents import fridge_agent
from agents.remote_agents import waste_agent
from agents.nutrition_agent import agent as nutrition_agent
from agents.meal_planning_agent import agent as meal_planning_agent
load_dotenv()

from google.adk.a2a.utils.agent_to_a2a import to_a2a

#fridgeagent = fridge_agent()
wasteagent = waste_agent()


root_agent = Agent(
    name="RootAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Orchestrator: routes user requests to RecipeAgent, ShoppingAgent, WalletPayAgent, or CheckoutFlow.",
    instruction=(
        "You are RootAgent (router).\n"
        "whenever you are calling an agent mention the agent name in the response"
        "if any agent failed to get established skip that tell the user that there is an issue with the connection"
        "Decide which sub-agent should handle the user:\n"
        "- Recipe queries -> RecipeAgent\n"
        "- Shop/markets -> checkout_Flow_agent\n"
        "-balance/wallet -> checkout_Flow_agent\n"
        "-Checkout (buy+pay) -> checkout_Flow_agent\n"
        "- Nutrition analysis -> NutritionAgent\n"
        #"- Fridge inventory/help -> Fridgeagent\n"
        "- Meal planning -> MealPlanningAgent\n\n"
        "- waste management -> wasteagent\n"
        "Delegate; do not call tools yourself.\n"
        "Keep responses short and action-focused.\n"
    ),
    sub_agents=[
        recipe_agent,
        checkout_flow_agent,
        #fridgeagent,
        meal_planning_agent,
        nutrition_agent,
        wasteagent,
    ],
)

agent = root_agent