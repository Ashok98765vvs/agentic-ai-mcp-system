import re

WRITE_TOOLS = {"update_order_status"}


def plan(request: str) -> dict:
    """Rule-based planner. Replace with an LLM tool-calling planner if desired."""
    r = request.lower()
    m = re.search(r"(?:set|change|update|mark)\s+order\s+#?(\d+)\s+(?:to|as)\s+(\w+)", r)
    if m:
        return {"tool": "update_order_status", "args": {"order_id": int(m.group(1)), "status": m.group(2)}}
    m = re.search(r"order\s+#?(\d+)", r)
    if m:
        return {"tool": "get_order", "args": {"order_id": int(m.group(1))}}
    if "list" in r or "all orders" in r:
        m = re.search(r"(pending|processing|shipped|delivered|cancelled)", r)
        return {"tool": "list_orders", "args": {"status": m.group(1)} if m else {}}
    return {"tool": None, "args": {}}
