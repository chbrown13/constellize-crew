"""CLI interface for crew — a task manager with AI-powered agents."""

from typing import Any

import click

from crew import __version__


@click.group()
@click.version_option(version=__version__, prog_name="crew")
def main() -> None:
    """crew — a task manager with AI-powered agents.

    Manage your tasks from the terminal. Launch the TUI for an interactive
    experience, or use CLI commands for quick operations.

    Your crew of AI agents can research, summarize, break down, prioritize,
    and report on your tasks.
    """


@main.command()
def tui() -> None:
    """Launch the interactive TUI."""
    from crew.tui import CrewApp

    app = CrewApp()
    app.run()


@main.command()
@click.argument("title")
@click.option(
    "--priority",
    "-p",
    type=click.Choice(["high", "medium", "low"]),
    default=None,
    help="Task priority level.",
)
@click.option("--notes", "-n", default="", help="Task notes.")
@click.option("--due-date", "-d", default=None, help="Due date (YYYY-MM-DD).")
@click.option("--tags", "-t", default=None, help="Comma-separated tags.")
def add(
    title: str,
    priority: str | None,
    notes: str,
    due_date: str | None,
    tags: str | None,
) -> None:
    """Add a new task."""
    from crew.config import add_task
    from crew.models import create_task

    try:
        task = create_task(
            title, priority=priority, notes=notes, due_date=due_date, tags=tags
        )
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    add_task(task)
    click.echo(f"Added: {task['title']} [{task['id']}]")


@main.command()
@click.argument("task_id", metavar="ID")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation.")
def delete(task_id: str, yes: bool) -> None:
    """Delete a task by ID."""
    from crew.config import delete_task, load_tasks

    tasks = load_tasks()
    target = next((t for t in tasks if t.get("id") == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)

    title = target.get("title", "(untitled)")
    if not yes and not click.confirm(f"Delete '{title}'?", default=False):
        click.echo("Cancelled.")
        return

    delete_task(task_id)
    click.echo(f"Deleted: {title} [{task_id}]")


@main.command()
@click.option("--id", "task_id", default=None, help="Task ID (exact match).")
@click.option("--title", default=None, help="Title substring (case-insensitive).")
def done(task_id: str | None, title: str | None) -> None:
    """Toggle task status between todo and done."""
    from crew.config import find_tasks, toggle_task_status

    if task_id is None and title is None:
        click.echo("Error: Provide --id or --title.", err=True)
        raise SystemExit(1)

    matches = find_tasks(task_id=task_id, title=title)
    if not matches:
        click.echo("No matching tasks found.")
        return

    toggled = 0
    for task in matches:
        old = task.get("status", "todo")
        new = "done" if old == "todo" else "todo"
        prompt = f"Mark '{task['title']}' [{task['id']}] {old} → {new}?"
        if click.confirm(prompt):
            toggle_task_status(task["id"])
            toggled += 1
    click.echo(f"Toggled {toggled} task(s).")


@main.command()
@click.argument("task_id", metavar="ID")
@click.option("--title", default=None, help="New title.")
@click.option(
    "--priority",
    "-p",
    type=click.Choice(["high", "medium", "low", "none"]),
    default=None,
    help="Priority (use 'none' to clear).",
)
@click.option("--notes", "-n", default=None, help="New notes.")
@click.option("--due-date", "-d", default=None, help="Due date (or 'none').")
@click.option(
    "--tags", "-t", default=None, help="Comma-separated tags (replaces all)."
)
@click.option("--add-tag", default=None, help="Add a tag.")
@click.option("--remove-tag", default=None, help="Remove a tag.")
@click.option(
    "--status",
    "-s",
    type=click.Choice(["todo", "done"]),
    default=None,
    help="Task status.",
)
def edit(
    task_id: str,
    title: str | None,
    priority: str | None,
    notes: str | None,
    due_date: str | None,
    tags: str | None,
    add_tag: str | None,
    remove_tag: str | None,
    status: str | None,
) -> None:
    """Edit a task's fields by ID."""
    from crew.config import load_tasks, update_task

    tasks = load_tasks()
    target = next((t for t in tasks if t.get("id") == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)

    updates: dict[str, Any] = {}
    if title is not None:
        title = title.strip()
        if not title:
            click.echo("Error: Title cannot be empty.", err=True)
            raise SystemExit(1)
        updates["title"] = title
    if priority is not None:
        updates["priority"] = None if priority == "none" else priority
    if notes is not None:
        updates["notes"] = notes
    if due_date is not None:
        updates["due_date"] = None if due_date == "none" else due_date
    if tags is not None:
        # --tags wins over --add-tag / --remove-tag
        updates["tags"] = [
            t.strip() for t in tags.split(",") if t.strip()
        ]
    else:
        current_tags = list(target.get("tags", []))
        modified = False
        if add_tag is not None:
            tag = add_tag.strip()
            if tag and tag not in current_tags:
                current_tags.append(tag)
                modified = True
        if remove_tag is not None:
            tag = remove_tag.strip()
            if tag in current_tags:
                current_tags.remove(tag)
                modified = True
        if modified:
            updates["tags"] = current_tags
    if status is not None:
        updates["status"] = status

    if not updates:
        click.echo("No changes specified.")
        return

    updated = update_task(task_id, **updates)
    click.echo(f"Updated: {updated['title']} [{task_id}]")


@main.command()
@click.argument(
    "agent_name",
    type=click.Choice(
        ["research", "memo", "breakdown", "prioritize", "report"]
    ),
)
@click.argument("task_id", metavar="ID")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompts.")
def agent(agent_name: str, task_id: str, yes: bool) -> None:
    """Run an AI agent on a task."""
    from crew.agents import run_agent, task_has_context
    from crew.config import load_tasks, update_task

    tasks = load_tasks()
    task = next((t for t in tasks if t.get("id") == task_id), None)
    if task is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)

    if not task_has_context(task) and not yes:
        click.echo(
            "Warning: This task has minimal context. "
            "Results may be vague."
        )
        if not click.confirm("Continue?", default=True):
            click.echo("Cancelled.")
            return

    try:
        result = run_agent(agent_name, task)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    update_task(task_id, agent_output=result)
    click.echo(result)


@main.command()
def version() -> None:
    """Show the crew version."""
    click.echo(f"crew {__version__}")
