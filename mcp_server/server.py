"""MCP server exposing SQL-backed order tools over stdio."""
from mcp.server.fastmcp import FastMCP

from . import db

mcp = FastMCP("orders-db")


@mcp.tool()
def get_order(order_id: int) -> dict:
    """Fetch one order by id."""
    return db.get_order(order_id)


@mcp.tool()
def list_orders(status: str | None = None) -> list[dict]:
    """List orders, optionally filtered by status."""
    return db.list_orders(status)


@mcp.tool()
def update_order_status(order_id: int, status: str) -> dict:
    """Update an order's status (write operation; callers must obtain approval)."""
    return db.update_order_status(order_id, status)


if __name__ == "__main__":
    mcp.run()
