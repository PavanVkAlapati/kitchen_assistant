import os
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from a2a.types import AgentCard
from agents.meal_planning_agent import agent as meal_planning_agent
# For local dev: http://localhost:8006
card= AgentCard(
    name="MealPlanningAgent",
    url="http://localhost:8006",
    description="Creates 3/7/30 day meal plans that reuse leftovers and minimize shopping cost.",
    version="0.0.1",
    capabilities={},
    skills=[],
    defaultInputModes=["text/plain"],
    defaultOutputModes=["text/plain"],
    supportsAuthenticatedExtendedCard=False,
)
#wrap only the meal planning agent as an A2A app
a2a_app = to_a2a(meal_planning_agent, port=8006, agent_card=card)