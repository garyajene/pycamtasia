"""Regression tests for api_consistency review findings."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import PropertyMock, patch
import warnings

if TYPE_CHECKING:
    from camtasia.project import Project


# ── REV-api_consistency-001: duration_formatted deprecation ──────


class TestDurationFormattedDeprecation:
    """duration_formatted should emit DeprecationWarning."""

    def test_emits_deprecation_warning(self):
        from camtasia.project import Project

        with patch.object(Project, 'duration_seconds', new_callable=PropertyMock, return_value=125.0):
            proj = object.__new__(Project)
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter('always')
                _ = proj.duration_formatted
                assert any(issubclass(x.category, DeprecationWarning) for x in w)

    def test_deprecation_message_mentions_total_duration_formatted(self):
        from camtasia.project import Project

        with patch.object(Project, 'duration_seconds', new_callable=PropertyMock, return_value=125.0):
            proj = object.__new__(Project)
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter('always')
                _ = proj.duration_formatted
                msgs = [str(x.message) for x in w if issubclass(x.category, DeprecationWarning)]
                assert any('total_duration_formatted' in m for m in msgs)


# ── REV-api_consistency-003: add_gradient_background track_name ──


class TestGradientBackgroundTrackName:
    """add_gradient_background should accept track_name like other add_* methods."""

    def test_accepts_track_name_kwarg(self, project: Project):
        project.add_gradient_background(duration_seconds=5.0, track_name='BG')
        assert 'BG' in [t.name for t in project.timeline.tracks]

    def test_default_track_name_is_background(self, project: Project):
        project.add_gradient_background(duration_seconds=5.0)
        assert 'Background' in [t.name for t in project.timeline.tracks]


# ── REV-api_consistency-005: color parameter consistency ─────────


class TestColorParameterConsistency:
    """All color params should accept RGBA float 4-tuples."""

    def test_add_title_card_accepts_rgba_4tuple(self, project: Project):
        clip = project.add_title_card('Test', font_color=(1.0, 0.0, 0.0, 0.5))
        assert clip is not None

    def test_add_subtitle_track_accepts_rgba_4tuple(self, project: Project):
        clips = project.add_subtitle_track(
            [(0.0, 2.0, 'Sub')], font_color=(0.0, 1.0, 0.0, 0.8),
        )
        assert len(clips) == 1

    def test_add_caption_accepts_rgba_4tuple(self, project: Project):
        clip = project.add_caption('Cap', 0.0, 2.0, font_color=(0.0, 0.0, 1.0, 1.0))
        assert clip is not None

    def test_track_add_lower_third_accepts_float_rgba(self, project: Project):
        track = project.timeline.get_or_create_track('LT')
        group = track.add_lower_third(
            'Name', 'Title', 0.0, 5.0,
            title_color=(1.0, 0.0, 0.0, 1.0),
        )
        assert group is not None

    def test_track_add_lower_third_int_rgba_warns(self, project: Project):
        track = project.timeline.get_or_create_track('LT')
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            track.add_lower_third(
                'Name', 'Title', 0.0, 5.0,
                title_color=(255, 0, 0, 255),
            )
            assert any(issubclass(x.category, DeprecationWarning) for x in w)


# ── REV-api_consistency-006: Project.add_lower_third rename ──────


class TestProjectAddSimpleLowerThird:
    """Project.add_lower_third should be renamed to add_simple_lower_third."""

    def test_add_simple_lower_third_exists(self, project: Project):
        assert hasattr(project, 'add_simple_lower_third')

    def test_old_name_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.add_lower_third('Title')
            assert any(issubclass(x.category, DeprecationWarning) for x in w)

    def test_add_simple_lower_third_works(self, project: Project):
        clip = project.add_simple_lower_third('Title', subtitle_text='Sub')
        assert clip is not None


# ── REV-api_consistency-008: voiceover_sequence deprecation ──────


class TestVoiceoverSequenceDeprecation:
    """add_voiceover_sequence should emit DeprecationWarning."""

    def test_emits_deprecation_warning(self, project: Project):
        fixtures = Path(__file__).parent / 'fixtures'
        wav = fixtures / 'empty.wav'
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.add_voiceover_sequence([wav])
            assert any(
                issubclass(x.category, DeprecationWarning)
                and 'add_voiceover_sequence_v2' in str(x.message)
                for x in w
            )


# ── REV-api_consistency-002: MediaType UPPER_SNAKE_CASE ──────────


class TestMediaTypeUpperSnakeCase:
    """MediaType should have UPPER_SNAKE_CASE canonical members."""

    def test_upper_snake_case_members_exist(self):
        from camtasia.types import MediaType
        assert MediaType.VIDEO == 0
        assert MediaType.IMAGE == 1
        assert MediaType.AUDIO == 2

    def test_pascal_case_aliases_still_work(self):
        from camtasia.types import MediaType
        assert MediaType.Video is MediaType.VIDEO
        assert MediaType.Image is MediaType.IMAGE
        assert MediaType.Audio is MediaType.AUDIO


# ── REV-api_consistency-004: import_and_convert_audio return type ─


def test_import_and_convert_audio_return_annotation():
    """import_and_convert_audio should declare -> Media, not -> Any."""
    import typing

    from camtasia.media_bin.media_bin import Media
    from camtasia.project import Project

    hints = typing.get_type_hints(Project.import_and_convert_audio)
    assert hints['return'] is Media


# ── REV-api_consistency-007: find_media_by_suffix deprecation ────


class TestFindMediaBySuffixDeprecation:
    """find_media_by_suffix should emit DeprecationWarning."""

    def test_emits_deprecation_warning(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.find_media_by_suffix('.png')
            assert any(
                issubclass(x.category, DeprecationWarning)
                and 'find_media_by_extension' in str(x.message)
                for x in w
            )


# ── REV-api_consistency-009: track-not-found raises KeyError ─────


class TestTrackNotFoundRaisesKeyError:
    """All track-by-name methods should raise KeyError on missing track."""

    def test_remove_track_by_name_raises(self, project: Project):
        import pytest
        with pytest.raises(KeyError):
            project.remove_track_by_name('NoSuchTrack')

    def test_mute_track_raises(self, project: Project):
        import pytest
        with pytest.raises(KeyError):
            project.mute_track('NoSuchTrack')

    def test_solo_track_raises(self, project: Project):
        import pytest
        with pytest.raises(KeyError):
            project.solo_track('NoSuchTrack')


# ── REV-api_consistency-010: total_duration_seconds deprecation ──


def test_total_duration_seconds_emits_deprecation(project: Project):
    """Project.total_duration_seconds() should emit DeprecationWarning."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        project.total_duration_seconds()
        assert any(
            issubclass(x.category, DeprecationWarning)
            and 'duration_seconds' in str(x.message)
            for x in w
        )


# ── REV-api_consistency-012: info() deprecated, statistics() canonical ──


class TestInfoDeprecation:
    """info() should emit DeprecationWarning and statistics() should have all fields."""

    def test_info_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.info()
            assert any(
                issubclass(x.category, DeprecationWarning)
                and 'statistics' in str(x.message)
                for x in w
            )

    def test_statistics_has_info_fields(self, project: Project):
        stats = project.statistics()
        for key in ('file_path', 'version', 'frame_rate', 'sample_rate',
                     'authoring_client', 'has_screen_recording', 'validation_issues'):
            assert key in stats, f'statistics() missing key: {key}'


# ── REV-api_consistency-013: remove_orphaned_media returns list[int] ──


def test_remove_orphaned_media_returns_list(project: Project):
    """remove_orphaned_media should return list of removed IDs, not int."""
    result = project.remove_orphaned_media()
    assert isinstance(result, list)


# ── REV-api_consistency-014: diff method renames ─────────────────


class TestDiffMethodRenames:
    """diff() → diff_fields(), diff_from() → diff_patch()."""

    def test_diff_fields_exists(self, project: Project):
        assert hasattr(project, 'diff_fields')

    def test_diff_patch_exists(self, project: Project):
        assert hasattr(project, 'diff_patch')

    def test_diff_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.diff(project)
            assert any(issubclass(x.category, DeprecationWarning) for x in w)

    def test_diff_from_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.diff_from(project)
            assert any(issubclass(x.category, DeprecationWarning) for x in w)


# ── REV-api_consistency-015: batch operation naming ──────────────


class TestBatchOperationRenames:
    """scale_all → scale_to_all, move_all → move_by_all."""

    def test_scale_to_all_exists(self):
        from camtasia.operations.batch import scale_to_all
        assert callable(scale_to_all)

    def test_move_by_all_exists(self):
        from camtasia.operations.batch import move_by_all
        assert callable(move_by_all)

    def test_scale_all_emits_deprecation(self):
        from camtasia.operations.batch import scale_all
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            scale_all([], 1.0)
            assert any(issubclass(x.category, DeprecationWarning) for x in w)

    def test_move_all_emits_deprecation(self):
        from camtasia.operations.batch import move_all
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            move_all([], dx=1.0)
            assert any(issubclass(x.category, DeprecationWarning) for x in w)


# ── REV-api_consistency-017: add_title_card keyword-only ─────────


def test_add_title_card_config_params_keyword_only():
    """add_title_card config params after duration_seconds must be keyword-only."""
    import inspect

    from camtasia.project import Project
    sig = inspect.signature(Project.add_title_card)
    params = list(sig.parameters.values())
    # Find the * separator — params after it should be KEYWORD_ONLY
    kw_only = [p.name for p in params if p.kind == inspect.Parameter.KEYWORD_ONLY]
    assert 'track_name' in kw_only
    assert 'font_size' in kw_only
    assert 'fade_seconds' in kw_only


# ── REV-api_consistency-019: add_section_divider start_seconds ───


class TestSectionDividerStartSeconds:
    """add_section_divider should use start_seconds, not at_seconds."""

    def test_start_seconds_works(self, project: Project):
        clip = project.add_section_divider('Test', start_seconds=5.0)
        assert clip is not None

    def test_at_seconds_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.add_section_divider('Test', at_seconds=5.0)
            assert any(
                issubclass(x.category, DeprecationWarning)
                and 'start_seconds' in str(x.message)
                for x in w
            )

    def test_missing_start_seconds_raises(self, project: Project):
        import pytest
        with pytest.raises(TypeError, match='start_seconds'):
            project.add_section_divider('Test')


# ── REV-api_consistency-020: validate_and_report → validation_report ──


class TestValidationReportRename:
    """validate_and_report → validation_report."""

    def test_validation_report_exists(self, project: Project):
        result = project.validation_report()
        assert isinstance(result, str)

    def test_validate_and_report_emits_deprecation(self, project: Project):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            project.validate_and_report()
            assert any(
                issubclass(x.category, DeprecationWarning)
                and 'validation_report' in str(x.message)
                for x in w
            )
