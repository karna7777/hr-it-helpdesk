"""The MCP server has a separate, read-only database login."""

import re

import psycopg
from mcp.server.fastmcp import FastMCP

server = FastMCP("Employees", host="0.0.0.0", stateless_http=True, json_response=True)


@server.tool()
def get_employee(employee_id: str) -> dict[str, int | str | bool]:
    """Return leave days left and department for one demo employee."""
    if not re.fullmatch(r"E[0-9]{3}", employee_id):
        raise ValueError("Expected an ID like E102")
    with psycopg.connect() as db:
        row = db.execute(
            "SELECT annual_days - used_days, department FROM employees WHERE employee_id = %s",
            (employee_id,),
        ).fetchone()
    if row is None:
        return {"found": False}
    return {"found": True, "remaining": row[0], "department": row[1]}


if __name__ == "__main__":
    server.run(transport="streamable-http")
