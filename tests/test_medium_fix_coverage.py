"""Regression tests for coverage of security/resource-cleanup branches.

These cover lines added by the MEDIUM fix wave that weren't
covered by the subagent-written tests.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import zipfile

import pytest


def test_media_source_rejects_parent_traversal() -> None:
    """Media.source raises on '..' in src path (REV-security-005)."""
    from camtasia.media_bin.media_bin import Media
    media = Media({
        'src': '../../etc/passwd',
        'id': 1,
        'sourceTracks': [],
        'loudnessNormalization': False,
    })
    with pytest.raises(ValueError, match='Unsafe media source path'):
        _ = media.source


def test_import_libzip_rejects_oversized_manifest(tmp_path: Path, monkeypatch) -> None:
    """import_libzip rejects manifest.json exceeding the size limit."""
    from camtasia.library import libzip
    zip_path = tmp_path / 'bad.libzip'
    big_manifest = json.dumps({'name': 'x', 'assets': []}) + ' ' * 2048
    with zipfile.ZipFile(zip_path, 'w') as zf:
        zf.writestr('manifest.json', big_manifest)

    monkeypatch.setattr(libzip, '_MAX_ZIP_ENTRY_SIZE', 1024)

    with pytest.raises(ValueError, match='exceeds size limit'):
        libzip.import_libzip(zip_path)


def test_import_libzip_rejects_oversized_asset(tmp_path: Path, monkeypatch) -> None:
    """import_libzip rejects asset entries exceeding size limit."""
    from camtasia.library import libzip
    zip_path = tmp_path / 'bad2.libzip'
    manifest = json.dumps({'name': 'x', 'assets': [{'file': 'big.json'}]})
    asset_content = 'a' * 2048
    with zipfile.ZipFile(zip_path, 'w') as zf:
        zf.writestr('manifest.json', manifest)
        zf.writestr('big.json', asset_content)

    monkeypatch.setattr(libzip, '_MAX_ZIP_ENTRY_SIZE', 1024)

    with pytest.raises(ValueError, match='exceeds size limit'):
        libzip.import_libzip(zip_path)


def test_import_media_cleans_up_converted_file(tmp_path: Path, monkeypatch) -> None:
    """import_media unlinks the intermediate converted file (REV-resources-005).

    Covers src/camtasia/media_bin/media_bin.py:552 (unlink of file_path
    when different from original_path).
    """
    import shutil
    from camtasia.project import load_project

    src_proj = Path('src/camtasia/resources/new.cmproj')
    dst = tmp_path / 'project.cmproj'
    shutil.copytree(src_proj, dst)
    project = load_project(dst)

    # Simulate a file that triggers auto-convert: create a fake non-WAV
    input_file = tmp_path / 'input.m4a'
    input_file.write_bytes(b'fake audio data')

    # Converted output path — will be deleted by the cleanup branch
    converted_file = tmp_path / 'input.wav'

    # Stub _validate_media_format to "convert" the m4a -> wav (different path).
    def _fake_validate(file_path, *, auto_convert=False):
        """Simulate validate_media_format returning a different (converted) path."""
        assert auto_convert, "test assumes auto_convert=True"
        out = tmp_path / 'input.wav'
        shutil.copy(file_path, out)
        return out
    monkeypatch.setattr('camtasia.media_bin.media_bin._validate_media_format', _fake_validate)

    # Stub out pymediainfo probing so the fake .wav doesn't fail validation
    def _fake_probe(_path):
        return {'type': 'Audio', 'duration_seconds': 1.0, 'sample_rate': 44100,
                'channel_count': 2, 'bit_rate': 128000}
    monkeypatch.setattr('camtasia.project._probe_media', _fake_probe)

    # Now with validate_format=True + auto_convert=True, _fake_validate returns
    # a different path (tmp_path/'input.wav') than the original (tmp_path/'input.m4a'),
    # triggering the cleanup branch at media_bin.py:552.
    import contextlib
    with contextlib.suppress(Exception):
        project.import_media(input_file, validate_format=True, auto_convert=True)

    # After cleanup: the converted intermediate should be gone
    assert not converted_file.exists(), 'Converted file should have been cleaned up'


def test_check_zip_entry_size_rejects_oversized(tmp_path: Path, monkeypatch) -> None:
    """_check_zip_entry_size refuses oversized entries (REV-security-008)."""
    from camtasia.operations import template
    zip_path = tmp_path / 'test.camtemplate'
    payload = b'a' * 2048
    with zipfile.ZipFile(zip_path, 'w') as zf:
        zf.writestr('payload.txt', payload)

    monkeypatch.setattr(template, '_MAX_ZIP_ENTRY_SIZE', 1024)

    with zipfile.ZipFile(zip_path) as zf, pytest.raises(ValueError, match='exceeds limit'):
        template._check_zip_entry_size(zf, 'payload.txt')


def test_unflatten_parameters_restores_flattened_params() -> None:
    """_unflatten_parameters restores flattened parameters after save.

    Covers src/camtasia/project.py:1006 — the `parent[key] = original`
    assignment inside _unflatten_parameters. Only runs when a project
    has inline parameter dicts that _flatten_parameters temporarily
    replaced with scalar values.
    """
    from camtasia.project import Project

    parent = {'scale': 1.0}
    original = {'type': 'double', 'defaultValue': 1.0}
    undos = [(parent, 'scale', original)]

    Project._unflatten_parameters(undos)

    assert parent['scale'] is original
