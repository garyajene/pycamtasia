"""Tests for camtasia.cli module."""
from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from camtasia.cli import _check_cli_deps, main


RESOURCES = Path(__file__).parent.parent / 'src' / 'camtasia' / 'resources'


def _run_cli(*args: str) -> int:
    """Run CLI main(), returning the exit code (handles SystemExit)."""
    try:
        result = main(list(args))
        return result if result is not None else 0
    except SystemExit as e:
        return e.code if e.code is not None else 0


class TestCheckCliDeps:
    def test_succeeds_when_deps_installed(self):
        _check_cli_deps()

    def test_exits_when_deps_missing(self):
        with patch.dict('sys.modules', {'docopt_subcommands': None}):
            with pytest.raises(SystemExit):
                _check_cli_deps()


class TestMainNewProject:
    def test_new_project_creates_directory(self, tmp_path):
        proj = tmp_path / 'test.cmproj'
        code = _run_cli('new-project', str(proj))
        assert proj.exists()
        assert code == 0


class TestMainMediaBinLs:
    def test_lists_empty_media_bin(self, tmp_path):
        proj = tmp_path / 'test.cmproj'
        shutil.copytree(RESOURCES / 'new.cmproj', proj)
        code = _run_cli('media-bin-ls', str(proj))
        assert code == 0


class TestMainTracksLs:
    def test_lists_tracks(self, tmp_path, capsys):
        proj = tmp_path / 'test.cmproj'
        shutil.copytree(RESOURCES / 'new.cmproj', proj)
        code = _run_cli('tracks-ls', str(proj))
        assert code == 0
        captured = capsys.readouterr()
        assert 'name=' in captured.out


class TestMainTimelineMarkersLs:
    def test_lists_markers(self, tmp_path):
        proj = tmp_path / 'test.cmproj'
        shutil.copytree(RESOURCES / 'new.cmproj', proj)
        code = _run_cli('timeline-markers-ls', str(proj))
        assert code == 0
