"""Guardrails: the first "no". Nothing rejected here ever reaches a GPU.

Guardrails are about *validity and safety*, not capacity. A request that is
too long for the engine is a 400 here, not a shed later.
"""

from __future__ import annotations

from control.types import Guard

ALLOWED_TOOLS = {"search_docs", "get_doc", "calculator"}
MAX_AGENT_STEPS = 8  # an infinite tool loop is a guardrail failure, not a capacity one


def inspect(payload: dict, *, prompt_tokens: int, max_model_len: int) -> Guard:
    """Validate a chat-completions payload before admission.

    Checks, cheapest first:
      1. messages present and non-empty                      -> 400 guard_empty
      2. prompt_tokens + max_tokens <= max_model_len          -> 400 guard_too_long
      3. tools requested are allowlisted                      -> 422 guard_tool
      4. agent step count under MAX_AGENT_STEPS               -> 422 guard_steps
      5. obvious injection markers in retrieved/tool content  -> 422 guard_injection
    """
    raise NotImplementedError  # M3
