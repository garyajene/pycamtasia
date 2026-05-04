"""Tests for camtasia.app_validation — Camtasia open-in-app integration harness."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from camtasia.app_validation import camtasia_validate
from camtasia.timing import seconds_to_ticks as _s2t
from camtasia.validation import (
    _check_edit_rate,
    _check_group_required_fields,
    _check_source_bin_ids,
    _get_tracks,
    validate_all,
)


@pytest.fixture
def fake_project(tmp_path):
    proj = tmp_path / 'demo.cmproj'
    proj.mkdir()
    return proj


def _run_validate(fake_project, *, log_content='', timeout_seconds=15):
    """Run camtasia_validate with only subprocess mocked (real file I/O)."""
    mock_proc = MagicMock()
    mock_proc.wait.return_value = 0
    with patch('camtasia.app_validation.subprocess') as mock_sub, \
         patch('camtasia.app_validation.time'):
        mock_sub.Popen.return_value = mock_proc
        mock_sub.DEVNULL = -1
        # Write log content to the real temp file that camtasia_validate creates
        original_open = open

        def _patched_open(path, mode='r', *a, **kw):
            f = original_open(path, mode, *a, **kw)
            if 'w' in mode and str(path).endswith('.log'):
                pass  # let it create the file
            return f

        # We need to intercept the log file write. Since camtasia_validate
        # uses a real NamedTemporaryFile + reads it back, we patch read_text
        # on the specific Path to return our desired log content.
        with patch('camtasia.app_validation.Path.read_text', return_value=log_content):
            result = camtasia_validate(fake_project, timeout_seconds=timeout_seconds)
        return result, mock_sub


class TestCamtasiaValidateSuccess:
    def test_returns_success_on_clean_log(self, fake_project):
        result, _ = _run_validate(fake_project, log_content='normal startup output\n')
        assert result.success is True
        assert result.exception_count == 0
        assert result.project_path == fake_project


class TestCamtasiaValidateWithExceptions:
    def test_detects_exceptions_in_log(self, fake_project):
        log = 'line1\nEXCEPTION in module foo\nAbort trap: 6\nEXCEPTION again\n'
        result, _ = _run_validate(fake_project, log_content=log)
        assert result.success is False
        assert result.exception_count == 3  # 2 EXCEPTION + 1 Abort


class TestCamtasiaValidateRemovesAutosave:
    def test_removes_autosave_file(self, tmp_path):
        proj = tmp_path / 'demo.cmproj'
        proj.mkdir()
        autosave = tmp_path / '~demo.cmproj'
        autosave.touch()
        _run_validate(proj, log_content='')
        assert not autosave.exists()


class TestCamtasiaValidateKillsExisting:
    def test_calls_pkill_before_launch(self, fake_project):
        _, mock_sub = _run_validate(fake_project, log_content='')
        first_call = mock_sub.run.call_args_list[0]
        assert first_call.args[0] == ['pkill', '-f', 'Camtasia']
        mock_sub.Popen.assert_called_once()


class TestCamtasiaValidateCustomTimeout:
    def test_respects_custom_timeout(self, fake_project):
        with patch('camtasia.app_validation.subprocess') as mock_sub, \
             patch('camtasia.app_validation.time') as mock_time, \
             patch('camtasia.app_validation.Path.read_text', return_value=''):
            mock_sub.Popen.return_value = MagicMock()
            mock_sub.DEVNULL = -1
            camtasia_validate(fake_project, timeout_seconds=30)
        from unittest.mock import call
        assert mock_time.sleep.call_args_list == [call(2), call(30)]


_S1_VAL = _s2t(1.0)
_S10_VAL = _s2t(10.0)


class TestValidationEdgeCases:
    def test_get_tracks_empty_scenes(self):
        assert _get_tracks({'timeline': {'sceneTrack': {'scenes': []}}}) == []

    def test_check_edit_rate_missing(self):
        issues = _check_edit_rate({})
        assert any('missing' in str(i) for i in issues)

    def test_check_edit_rate_wrong(self):
        issues = _check_edit_rate({'editRate': 12345})
        assert any('expected' in str(i) for i in issues)

    def test_duplicate_source_bin_ids(self):
        issues = _check_source_bin_ids({'sourceBin': [{'id': 1, 'src': 'a'}, {'id': 1, 'src': 'b'}]})
        assert any('Duplicate' in str(i) for i in issues)

    def test_validate_all_negative_start(self):
        data = {
            'version': '9.0',
            'editRate': 705600000,
            'sourceBin': [],
            'timeline': {
                'sceneTrack': {
                    'scenes': [{
                        'csml': {
                            'tracks': [{
                                'trackIndex': 0,
                                'medias': [{
                                    '_type': 'VMFile', 'id': 1, 'start': -100, 'duration': _S1_VAL,
                                    'mediaDuration': _S1_VAL, 'mediaStart': 0, 'scalar': 1,
                                    'parameters': {}, 'effects': [], 'metadata': {},
                                }],
                            }],
                        }
                    }]
                },
                'parameters': {},
                'trackAttributes': [{}],
            },
        }
        issues = validate_all(data)
        assert any('negative start' in str(i) for i in issues)

    def test_validate_all_zero_duration(self):
        data = {
            'version': '9.0',
            'editRate': 705600000,
            'sourceBin': [],
            'timeline': {
                'sceneTrack': {
                    'scenes': [{
                        'csml': {
                            'tracks': [{
                                'trackIndex': 0,
                                'medias': [{
                                    '_type': 'VMFile', 'id': 1, 'start': 0, 'duration': 0,
                                    'mediaDuration': 0, 'mediaStart': 0, 'scalar': 1,
                                    'parameters': {}, 'effects': [], 'metadata': {},
                                }],
                            }],
                        }
                    }]
                },
                'parameters': {},
                'trackAttributes': [{}],
            },
        }
        issues = validate_all(data)
        assert any('duration' in str(i).lower() for i in issues)

    def test_validate_all_scalar_mismatch(self):
        data = {
            'version': '9.0',
            'editRate': 705600000,
            'sourceBin': [],
            'timeline': {
                'sceneTrack': {
                    'scenes': [{
                        'csml': {
                            'tracks': [{
                                'trackIndex': 0,
                                'medias': [{
                                    '_type': 'VMFile', 'id': 1, 'start': 0, 'duration': _S10_VAL,
                                    'mediaDuration': 99999, 'mediaStart': 0, 'scalar': '1/2',
                                    'parameters': {}, 'effects': [], 'metadata': {},
                                }],
                            }],
                        }
                    }]
                },
                'parameters': {},
                'trackAttributes': [{}],
            },
        }
        issues = validate_all(data)
        assert any('mediaDuration' in str(i) or 'scalar' in str(i) for i in issues)

    def test_validate_all_group_missing_metadata(self):
        data = {
            'version': '9.0',
            'editRate': 705600000,
            'sourceBin': [],
            'timeline': {
                'sceneTrack': {
                    'scenes': [{
                        'csml': {
                            'tracks': [{
                                'trackIndex': 0,
                                'medias': [{
                                    '_type': 'Group', 'id': 1, 'start': 0, 'duration': _S10_VAL,
                                    'mediaDuration': _S10_VAL, 'mediaStart': 0, 'scalar': 1,
                                    'parameters': {}, 'effects': [],
                                    'tracks': [{'trackIndex': 0, 'medias': []}],
                                }],
                            }],
                        }
                    }]
                },
                'parameters': {},
                'trackAttributes': [{}],
            },
        }
        issues = validate_all(data)
        assert any('metadata' in str(i) for i in issues)


class TestVersionParsing:
    def _data_with_version(self, version_str):
        return {
            'version': version_str,
            'editRate': 705600000,
            'sourceBin': [],
            'timeline': {
                'sceneTrack': {
                    'scenes': [{
                        'csml': {
                            'tracks': [{
                                'trackIndex': 0,
                                'medias': [{
                                    '_type': 'Group', 'id': 1, 'start': 0,
                                    'duration': _s2t(10.0),
                                    'mediaDuration': _s2t(10.0), 'mediaStart': 0,
                                    'scalar': 1, 'parameters': {}, 'effects': [],
                                    'metadata': {},
                                    'tracks': [{'trackIndex': 0, 'medias': []}],
                                }],
                            }],
                        }
                    }]
                },
                'parameters': {},
                'trackAttributes': [{}],
            },
        }

    def test_multi_part_version_does_not_crash(self):
        issues = _check_group_required_fields(self._data_with_version('10.0.1'))
        assert isinstance(issues, list)

    def test_major_version_10_checks_color_attribute(self):
        issues = _check_group_required_fields(self._data_with_version('10.0.1'))
        assert any('colorAttribute' in str(i) for i in issues)

    def test_simple_version_still_works(self):
        issues = _check_group_required_fields(self._data_with_version('9'))
        assert isinstance(issues, list)

    def test_garbage_version_defaults_to_zero(self):
        issues = _check_group_required_fields(self._data_with_version('not-a-version'))
        assert isinstance(issues, list)


class TestSourceBinMissingId:
    def test_missing_id_flagged_as_error(self):
        data = {
            "sourceBin": [
                {"id": 1, "src": "good.wav"},
                {"src": "missing_id.wav"},
            ],
        }
        issues = _check_source_bin_ids(data)
        errors = [i for i in issues if i.level == 'error']
        assert len(errors) == 1
        assert 'missing id' in errors[0].message.lower()
        assert 'missing_id.wav' in errors[0].message

    def test_missing_id_no_src(self):
        data = {"sourceBin": [{"rect": [0, 0, 0, 0]}]}
        issues = _check_source_bin_ids(data)
        errors = [i for i in issues if i.level == 'error']
        assert len(errors) == 1
        assert '<no src>' in errors[0].message
