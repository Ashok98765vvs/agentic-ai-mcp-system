# Agentic AI System with MCP

A LangGraph agent that calls SQL-backed tools through a **Model Context Protocol (MCP)** server, with persisted state, **human approval** for risky actions, retries/error handling, audit logging and API-key security. Served via FastAPI and packaged with Docker.

## Architecture
```
Client --(X-API-Key)--> FastAPI --> LangGraph agent --(MCP client, stdio)--> MCP server --> SQLite
                                     |  plan -> [approval interrupt] -> execute -> respond
                                     |  checkpointer = state per thread_id
                                     +-- error node (retries, safe failure)
```

## What it demonstrates
| Requirement | Where |
|---|---|
| Tool calling | `mcp_server/server.py` exposes tools; `agent/mcp_client.py` calls them over MCP |
| State management | `agent/graph.py` `AgentState` + `MemorySaver` checkpointer keyed by `thread_id` |
| Human approval | `approval` node uses LangGraph `interrupt()`; resumed via `POST /tasks/{id}/approve` |
| Error handling | retries with backoff, `error` node, tool-level validation |
| Logging | JSON audit log for every plan, tool call, approval and failure (`agent/logging_conf.py`) |
| Secure access | API key on the API; MCP server is read-mostly, parameterized SQL only, writes limited to an allowlisted status set |
| SQL | SQLite `orders` table (`mcp_server/db.py`) |
| Docker | `Dockerfile`, `docker-compose.yml` |

## MCP tools
- `get_order(order_id)`: read
- `list_orders(status=None)`: read
- `update_order_status(order_id, status)`: write, **requires human approval** in the agent

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn api.main:app --reload
```

```bash
# read request: completes immediately
curl -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"request":"get order 1"}' localhost:8000/tasks

# write request: pauses for approval
curl -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"request":"set order 1 to shipped"}' localhost:8000/tasks
# -> {"task_id":"...","status":"awaiting_approval", ...}

curl -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"approve":true}' localhost:8000/tasks/<task_id>/approve
```

Run the MCP server on its own: `python -m mcp_server.server` (stdio transport; works with any MCP client such as Claude Desktop).

## Docker
```bash
docker compose up --build
```

## Tests
```bash
pytest -q
```

## Notes
The planner is rule-based so the project runs offline and tests are deterministic. Swap `agent/planner.py` for an LLM tool-calling planner (e.g. `ChatOpenAI.bind_tools`) without changing the graph. `MemorySaver` is in-memory; use `langgraph-checkpoint-postgres` or SQLite for durable state in production.
