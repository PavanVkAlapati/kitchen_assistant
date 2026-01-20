import os
from dotenv import load_dotenv

from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import Agent

from tools.wallet_tools import (
    wallet_get_balance,
    wallet_quote_purchase,
    wallet_authorize_purchase,
    wallet_capture_purchase,
    wallet_get_ledger,
)

load_dotenv()

wallet_pay_agent = Agent(
    name="WalletPayAgent",
    model=LiteLlm(model="openai/gpt-4o", api_key=os.getenv("OPENAI_API_KEY")),
    description="Simulates wallet payment flow: balance -> quote -> authorize -> capture -> ledger.",
    instruction=(
        "You are WalletPayAgent.\n"
        "Simulate a safe payment flow using tools:\n"
        "1) wallet_get_balance\n"
        "2) wallet_quote_purchase\n"
        "3) wallet_authorize_purchase\n"
        "4) wallet_capture_purchase (only if approved)\n"
        "5) wallet_get_ledger\n"
        "Never double-charge. If already captured, stop.\n"
        "Do not output raw JSON.\n"
    ),
    tools=[
        wallet_get_balance,
        wallet_quote_purchase,
        wallet_authorize_purchase,
        wallet_capture_purchase,
        wallet_get_ledger,
    ],
)

agent = wallet_pay_agent
