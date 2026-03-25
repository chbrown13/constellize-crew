"""Tests for crew CLI commands."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from crew.cli import main


def test_version_command_shows_version() -> None:
    """crew version prints the version string."""
    runner = CliRunner()
    result = runner.invoke(main, ["version"])

    assert result.exit_code == 0
    assert "crew" in result.output
    assert "0.1.0" in result.output


def test_tui_command_launches_app() -> None:
    """crew tui creates and runs a CrewApp instance."""
    mock_app = MagicMock()
    with patch("crew.tui.CrewApp", return_value=mock_app) as mock_cls:
        runner = CliRunner()
        result = runner.invoke(main, ["tui"])

    assert result.exit_code == 0
    mock_cls.assert_called_once()
    mock_app.run.assert_called_once()


def test_main_module_invokes_cli() -> None:
    """python -m crew invokes the CLI main group."""
    with patch("crew.cli.main") as mock_main:
        import importlib

        import crew.__main__

        importlib.reload(crew.__main__)
        mock_main.assert_called()
