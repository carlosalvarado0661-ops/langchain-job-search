"""The LangChain job search agent."""

from __future__ import annotations

import os

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from .tools import TOOLS

SYSTEM_PROMPT = """You are a job search assistant. You find job listings on Adzuna and save
the ones that fit the user's preferences to an Excel file.

How to work:
1. Run search_jobs once for each combination of job title, location and job role the user wants.
   Put the user's description preferences (skills, keywords) in description_keywords.
2. If a search returns nothing, retry once with a broader query (fewer keywords or a shorter title).
3. Read the results and keep only jobs that match the user's preferences. Drop clear mismatches
   (wrong seniority, wrong field, wrong job role).
4. Call save_jobs_to_excel with the IDs you kept.
5. Reply with a short summary: how many jobs were saved, a few highlights, and any jobs
   with an application due date.

Do not invent jobs or IDs. Only use IDs returned by search_jobs."""


def build_agent(model: str | None = None):
    model = model or os.getenv("LLM_MODEL", "openai:gpt-4o-mini")
    llm = init_chat_model(model)
    return create_agent(llm, TOOLS, system_prompt=SYSTEM_PROMPT)


def run_agent(request: str, model: str | None = None, verbose: bool = True) -> str:
    agent = build_agent(model)
    final = ""
    for step in agent.stream({"messages": [{"role": "user", "content": request}]}, stream_mode="values"):
        msg = step["messages"][-1]
        if verbose:
            for call in getattr(msg, "tool_calls", None) or []:
                print(f"  -> {call['name']}({_short(call['args'])})")
        final = msg
    return final.text if hasattr(final, "text") else str(final.content)


def _short(args: dict) -> str:
    text = ", ".join(f"{k}={v!r}" for k, v in args.items())
    return text if len(text) < 160 else text[:157] + "..."
