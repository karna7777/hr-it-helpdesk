import asyncio
import os
import re
from typing import TypedDict

import psycopg
from langgraph.graph import END, START, StateGraph
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

import guardrails as guard
import rag


class State(TypedDict, total=False):
    question: str
    route: str
    answer: str
    source: str
    excerpt: str


def route_question(state):
    question = state["question"]
    refusal = guard.check(question)
    if refusal:
        return {"route": "refused", "answer": refusal}

    if re.search(r"\b(create|open|raise|file|submit|log) (?:an? |me a )?(?:it |support )?ticket\b", question, re.I):
        return {"route": "ticket"}
    if guard.ID.search(question) or re.search(r"\b(balance|leave left|leave remaining|days left|days remaining|my department|how many .*do i have left)\b", question, re.I):
        return {"route": "employee"}
    return {"route": "policy"}


async def employee(state):
    question = state["question"]
    ids = guard.ID.findall(question.upper())
    if len(ids) != 1:
        return {"answer": "Please give one demo employee ID, for example E102."}
    if not re.search(r"\b(leave|balance|pto|vacation|days|department|team)\b", question, re.I):
        return {"answer": "I can check leave balances and departments for demo employees."}

    try:
        async with asyncio.timeout(6):
            async with streamable_http_client(os.environ["MCP_URL"]) as (read, write, _):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    result = await client.call_tool("get_employee", {"employee_id": ids[0]})
                    record = result.structuredContent
                    if result.isError or not record:
                        raise ValueError("Lookup failed")
    except Exception:
        return {"answer": "The employee service is unavailable. Please try again shortly."}

    if not record["found"]:
        answer = "I couldn't find that employee ID."
    elif re.search(r"\b(department|team)\b", question, re.I):
        answer = f"{ids[0]} works in {record['department']}."
    else:
        answer = f"{ids[0]} has {record['remaining']} days of annual leave left."
    return {"answer": answer, "source": "PostgreSQL · employees via MCP"}


def policy(state):
    question = state["question"]
    match = rag.search(question)
    if not match:
        return {"answer": guard.UNKNOWN}
    source, passage = match
    answer = rag.generate(question, passage)
    return {"answer": answer, "source": source, "excerpt": passage}


def create_ticket(state):
    # Store only the category so tickets do not keep personal details.
    topics = ["VPN", "laptop", "password", "printer", "email", "network", "payroll", "leave", "software"]
    question = state["question"].lower()
    topic = next((t for t in topics if t.lower() in question), None)
    if not topic:
        return {"answer": "Please describe the issue, for example, open a ticket for my VPN."}
    with psycopg.connect() as db:
        number = db.execute("INSERT INTO tickets (topic) VALUES (%s) RETURNING id", (topic,)).fetchone()[0]
    return {"answer": f"Created demo ticket HD-{number:04d} for {topic} support.", "source": "Local ticket log"}


def finish(state):
    return {"answer": guard.redact(state["answer"]),
            "source": guard.redact(state.get("source", "")),
            "excerpt": guard.redact(state.get("excerpt", ""))}


graph = StateGraph(State)
graph.add_node("check", route_question)
graph.add_node("policy", policy)
graph.add_node("employee", employee)
graph.add_node("ticket", create_ticket)
graph.add_node("finish", finish)
graph.add_edge(START, "check")
graph.add_conditional_edges("check", lambda s: s["route"], {
    "refused": "finish", "policy": "policy", "employee": "employee", "ticket": "ticket"
})
for node in ["policy", "employee", "ticket"]:
    graph.add_edge(node, "finish")
graph.add_edge("finish", END)
agent = graph.compile()


async def ask(question):
    return await agent.ainvoke({"question": guard.normalize(question)})
