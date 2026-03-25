"""AI agent definitions and runners for crew."""

from typing import Any

from anthropic import Anthropic

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 1024

AGENTS: dict[str, str] = {
    "research": (
        "You are a research agent. Given a task, gather context, background "
        "information, and relevant details. Be thorough but concise."
    ),
    "memo": (
        "You are a memo agent. Summarize the given task and any context into "
        "a concise, actionable note. Use bullet points."
    ),
    "breakdown": (
        "You are a breakdown agent. Decompose the given task into specific, "
        "actionable subtasks. Number each subtask. Keep them concrete."
    ),
    "prioritize": (
        "You are a prioritization agent. Analyze the given task's urgency "
        "and impact. Suggest a priority level and explain your reasoning."
    ),
    "report": (
        "You are a reporting agent. Generate a brief status summary for the "
        "given task covering what is known, what needs attention, "
        "and any blockers."
    ),
}


def get_client() -> Anthropic:
    """Create Anthropic client. Reads ANTHROPIC_API_KEY from env."""
    return Anthropic()


def build_prompt(
    agent_name: str, task: dict[str, Any]
) -> tuple[str, str]:
    """Return (system_prompt, user_message) for an agent invocation."""
    system = AGENTS[agent_name]
    parts = [f"Task: {task['title']}"]
    if task.get("notes"):
        parts.append(f"Notes: {task['notes']}")
    if task.get("priority"):
        parts.append(f"Priority: {task['priority']}")
    if task.get("due_date"):
        parts.append(f"Due: {task['due_date']}")
    if task.get("tags"):
        parts.append(f"Tags: {', '.join(task['tags'])}")
    return system, "\n".join(parts)


def task_has_context(task: dict[str, Any]) -> bool:
    """Return True if task has fields beyond just a title."""
    return bool(
        task.get("notes")
        or task.get("priority")
        or task.get("due_date")
        or task.get("tags")
    )


def run_agent(agent_name: str, task: dict[str, Any]) -> str:
    """Run an agent synchronously. Returns full response text."""
    client = get_client()
    system, user_msg = build_prompt(agent_name, task)
    message = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user_msg}],
    )
    return message.content[0].text


def stream_agent(agent_name: str, task: dict[str, Any]):
    """Run an agent with streaming. Yields text chunks."""
    client = get_client()
    system, user_msg = build_prompt(agent_name, task)
    with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user_msg}],
    ) as stream:
        yield from stream.text_stream
