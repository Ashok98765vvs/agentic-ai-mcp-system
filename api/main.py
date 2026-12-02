import os
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from agent.graph import build_graph
from agent.mcp_client import call_tool

app = FastAPI(title="Agentic AI System with MCP")
graph = build_graph(call_tool)


def require_key(x_api_key: str = Header(default="")):
    if x_api_key != os.getenv("API_KEY", "dev-key"):
        raise HTTPException(401, "Invalid API key")


class TaskIn(BaseModel):
    request: str


class ApprovalIn(BaseModel):
    approve: bool


def _summarize(task_id: str, out: dict):
    if "__interrupt__" in out:
        return {"task_id": task_id, "status": "awaiting_approval", "pending": out["__interrupt__"][0].value}
    return {"task_id": task_id, "status": out.get("status"), "result": out.get("result"), "error": out.get("error")}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tasks", dependencies=[Depends(require_key)])
async def create_task(t: TaskIn):
    task_id = str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": task_id}}
    out = await graph.ainvoke({"request": t.request}, cfg)
    return _summarize(task_id, out)


@app.post("/tasks/{task_id}/approve", dependencies=[Depends(require_key)])
async def approve(task_id: str, a: ApprovalIn):
    cfg = {"configurable": {"thread_id": task_id}}
    state = await graph.aget_state(cfg)
    if not state.next:
        raise HTTPException(409, "Task is not awaiting approval")
    out = await graph.ainvoke(Command(resume=a.approve), cfg)
    return _summarize(task_id, out)


@app.get("/tasks/{task_id}", dependencies=[Depends(require_key)])
async def get_task(task_id: str):
    state = await graph.aget_state({"configurable": {"thread_id": task_id}})
    if not state.values:
        raise HTTPException(404, "Unknown task")
    return {"task_id": task_id, "next": list(state.next), "state": state.values}
