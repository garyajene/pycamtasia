"""Tests for verified test gaps — REV-test_gaps-006,008,010,011,012."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from camtasia.timing import EDIT_RATE


RESOURCES = Path(__file__).parent.parent / 'src' / 'camtasia' / 'resources'


# ── REV-test_gaps-006: Unsupported media stream type ────────────────


class TestUnsupportedMediaStreamType:
    def test_raises_on_unknown_stream_type(self):
        from camtasia.media_bin.media_bin import _get_media_type
        with pytest.raises(ValueError, match='Unsupported media stream type'):
            _get_media_type({'kind_of_stream': 'Subtitle'})

    def test_raises_on_empty_stream_type(self):
        from camtasia.media_bin.media_bin import _get_media_type
        with pytest.raises(ValueError, match='Unsupported media stream type'):
            _get_media_type({})


# ── REV-test_gaps-008: Library error paths ──────────────────────────


class TestLibraryErrorPaths:
    def test_default_on_empty_raises(self):
        from camtasia.library.library import Libraries
        libs = Libraries()
        with pytest.raises(RuntimeError, match='No libraries exist'):
            _ = libs.default

    def test_get_missing_raises(self):
        from camtasia.library.library import Libraries
        libs = Libraries()
        with pytest.raises(KeyError, match='not found'):
            libs.get('nonexistent')


# ── REV-test_gaps-010: Save-reload roundtrip ────────────────────────


class TestSaveReloadRoundtrip:
    def test_complex_project_roundtrip(self, tmp_path):
        from camtasia.project import load_project

        proj_dir = tmp_path / 'roundtrip.cmproj'
        shutil.copytree(RESOURCES / 'new.cmproj', proj_dir)
        proj = load_project(proj_dir)

        # Add clips and markers
        track = proj.timeline.tracks[0]
        track.add_callout('Title', start_seconds=0, duration_seconds=3,
                          font_name='Arial', font_weight='Bold')
        track.add_callout('Sub', start_seconds=4, duration_seconds=2)
        proj.timeline.add_marker('chapter1', time_seconds=0.0)
        proj.timeline.add_marker('chapter2', time_seconds=4.0)

        # Save
        proj.save()

        # Reload
        reloaded = load_project(proj_dir)

        # Validate
        issues = list(reloaded.validate())
        assert issues == [], f'Validation issues after reload: {issues}'

        # Verify content survived
        clips = list(reloaded.timeline.tracks[0].clips)
        assert len(clips) >= 2
        markers = list(reloaded.timeline.markers)
        assert len(markers) >= 2


# ── REV-test_gaps-011: Screen recording set_source errors ───────────


class TestScreenRecordingSetSource:
    def test_screen_vmfile_set_source_raises(self):
        from camtasia.timeline.clips import ScreenVMFile
        data = {
            'id': 1, '_type': 'ScreenVMFile', 'src': 1,
            'start': 0, 'duration': EDIT_RATE * 10,
            'mediaStart': 0, 'mediaDuration': EDIT_RATE * 10, 'scalar': 1,
        }
        clip = ScreenVMFile(data)
        with pytest.raises(TypeError, match='Cannot change source on screen recording video'):
            clip.set_source(99)

    def test_screen_imfile_set_source_raises(self):
        from camtasia.timeline.clips import ScreenIMFile
        data = {
            'id': 2, '_type': 'ScreenIMFile', 'src': 1,
            'start': 0, 'duration': EDIT_RATE * 10,
            'mediaStart': 0, 'mediaDuration': EDIT_RATE * 10, 'scalar': 1,
        }
        clip = ScreenIMFile(data)
        with pytest.raises(TypeError, match='Cannot change source on cursor overlay'):
            clip.set_source(99)


# ── REV-test_gaps-012: Callout source_id error ─────────────────────


class TestCalloutSourceId:
    def test_callout_set_source_raises(self):
        from camtasia.timeline.clips.callout import Callout
        data = {
            'id': 3, '_type': 'Callout', 'src': 0,
            'start': 0, 'duration': EDIT_RATE * 5,
            'mediaStart': 0, 'mediaDuration': EDIT_RATE * 5, 'scalar': 1,
            'def': {'text': 'hello', 'shape': 'text'},
        }
        clip = Callout(data)
        with pytest.raises(TypeError, match='Callout clips do not have a source ID'):
            clip.set_source(99)
