"""Support agent: think -> search_docs -> observe -> (tool) -> answer.

Every call goes to GATEWAY_URL with tenant, class, session and deadline headers.
The system prompt + tool schema is the shared prefix; the conversation is not.
"""

from __future__ import annotations

SYSTEM_PROMPT = """You are a support assistant for a fictional product, Acme Cloud.
Use the search_docs tool to find relevant documentation before answering.
Cite the document ids you used. If the docs don't cover it, say so."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "Search the Acme Cloud docs. Returns the top k chunks.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "k": {"type": "integer", "default": 5}},
                "required": ["query"],
            },
        },
    }
]


async def run_turn(question: str, *, session_id: str, tenant: str, traffic_class: str = "interactive") -> str:
    """Run one user turn through the agent loop (max steps enforced by the gateway guard too)."""
    raise NotImplementedError  # M5
