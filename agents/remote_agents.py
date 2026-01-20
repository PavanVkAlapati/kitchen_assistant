import os
from google.adk.agents.remote_a2a_agent import AGENT_CARD_WELL_KNOWN_PATH
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from dotenv import load_dotenv
load_dotenv()

BASE_FRIDGE = os.getenv("FRIDGE_AGENT")
BASE_TAVILY = os.getenv("TAVILY_AGENT")
BASE_WASTE = os.getenv("WASTE_AGENT")
BASE_RECIPE_SUB = os.getenv("RECIPE_SUB")
BASE_INSTRUCT = os.getenv("INSTRUCT_AGENT")
BASE_SAFETY = os.getenv("SAFETY_AGENT")
BASE_BUDGET_AGENT = os.getenv("BUDGET_AGENT")

def fridge_agent(): 
    return RemoteA2aAgent(
        name="fridge_agent",
        description=(
            "Helpful assistant that can track inventory in fridge variable with items, expiry dates and help other bots with waste management and recipes."
        ),
        agent_card=f"{BASE_FRIDGE}/{AGENT_CARD_WELL_KNOWN_PATH}",
    )

def tavily_agent(): 
    return RemoteA2aAgent(
        name="tavily_agent",
        description=(
            "You are search agent, you search on internet to help the other agents"
        ),
        agent_card=f"{BASE_TAVILY}/{AGENT_CARD_WELL_KNOWN_PATH}",
    )

def waste_agent():
    return RemoteA2aAgent(
        name="waste_agent",
        description=(
            "helps the user to reduce the food wastage by monitoring the inventory usage and helping the other agents"
        ),
        agent_card=f"{BASE_WASTE}/{AGENT_CARD_WELL_KNOWN_PATH}",
    )

