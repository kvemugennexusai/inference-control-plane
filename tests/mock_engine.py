"""Mock vLLM for UNIT TESTS ONLY. Never used for numbers in DESIGN.md, plots/ or metrics/.

Serves /v1/chat/completions (streaming) and a /metrics page with settable
running/waiting/kv_usage so admit/place logic can be tested without a GPU.
"""
