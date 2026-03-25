"""Tests for crew agents: agents module and CLI agent command."""

import json
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from crew.agents import AGENTS, MAX_TOKENS, MODEL, build_prompt, task_has_context
from crew.cli import main
from crew.models import create_task

# === AGENTS dict tests (AC-1) ===


def test_agents_dict_has_five_entries() -> None:
    """AGENTS contains exactly five agent names."""
    assert len(AGENTS) == 5


def test_agents_dict_has_expected_keys() -> None:
    """AGENTS contains the five expected agent names."""
    expected = {"research", "memo", "breakdown", "prioritize", "report"}
    assert set(AGENTS.keys()) == expected


def test_agents_dict_values_are_nonempty_strings() -> None:
    """Each agent has a non-empty system prompt."""
    for name, prompt in AGENTS.items():
        assert isinstance(prompt, str), f"{name} prompt is not a string"
        assert len(prompt) > 0, f"{name} prompt is empty"


# === Constants tests (AC-16) ===


def test_model_constant_is_string() -> None:
    """MODEL is a non-empty string."""
    assert isinstance(MODEL, str)
    assert len(MODEL) > 0


def test_max_tokens_constant_is_positive_int() -> None:
    """MAX_TOKENS is a positive integer."""
    assert isinstance(MAX_TOKENS, int)
    assert MAX_TOKENS > 0


# === build_prompt() tests (AC-10, AC-11) ===


def test_build_prompt_with_all_fields() -> None:
    """build_prompt includes all task fields when present."""
    task = {
        "title": "Deploy v2",
        "notes": "Needs QA sign-off",
        "priority": "high",
        "due_date": "2026-04-01",
        "tags": ["ops", "release"],
    }
    system, user_msg = build_prompt("research", task)

    assert system == AGENTS["research"]
    assert "Task: Deploy v2" in user_msg
    assert "Notes: Needs QA sign-off" in user_msg
    assert "Priority: high" in user_msg
    assert "Due: 2026-04-01" in user_msg
    assert "Tags: ops, release" in user_msg


def test_build_prompt_with_title_only() -> None:
    """build_prompt includes only title when no other fields present."""
    task = {"title": "Fix login bug"}
    system, user_msg = build_prompt("breakdown", task)

    assert system == AGENTS["breakdown"]
    assert user_msg == "Task: Fix login bug"
    assert "Notes:" not in user_msg
    assert "Priority:" not in user_msg
    assert "Due:" not in user_msg
    assert "Tags:" not in user_msg


def test_build_prompt_with_empty_notes_excluded() -> None:
    """Empty notes string is not included in the prompt."""
    task = {"title": "Test", "notes": ""}
    _, user_msg = build_prompt("memo", task)
    assert "Notes:" not in user_msg


def test_build_prompt_with_empty_tags_excluded() -> None:
    """Empty tags list is not included in the prompt."""
    task = {"title": "Test", "tags": []}
    _, user_msg = build_prompt("memo", task)
    assert "Tags:" not in user_msg


def test_build_prompt_with_none_priority_excluded() -> None:
    """None priority is not included in the prompt."""
    task = {"title": "Test", "priority": None}
    _, user_msg = build_prompt("report", task)
    assert "Priority:" not in user_msg


def test_build_prompt_with_none_due_date_excluded() -> None:
    """None due_date is not included in the prompt."""
    task = {"title": "Test", "due_date": None}
    _, user_msg = build_prompt("report", task)
    assert "Due:" not in user_msg


def test_build_prompt_uses_correct_agent_system_prompt() -> None:
    """Each agent name maps to the correct system prompt."""
    task = {"title": "Test"}
    for name in AGENTS:
        system, _ = build_prompt(name, task)
        assert system == AGENTS[name]


# === task_has_context() tests (AC-13) ===


def test_task_has_context_with_notes() -> None:
    """Task with notes has context."""
    assert task_has_context({"title": "T", "notes": "some notes"}) is True


def test_task_has_context_with_priority() -> None:
    """Task with priority has context."""
    assert task_has_context({"title": "T", "priority": "high"}) is True


def test_task_has_context_with_due_date() -> None:
    """Task with due_date has context."""
    assert task_has_context({"title": "T", "due_date": "2026-04-01"}) is True


def test_task_has_context_with_tags() -> None:
    """Task with tags has context."""
    assert task_has_context({"title": "T", "tags": ["work"]}) is True


def test_task_has_context_title_only_returns_false() -> None:
    """Task with only a title has no context."""
    assert task_has_context({"title": "T"}) is False


def test_task_has_context_empty_fields_returns_false() -> None:
    """Task with empty/None optional fields has no context."""
    task = {
        "title": "T",
        "notes": "",
        "priority": None,
        "due_date": None,
        "tags": [],
    }
    assert task_has_context(task) is False


# === run_agent() tests (AC-2, AC-17) ===


def _mock_message_response(text: str) -> MagicMock:
    """Create a mock Anthropic message response."""
    content_block = MagicMock()
    content_block.text = text
    message = MagicMock()
    message.content = [content_block]
    return message


def test_run_agent_returns_response_text() -> None:
    """run_agent returns the text from the API response."""
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_message_response(
        "Here are the subtasks..."
    )

    with patch("crew.agents.get_client", return_value=mock_client):
        from crew.agents import run_agent

        result = run_agent("breakdown", {"title": "Big project"})

    assert result == "Here are the subtasks..."
    mock_client.messages.create.assert_called_once()


def test_run_agent_passes_model_and_max_tokens() -> None:
    """run_agent uses MODEL and MAX_TOKENS constants."""
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_message_response(
        "ok"
    )

    with patch("crew.agents.get_client", return_value=mock_client):
        from crew.agents import run_agent

        run_agent("research", {"title": "Test"})

    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == MODEL
    assert call_kwargs["max_tokens"] == MAX_TOKENS


def test_run_agent_passes_system_and_user_message() -> None:
    """run_agent passes correct system prompt and user message."""
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_message_response(
        "ok"
    )

    with patch("crew.agents.get_client", return_value=mock_client):
        from crew.agents import run_agent

        run_agent("memo", {"title": "Summarize this"})

    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["system"] == AGENTS["memo"]
    assert call_kwargs["messages"] == [
        {"role": "user", "content": "Task: Summarize this"}
    ]


def test_run_agent_works_for_all_five_agents() -> None:
    """run_agent succeeds for each of the five agent types."""
    for agent_name in AGENTS:
        mock_client = MagicMock()
        mock_client.messages.create.return_value = (
            _mock_message_response(f"Response from {agent_name}")
        )
        with patch(
            "crew.agents.get_client", return_value=mock_client
        ):
            from crew.agents import run_agent

            result = run_agent(agent_name, {"title": "Test task"})
        assert result == f"Response from {agent_name}"


# === stream_agent() tests ===


def test_stream_agent_yields_text_chunks() -> None:
    """stream_agent yields text chunks from the streaming response."""
    mock_stream = MagicMock()
    mock_stream.text_stream = iter(["Hello ", "world", "!"])
    mock_stream.__enter__ = MagicMock(return_value=mock_stream)
    mock_stream.__exit__ = MagicMock(return_value=False)

    mock_client = MagicMock()
    mock_client.messages.stream.return_value = mock_stream

    with patch("crew.agents.get_client", return_value=mock_client):
        from crew.agents import stream_agent

        chunks = list(stream_agent("research", {"title": "Test"}))

    assert chunks == ["Hello ", "world", "!"]


def test_stream_agent_passes_model_and_max_tokens() -> None:
    """stream_agent uses MODEL and MAX_TOKENS constants."""
    mock_stream = MagicMock()
    mock_stream.text_stream = iter([])
    mock_stream.__enter__ = MagicMock(return_value=mock_stream)
    mock_stream.__exit__ = MagicMock(return_value=False)

    mock_client = MagicMock()
    mock_client.messages.stream.return_value = mock_stream

    with patch("crew.agents.get_client", return_value=mock_client):
        from crew.agents import stream_agent

        list(stream_agent("memo", {"title": "Test"}))

    call_kwargs = mock_client.messages.stream.call_args.kwargs
    assert call_kwargs["model"] == MODEL
    assert call_kwargs["max_tokens"] == MAX_TOKENS


# === CLI agent command helpers ===


def _setup(tmp_path, monkeypatch):
    """Helper: set up XDG dirs and return data_dir."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    data_dir.mkdir(parents=True)
    config_dir.mkdir(parents=True)
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)
    return data_dir


def _write(data_dir, tasks):
    (data_dir / "tasks.json").write_text(json.dumps(tasks))


def _read(data_dir):
    return json.loads((data_dir / "tasks.json").read_text())


def _mock_run_agent(return_text="Agent output here"):
    """Return a patch that mocks run_agent to return given text."""
    return patch(
        "crew.agents.run_agent", return_value=return_text
    )


# === CLI agent command tests (AC-2, AC-3, AC-4, AC-5) ===


def test_cli_agent_runs_and_prints_output(
    tmp_path, monkeypatch
) -> None:
    """crew agent <name> <ID> prints agent output and saves it."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Big project", priority="high")
    task_id = task["id"]
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Here are subtasks:\n1. Do A\n2. Do B"):
        result = runner.invoke(
            main, ["agent", "breakdown", task_id]
        )

    assert result.exit_code == 0
    assert "Here are subtasks:" in result.output

    saved = _read(data_dir)
    assert saved[0]["agent_output"] == (
        "Here are subtasks:\n1. Do A\n2. Do B"
    )


def test_cli_agent_invalid_name_rejected() -> None:
    """crew agent with invalid name shows Click error (AC-3)."""
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "invalid-name", "abc"])

    assert result.exit_code != 0
    assert "Invalid value" in result.output or "invalid" in result.output.lower()


def test_cli_agent_missing_task_shows_error(
    tmp_path, monkeypatch
) -> None:
    """crew agent with nonexistent ID prints error and exits 1 (AC-4)."""
    _setup(tmp_path, monkeypatch)

    runner = CliRunner()
    with _mock_run_agent():
        result = runner.invoke(
            main, ["agent", "research", "nonexistent"]
        )

    assert result.exit_code == 1
    assert "No task with ID 'nonexistent'" in result.output


def test_cli_agent_api_error_shows_error(
    tmp_path, monkeypatch
) -> None:
    """crew agent prints error and exits 1 on API failure (AC-5)."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="high")
    _write(data_dir, [task])

    runner = CliRunner()
    with patch(
        "crew.agents.run_agent",
        side_effect=Exception("API key missing"),
    ):
        result = runner.invoke(
            main, ["agent", "research", task["id"]]
        )

    assert result.exit_code == 1
    assert "API key missing" in result.output


# === CLI minimal-context guard tests (AC-13, AC-14) ===


def test_cli_agent_minimal_context_warns_and_prompts(
    tmp_path, monkeypatch
) -> None:
    """crew agent on title-only task warns and prompts to continue."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Bare task")  # title only, no context
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Agent result"):
        result = runner.invoke(
            main, ["agent", "research", task["id"]], input="y\n"
        )

    assert result.exit_code == 0
    assert "minimal context" in result.output.lower()
    assert "Agent result" in result.output


def test_cli_agent_minimal_context_cancel(
    tmp_path, monkeypatch
) -> None:
    """crew agent on title-only task can be cancelled at prompt."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Bare task")
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Should not appear"):
        result = runner.invoke(
            main, ["agent", "research", task["id"]], input="N\n"
        )

    assert result.exit_code == 0
    assert "Cancelled." in result.output
    assert "Should not appear" not in result.output


def test_cli_agent_yes_flag_skips_context_warning(
    tmp_path, monkeypatch
) -> None:
    """crew agent --yes on title-only task skips warning (AC-14)."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Bare task")
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Agent result"):
        result = runner.invoke(
            main, ["agent", "research", task["id"], "--yes"]
        )

    assert result.exit_code == 0
    assert "minimal context" not in result.output.lower()
    assert "Agent result" in result.output


def test_cli_agent_y_short_flag_skips_context_warning(
    tmp_path, monkeypatch
) -> None:
    """crew agent -y on title-only task skips warning."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Bare task")
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Agent result"):
        result = runner.invoke(
            main, ["agent", "research", task["id"], "-y"]
        )

    assert result.exit_code == 0
    assert "Agent result" in result.output


def test_cli_agent_rich_task_no_warning(
    tmp_path, monkeypatch
) -> None:
    """crew agent on task with context does not warn."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Rich task", priority="high", notes="Details")
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("Agent result"):
        result = runner.invoke(
            main, ["agent", "breakdown", task["id"]]
        )

    assert result.exit_code == 0
    assert "minimal context" not in result.output.lower()
    assert "Agent result" in result.output


# === Agent output overwrite test (AC-12) ===


def test_cli_agent_overwrites_previous_output(
    tmp_path, monkeypatch
) -> None:
    """Running an agent twice overwrites agent_output."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="high")
    task["agent_output"] = "Old output"
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent("New output"):
        result = runner.invoke(
            main, ["agent", "memo", task["id"]]
        )

    assert result.exit_code == 0
    saved = _read(data_dir)
    assert saved[0]["agent_output"] == "New output"


# === All five agents via CLI (AC-2) ===


@pytest.mark.parametrize("agent_name", list(AGENTS.keys()))
def test_cli_agent_all_five_agents_accepted(
    agent_name, tmp_path, monkeypatch
) -> None:
    """CLI accepts all five agent names."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="medium")
    _write(data_dir, [task])

    runner = CliRunner()
    with _mock_run_agent(f"Output from {agent_name}"):
        result = runner.invoke(
            main, ["agent", agent_name, task["id"]]
        )

    assert result.exit_code == 0
    assert f"Output from {agent_name}" in result.output
