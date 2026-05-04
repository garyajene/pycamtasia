"""Tests for camtasia.operations.batch — using real project objects."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from camtasia.operations.batch import (
    apply_to_all_tracks,
    apply_to_clips,
    apply_to_track,
    fade_all,
    move_all,
    scale_all,
    set_opacity_all,
)


class TestApplyToClips:
    def test_calls_fn(self):
        clips = [MagicMock() for _ in range(3)]
        fn = MagicMock()
        apply_to_clips(clips, fn)
        assert fn.call_count == 3

    def test_returns_count(self):
        assert apply_to_clips([MagicMock() for _ in range(5)], lambda c: None) == 5

    def test_empty(self):
        assert apply_to_clips([], MagicMock()) == 0


class TestApplyToTrackAndTimeline:
    def test_apply_to_track(self):
        track = MagicMock()
        track.clips = [MagicMock() for _ in range(4)]
        fn = MagicMock()
        assert apply_to_track(track, fn) == 4

    def test_apply_to_all_tracks(self):
        t1, t2 = MagicMock(), MagicMock()
        t1.clips = [MagicMock(), MagicMock()]
        t2.clips = [MagicMock(), MagicMock(), MagicMock()]
        tl = MagicMock()
        tl.tracks = [t1, t2]
        fn = MagicMock()
        assert apply_to_all_tracks(tl, fn) == 5


class TestBatchWithRealClips:
    """Integration-style tests using real Project/Track/Clip objects."""

    def test_move_all_changes_translation(self, project):
        track = project.timeline.tracks[0]
        c = track.add_callout('A', start_seconds=0, duration_seconds=2)
        c.move_to(10.0, 20.0)
        move_all([c], dx=5.0, dy=-3.0)
        x, y = c.translation
        assert abs(x - 15.0) < 0.01
        assert abs(y - 17.0) < 0.01

    def test_set_opacity_all_changes_opacity(self, project):
        track = project.timeline.tracks[0]
        c = track.add_callout('B', start_seconds=0, duration_seconds=2)
        set_opacity_all([c], 0.5)
        assert abs(c.opacity - 0.5) < 0.01

    def test_fade_all_applies_fade(self, project):
        track = project.timeline.tracks[0]
        c = track.add_callout('C', start_seconds=0, duration_seconds=2)
        count = fade_all([c], fade_in=0.3, fade_out=0.7)
        assert count == 1

    def test_scale_all_sets_scale(self, project):
        track = project.timeline.tracks[0]
        c = track.add_callout('D', start_seconds=0, duration_seconds=2)
        with pytest.warns(DeprecationWarning, match='deprecated'):
            scale_all([c], 1.5)
        sx, sy = c.scale
        assert abs(sx - 1.5) < 0.01
        assert abs(sy - 1.5) < 0.01
