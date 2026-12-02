import asyncio
from typing import Any, Awaitable, Callable, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .logging_conf import audit, get_logger
from .planner import WRITE_TOOLS, plan as make_plan

log = get_logger()
MAX_ATTEMPTS = 3

ToolCaller = Callable[[str, dict], Awaitable[Any]]


class AgentState(TypedDict, total=False):
    request: str
    tool: Optional[str]
    args: dict
    approved: Optional[bool]
    result: Any
    error: Optional[str]
    status: str


def build_graph(call_tool: ToolCaller, checkpointer=None):
    async def plan_node(state: AgentState):
        p = make_plan(state["request"])
        audit(log, "plan", request=state["request"], tool=p["tool"], args=p["args"])
        if p["tool"] is None:
            return {**p, "status": "failed", "error": "Could not understand the request"}
        return {**p, "status": "planned"}

    def after_plan(state: AgentState):
        if state.get("error"):
            return END
        return "approval" if state["tool"] in WRITE_TOOLS else "execute"

    async def approval_node(state: AgentState):
        audit(log, "approval_requested", tool=state["tool"], args=state["args"])
        decision = interrupt({"action": state["tool"], "args": state["args"], "message": "Approve this write action?"})
        audit(log, "approval_decision", approved=bool(decision))
        return {"approved": bool(decision), "status": "approved" if decision else "rejected"}

    def after_approval(state: AgentState):
        return "execute" if state.get("approved") else END

    async def execute_node(state: AgentState):
        last = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                result = await call_tool(state["tool"], state["args"])
                audit(log, "tool_success", tool=state["tool"], attempt=attempt)
                return {"result": result, "status": "done", "error": None}
            except ValueError as e:  # validation errors are not retryable
                last = str(e)
                break
            except Exception as e:
                last = str(e)
                audit(log, "tool_retry", tool=state["tool"], attempt=attempt, error=last)
                await asyncio.sleep(0.1 * attempt)
        audit(log, "tool_failed", tool=state["tool"], error=last)
        return {"status": "failed", "error": last}

    g = StateGraph(AgentState)
    g.add_node("plan", plan_node)
    g.add_node("approval", approval_node)
    g.add_node("execute", execute_node)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", after_plan, {"approval": "approval", "execute": "execute", END: END})
    g.add_conditional_edges("approval", after_approval, {"execute": "execute", END: END})
    g.add_edge("execute", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())
