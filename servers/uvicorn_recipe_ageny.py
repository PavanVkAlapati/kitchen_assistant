# mcp_server/servers/uvicorn_server.py

import os
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from a2a.types import AgentCard

# IMPORTANT:
# Your nutrition agent is defined as `agent` in this module
from agents.agent import agent as root_agent


# For local dev: http://localhost:8005

# Optional explicit card (you can also skip this and let to_a2a autogenerate it)
card = AgentCard(
    name="RecipeAgent",
    url="https://amphiboly-uncontinual-ivy.ngrok-free.dev",
    description="Computes macro nutrition estimates, detects allergens, checks diet compliance, and returns health warnings.",
    version="0.0.1",
    capabilities={},
    skills=[],
    defaultInputModes=["text/plain"],
    defaultOutputModes=["text/plain"],
    supportsAuthenticatedExtendedCard=False,
)

# Wrap ONLY the recipe agent as an A2A app
a2a_app = to_a2a(root_agent, port=8005, agent_card=card)