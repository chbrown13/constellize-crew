"""Textual TUI for crew — interactive task management."""

from __future__ import annotations

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Center, Middle
from textual.events import Click
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    RichLog,
    Static,
)

from crew.models import Task, status_glyph

SPLASH = """
[bold #e8a838]     ██████╗ ██████╗  ███████╗ ██╗    ██╗[/]
[bold #e8a838]    ██╔════╝ ██╔══██╗ ██╔════╝ ██║    ██║[/]
[bold #e8a838]    ██║      ██████╔╝ █████╗   ██║ █╗ ██║[/]
[bold #e8a838]    ██║      ██╔══██╗ ██╔══╝   ██║███╗██║[/]
[bold #e8a838]    ╚██████╗ ██║  ██║ ███████╗ ╚███╔███╔╝[/]
[bold #e8a838]     ╚═════╝ ╚═╝  ╚═╝ ╚══════╝  ╚══╝╚══╝[/]
[#aaaaaa]              ⚓  ⚓  ⚓[/]

[dim #888888]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/]
[#aaaaaa]      task management · ai-powered agents[/]
"""


class SplashScreen(Static):
    """Animated splash screen shown on startup."""

    DEFAULT_CSS = """
    SplashScreen {
        width: auto;
        height: auto;
        text-align: center;
    }
    """


class TaskItem(ListItem):
    """A single row in the task list."""

    PRIORITY_COLORS = {"high": "red", "medium": "yellow", "low": "dim"}

    def __init__(self, task_data: Task) -> None:
        super().__init__()
        self.task_data = task_data

    def compose(self) -> ComposeResult:
        """Render the task row with glyph, title, and optional priority badge."""
        glyph = status_glyph(self.task_data)
        glyph_color = "#888888" if self.task_data.get("status") == "done" else "#e8a838"
        badge = ""
        if p := self.task_data.get("priority"):
            color = self.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = self.task_data.get("title", "")
        yield Label(f"  [{glyph_color}]{glyph}[/]  {title}{badge}")


class AddTaskScreen(ModalScreen[str | None]):
    """Lightweight modal for quick task capture (title only)."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    AddTaskScreen {
        align: center middle;
    }

    #add-title {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    #input-title {
        width: 60;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("Add Task", id="add-title")
        yield Input(placeholder="Task title (required)", id="input-title")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        title = event.value.strip()
        if not title:
            self.notify("Title cannot be empty", severity="error")
            return
        self.dismiss(title)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmDeleteScreen(ModalScreen[bool]):
    """Yes/no confirmation for task deletion."""

    BINDINGS = [
        ("y", "confirm", "Yes"),
        ("enter", "confirm", "Confirm"),
        ("n", "cancel", "No"),
        ("escape", "cancel", "Cancel"),
    ]

    DEFAULT_CSS = """
    ConfirmDeleteScreen {
        align: center middle;
    }

    #confirm-prompt {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    #confirm-options {
        text-align: center;
        color: #888888;
    }
    """

    def __init__(self, title: str) -> None:
        super().__init__()
        self._task_title = title

    def compose(self) -> ComposeResult:
        yield Static(
            f"Delete '{self._task_title}'?", id="confirm-prompt"
        )
        yield Static("[y] Yes  [n] No", id="confirm-options")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class ConfirmToggleScreen(ModalScreen[bool]):
    """Confirmation modal before toggling task status."""

    BINDINGS = [
        ("y", "confirm", "Yes"),
        ("n", "cancel", "No"),
        ("escape", "cancel", "Cancel"),
    ]

    DEFAULT_CSS = """
    ConfirmToggleScreen {
        align: center middle;
    }

    #toggle-prompt {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    #toggle-options {
        text-align: center;
        color: #888888;
    }
    """

    def __init__(self, task_title: str, new_status: str) -> None:
        super().__init__()
        self._task_title = task_title
        self._new_status = new_status

    def compose(self) -> ComposeResult:
        yield Static(
            f"Mark '{self._task_title}' as {self._new_status}?",
            id="toggle-prompt",
        )
        yield Static("[y] Yes  [n] No", id="toggle-options")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class EditTaskScreen(ModalScreen[dict | None]):
    """Multi-field edit modal for a task."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    EditTaskScreen {
        align: center middle;
    }

    #edit-header {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    .edit-field {
        width: 60;
        margin-bottom: 1;
    }

    #edit-save {
        width: 60;
    }
    """

    def __init__(self, task_data: dict) -> None:
        super().__init__()
        self._original = task_data

    def compose(self) -> ComposeResult:
        yield Static("Edit Task", id="edit-header")
        yield Input(
            value=self._original.get("title", ""),
            placeholder="Title",
            id="edit-title",
            classes="edit-field",
        )
        yield Input(
            value=self._original.get("priority") or "",
            placeholder="Priority (high/medium/low)",
            id="edit-priority",
            classes="edit-field",
        )
        yield Input(
            value=self._original.get("notes", ""),
            placeholder="Notes",
            id="edit-notes",
            classes="edit-field",
        )
        yield Input(
            value=self._original.get("due_date") or "",
            placeholder="Due date (YYYY-MM-DD)",
            id="edit-due-date",
            classes="edit-field",
        )
        yield Input(
            value=",".join(self._original.get("tags", [])),
            placeholder="Tags (comma-separated)",
            id="edit-tags",
            classes="edit-field",
        )
        yield Button("Save", id="edit-save")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "edit-save":
            self._submit()

    def _submit(self) -> None:
        title = self.query_one("#edit-title", Input).value.strip()
        if not title:
            self.notify("Title cannot be empty", severity="error")
            return
        pri = self.query_one("#edit-priority", Input).value.strip()
        dd = self.query_one("#edit-due-date", Input).value.strip()
        tags_str = self.query_one("#edit-tags", Input).value
        self.dismiss({
            "title": title,
            "priority": (
                pri if pri in ("high", "medium", "low") else None
            ),
            "notes": self.query_one("#edit-notes", Input).value,
            "due_date": dd or None,
            "tags": [
                t.strip() for t in tags_str.split(",") if t.strip()
            ],
        })

    def action_cancel(self) -> None:
        self.dismiss(None)


AGENT_DESCRIPTIONS: dict[str, str] = {
    "research": "Gather context and background information",
    "memo": "Summarize into a concise, actionable note",
    "breakdown": "Decompose into actionable subtasks",
    "prioritize": "Analyze urgency and suggest priority",
    "report": "Generate a status summary",
}


class AgentPickerScreen(ModalScreen[str | None]):
    """Modal listing the five agents for selection."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    AgentPickerScreen {
        align: center middle;
    }

    #agent-picker-header {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    #agent-picker-list {
        width: 60;
        height: auto;
        max-height: 12;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("Run Agent", id="agent-picker-header")
        yield ListView(
            *[
                ListItem(Label(f"  {name} — {desc}"), name=name)
                for name, desc in AGENT_DESCRIPTIONS.items()
            ],
            id="agent-picker-list",
        )

    def on_list_view_selected(
        self, event: ListView.Selected
    ) -> None:
        name = event.item.name
        if name:
            self.dismiss(name)

    def action_cancel(self) -> None:
        self.dismiss(None)


class AgentOutputScreen(ModalScreen[None]):
    """Streaming output display for an agent run."""

    BINDINGS = [("escape", "close_or_cancel", "Close")]

    DEFAULT_CSS = """
    AgentOutputScreen {
        align: center middle;
    }

    #agent-output-header {
        text-align: center;
        margin-bottom: 1;
        color: #e8a838;
    }

    #agent-output-log {
        width: 80;
        height: 20;
        border: solid #888888;
    }

    #agent-output-status {
        text-align: center;
        margin-top: 1;
        color: #888888;
    }
    """

    def __init__(
        self,
        agent_name: str,
        task_data: dict,
        task_id: str,
    ) -> None:
        super().__init__()
        self._agent_name = agent_name
        self._task_data = task_data
        self._task_id = task_id
        self._completed = False
        self._cancelled = False
        self._full_text = ""

    def compose(self) -> ComposeResult:
        title = self._task_data.get("title", "")
        yield Static(
            f"{self._agent_name} agent — {title}",
            id="agent-output-header",
        )
        yield RichLog(id="agent-output-log", markup=False)
        yield Static("Running...", id="agent-output-status")

    def on_mount(self) -> None:
        self._run_stream()

    @work(thread=True)
    def _run_stream(self) -> None:
        from crew.agents import stream_agent
        from crew.config import update_task

        log = self.query_one("#agent-output-log", RichLog)
        try:
            for chunk in stream_agent(
                self._agent_name, self._task_data
            ):
                if self._cancelled:
                    break
                self._full_text += chunk
                self.app.call_from_thread(log.write, chunk)
        except Exception as e:
            self.app.call_from_thread(
                self.notify, f"Agent error: {e}", severity="error"
            )
            self._completed = True
            self.app.call_from_thread(
                self.query_one("#agent-output-status", Static).update,
                "Error — press Escape to close",
            )
            return

        if self._cancelled:
            self._full_text = ""
            self.app.call_from_thread(
                self.notify, "Agent cancelled", severity="warning"
            )
        else:
            update_task(self._task_id, agent_output=self._full_text)
            self.app.call_from_thread(
                self.query_one("#agent-output-status", Static).update,
                "Done — press Escape to close",
            )
        self._completed = True

    def action_close_or_cancel(self) -> None:
        if self._completed:
            self.dismiss(None)
        else:
            self._cancelled = True
            self.dismiss(None)


class CrewApp(App[None]):
    """crew — a TUI task manager with AI-powered agents."""

    TITLE = "crew"
    CSS = """
    Screen {
        align: center middle;
    }

    #splash-container {
        width: 100%;
        height: 100%;
    }

    #task-list {
        display: none;
        width: 100%;
        height: 1fr;
    }

    #empty-state {
        display: none;
        width: 100%;
        height: 1fr;
    }

    #welcome {
        text-align: center;
        color: #888888;
    }
    """

    BINDINGS = [
        ("a", "add_task", "Add Task"),
        ("d", "delete_task", "Delete"),
        ("e", "edit_task", "Edit"),
        ("c", "run_agent", "Crew"),
        ("x", "toggle_status", "Toggle Done"),
        ("q", "quit", "Quit"),
        ("question_mark", "help", "Help"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Middle(id="splash-container"):
            with Center():
                yield SplashScreen(SPLASH)
        yield ListView(id="task-list")
        with Middle(id="empty-state"):
            with Center():
                yield Static(
                    "[dim]No tasks yet. Your crew is standing by.[/]",
                    id="welcome",
                )
        yield Footer()

    def on_mount(self) -> None:
        """Load tasks and start the splash timer when the app mounts."""
        self._load_tasks()
        self._dismiss_splash()

    @work
    async def _load_tasks(self) -> None:
        """Load tasks from disk and populate the list."""
        from crew.config import load_tasks

        tasks = load_tasks()
        task_list = self.query_one("#task-list", ListView)
        for task in tasks:
            task_list.append(TaskItem(task))

    @work
    async def _dismiss_splash(self) -> None:
        """Show splash briefly, then transition to task list or empty state."""
        import asyncio

        await asyncio.sleep(1.5)
        self._reveal_main()

    def _reveal_main(self) -> None:
        """Hide the splash and show task list or empty state."""
        self.query_one("#splash-container").display = False
        has_tasks = bool(self.query(TaskItem))
        self.query_one("#task-list").display = has_tasks
        self.query_one("#empty-state").display = not has_tasks

    @on(Click)
    def skip_splash(self) -> None:
        """Allow clicking to skip the splash screen."""
        splash = self.query_one("#splash-container")
        if splash.display:
            self._reveal_main()

    def action_add_task(self) -> None:
        """Open the add-task modal."""
        self.push_screen(AddTaskScreen(), callback=self._on_task_added)

    def _on_task_added(self, title: str | None) -> None:
        """Handle the result from AddTaskScreen."""
        if title is None:
            return
        from crew.config import add_task
        from crew.models import create_task

        task = create_task(title)
        try:
            add_task(task)
        except OSError:
            self.notify("Failed to save task", severity="error")
            return
        self.query_one("#task-list", ListView).append(TaskItem(task))
        self.query_one("#task-list").display = True
        self.query_one("#empty-state").display = False

    def action_delete_task(self) -> None:
        """Delete the currently highlighted task with confirmation."""
        list_view = self.query_one("#task-list", ListView)
        item = list_view.highlighted_child
        if not isinstance(item, TaskItem):
            return
        title = item.task_data.get("title", "(untitled)")
        task_id = item.task_data.get("id", "")
        self.push_screen(
            ConfirmDeleteScreen(title),
            callback=lambda confirmed: self._on_delete_confirmed(
                confirmed, task_id, item
            ),
        )

    def _on_delete_confirmed(
        self, confirmed: bool, task_id: str, item: TaskItem
    ) -> None:
        """Handle the result from ConfirmDeleteScreen."""
        if not confirmed:
            return
        from crew.config import delete_task

        try:
            delete_task(task_id)
        except OSError:
            self.notify("Failed to delete task", severity="error")
            return
        item.remove()
        if not self.query(TaskItem):
            self.query_one("#task-list").display = False
            self.query_one("#empty-state").display = True

    def action_toggle_status(self) -> None:
        """Toggle the highlighted task's status with confirmation."""
        list_view = self.query_one("#task-list", ListView)
        item = list_view.highlighted_child
        if not isinstance(item, TaskItem):
            self.notify("No task selected", severity="warning")
            return
        old = item.task_data.get("status", "todo")
        new = "done" if old == "todo" else "todo"
        self.push_screen(
            ConfirmToggleScreen(
                item.task_data.get("title", ""), new
            ),
            callback=lambda confirmed: self._on_toggle_confirmed(
                confirmed, item
            ),
        )

    def _on_toggle_confirmed(
        self, confirmed: bool, item: TaskItem
    ) -> None:
        """Handle the result from ConfirmToggleScreen."""
        if not confirmed:
            return
        from crew.config import toggle_task_status

        try:
            updated = toggle_task_status(item.task_data["id"])
        except OSError:
            self.notify("Failed to update task", severity="error")
            return
        if updated is None:
            self.notify("Task not found", severity="error")
            return
        item.task_data = updated
        glyph = status_glyph(updated)
        glyph_color = (
            "#888888" if updated.get("status") == "done" else "#e8a838"
        )
        badge = ""
        if p := updated.get("priority"):
            color = TaskItem.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = updated.get("title", "")
        item.query_one(Label).update(
            f"  [{glyph_color}]{glyph}[/]  {title}{badge}"
        )

    def action_edit_task(self) -> None:
        """Open the edit modal for the highlighted task."""
        item = self.query_one("#task-list", ListView).highlighted_child
        if not isinstance(item, TaskItem):
            self.notify("No task selected", severity="warning")
            return
        self.push_screen(
            EditTaskScreen(dict(item.task_data)),
            callback=lambda result: self._on_task_edited(result, item),
        )

    def _on_task_edited(
        self, result: dict | None, item: TaskItem
    ) -> None:
        """Handle the result from EditTaskScreen."""
        if result is None:
            return
        from crew.config import update_task

        try:
            updated = update_task(item.task_data["id"], **result)
        except OSError:
            self.notify("Failed to update task", severity="error")
            return
        if updated is None:
            self.notify("Task not found", severity="error")
            return
        item.task_data = updated
        glyph = status_glyph(updated)
        glyph_color = (
            "#888888" if updated.get("status") == "done" else "#e8a838"
        )
        badge = ""
        if p := updated.get("priority"):
            color = TaskItem.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = updated.get("title", "")
        item.query_one(Label).update(
            f"  [{glyph_color}]{glyph}[/]  {title}{badge}"
        )

    def action_run_agent(self) -> None:
        """Open the agent picker for the highlighted task."""
        list_view = self.query_one("#task-list", ListView)
        item = list_view.highlighted_child
        if not isinstance(item, TaskItem):
            self.notify("No task selected", severity="warning")
            return
        self.push_screen(
            AgentPickerScreen(),
            callback=lambda name: self._on_agent_picked(name, item),
        )

    def _on_agent_picked(
        self, agent_name: str | None, item: TaskItem
    ) -> None:
        """Handle agent selection from AgentPickerScreen."""
        if agent_name is None:
            return
        from crew.agents import task_has_context

        if not task_has_context(item.task_data):
            self.notify(
                "This task has minimal context — results may be vague",
                severity="warning",
            )
        self.push_screen(
            AgentOutputScreen(
                agent_name,
                dict(item.task_data),
                item.task_data.get("id", ""),
            )
        )

    def action_help(self) -> None:
        """Show help (placeholder)."""
        self.notify("Help coming soon — your crew is being assembled.")
