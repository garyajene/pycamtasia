"""Tests for camtasia.extras module — media_markers utility."""
from __future__ import annotations

from unittest.mock import MagicMock

from camtasia.extras import media_markers
from camtasia.timeline.marker import Marker


class TestMediaMarkers:
    def test_yields_marker_media_track_tuples(self):
        marker = Marker(name='m1', time=100)
        media = MagicMock()
        media.markers = [marker]
        track = MagicMock()
        track.medias = [media]
        project = MagicMock()
        project.timeline.tracks = [track]

        results = list(media_markers(project))
        assert len(results) == 1
        assert results[0] == (marker, media, track)

    def test_empty_project(self):
        project = MagicMock()
        project.timeline.tracks = []
        assert list(media_markers(project)) == []

    def test_media_with_no_markers(self):
        media = MagicMock()
        media.markers = []
        track = MagicMock()
        track.medias = [media]
        project = MagicMock()
        project.timeline.tracks = [track]
        assert list(media_markers(project)) == []

    def test_multiple_tracks_and_markers(self):
        m1 = Marker(name='a', time=10)
        m2 = Marker(name='b', time=20)
        media1 = MagicMock()
        media1.markers = [m1]
        media2 = MagicMock()
        media2.markers = [m2]
        t1 = MagicMock()
        t1.medias = [media1]
        t2 = MagicMock()
        t2.medias = [media2]
        project = MagicMock()
        project.timeline.tracks = [t1, t2]

        results = list(media_markers(project))
        assert len(results) == 2
        assert results[0][0].name == 'a'
        assert results[1][0].name == 'b'
