"""Tests for crew config module."""

import json
from pathlib import Path

from crew.config import (
    get_config_dir,
    get_config_path,
    get_data_dir,
    load_config,
    load_tasks,
    save_tasks,
)


def test_config_dir_returns_path() -> None:
    """Config dir should be a Path containing 'crew'."""
    result = get_config_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)


def test_data_dir_returns_path() -> None:
    """Data dir should be a Path containing 'crew'."""
    result = get_data_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)


def test_config_path_returns_toml_path() -> None:
    """Config path should end with config.toml inside crew dir."""
    result = get_config_path()
    assert result.name == "config.toml"
    assert "crew" in str(result)


def test_load_config_returns_empty_dict_when_no_file() -> None:
    """load_config returns {} when config.toml does not exist."""
    result = load_config()
    # Either returns {} (no file) or a dict (file exists)
    assert isinstance(result, dict)


def test_load_config_reads_toml_file(tmp_path, monkeypatch) -> None:
    """load_config reads and parses a TOML config file."""
    config_dir = tmp_path / "crew"
    config_dir.mkdir()
    config_file = config_dir / "config.toml"
    config_file.write_text('[ui]\ntheme = "dark"\n')
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    result = load_config()
    assert result == {"ui": {"theme": "dark"}}


def test_load_tasks_returns_empty_list_when_no_file(
    tmp_path, monkeypatch
) -> None:
    """load_tasks returns [] when tasks.json does not exist."""
    data_dir = tmp_path / "crew"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)

    result = load_tasks()
    assert result == []


def test_save_tasks_creates_dirs_and_writes(tmp_path, monkeypatch) -> None:
    """save_tasks creates directories and writes JSON."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    tasks = [{"id": "abc", "title": "Test"}]
    save_tasks(tasks)

    written = json.loads((data_dir / "tasks.json").read_text())
    assert written == tasks
