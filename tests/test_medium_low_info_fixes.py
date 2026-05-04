"""Tests for MEDIUM/LOW/INFO review findings (error_handling, edge_cases, fuzz)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
import warnings

import pytest

from camtasia.color import RGBA
from camtasia.operations.batch import apply_to_clips
from camtasia.operations.merge import merge_tracks
from camtasia.timeline.captions import (
    extend_dynamic_caption,
    save_dynamic_caption_preset,
)
from camtasia.timeline.markers import MarkerList
from camtasia.timeline.transitions import TransitionList
from camtasia.timing import (
    EDIT_RATE,
    parse_scalar,
    seconds_to_ticks,
    speed_to_scalar,
)

RESOURCES = Path(__file__).resolve().parents[1] / "src" / "camtasia" / "resources"


# ── REV-edge_cases-010: seconds_to_ticks rejects inf/NaN ──


class TestSecondsToTicksValidation:
    def test_nan_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            seconds_to_ticks(float("nan"))

    def test_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            seconds_to_ticks(float("inf"))

    def test_neg_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            seconds_to_ticks(float("-inf"))

    def test_normal_ok(self) -> None:
        assert seconds_to_ticks(1.0) == EDIT_RATE


# ── REV-fuzz-010: parse_scalar rejects inf ──


class TestParseScalarInf:
    def test_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid scalar"):
            parse_scalar(float("inf"))

    def test_neg_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid scalar"):
            parse_scalar(float("-inf"))

    def test_nan_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid scalar"):
            parse_scalar(float("nan"))


# ── REV-fuzz-006: speed_to_scalar rejects inf ──


class TestSpeedToScalarInf:
    def test_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            speed_to_scalar(float("inf"))

    def test_nan_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            speed_to_scalar(float("nan"))


# ── REV-edge_cases-011: parse_scalar warns on zero rounding ──


class TestParseScalarZeroRounding:
    def test_tiny_float_warns(self) -> None:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            result = parse_scalar(1e-15)
        assert result == 0
        assert any("rounded to 0" in str(x.message) for x in w)


# ── REV-edge_cases-004: RGBA.from_floats handles inf/NaN ──


class TestRGBAFromFloatsEdgeCases:
    def test_nan_raises(self) -> None:
        with pytest.raises(ValueError, match="NaN"):
            RGBA.from_floats(float("nan"), 0.5, 0.5, 1.0)

    def test_inf_clamps_to_255(self) -> None:
        c = RGBA.from_floats(float("inf"), 0.5, 0.5, 1.0)
        assert c.red == 255

    def test_neg_inf_clamps_to_0(self) -> None:
        c = RGBA.from_floats(float("-inf"), 0.5, 0.5, 1.0)
        assert c.red == 0


# ── REV-edge_cases-005: TransitionList.add rejects zero/negative duration ──


class TestTransitionDurationValidation:
    def test_zero_duration_raises(self) -> None:
        tl = TransitionList({"transitions": []})
        with pytest.raises(ValueError, match="duration_ticks must be positive"):
            tl.add("Fade", 1, 2, 0)

    def test_negative_duration_raises(self) -> None:
        tl = TransitionList({"transitions": []})
        with pytest.raises(ValueError, match="duration_ticks must be positive"):
            tl.add("Fade", 1, 2, -100)

    def test_positive_duration_ok(self) -> None:
        tl = TransitionList({"transitions": []})
        t = tl.add("Fade", 1, 2, EDIT_RATE)
        assert t.duration == EDIT_RATE


# ── REV-edge_cases-006: MarkerList.add validates inputs ──


class TestMarkerAddValidation:
    def _data(self) -> dict[str, Any]:
        return {"parameters": {"toc": {"type": "string", "keyframes": []}}}

    def test_negative_time_raises(self) -> None:
        ml = MarkerList(self._data())
        with pytest.raises(ValueError, match="non-negative"):
            ml.add("m", -1)

    def test_empty_name_raises(self) -> None:
        ml = MarkerList(self._data())
        with pytest.raises(ValueError, match="empty"):
            ml.add("", 100)

    def test_null_byte_raises(self) -> None:
        ml = MarkerList(self._data())
        with pytest.raises(ValueError, match="null"):
            ml.add("a\x00b", 100)

    def test_valid_marker_ok(self) -> None:
        ml = MarkerList(self._data())
        m = ml.add("ok", 100)
        assert m.name == "ok"


# ── REV-error_handling-009: MarkerList uses KeyError for not-found ──


class TestMarkerKeyError:
    def _data(self, *names: str) -> dict[str, Any]:
        kfs = [{"time": i * 100, "endTime": i * 100, "value": n, "duration": 0} for i, n in enumerate(names)]
        return {"parameters": {"toc": {"type": "string", "keyframes": kfs}}}

    def test_rename_raises_key_error(self) -> None:
        ml = MarkerList(self._data("A"))
        with pytest.raises(KeyError):
            ml.rename("X", "Y")

    def test_move_raises_key_error(self) -> None:
        ml = MarkerList(self._data("A"))
        with pytest.raises(KeyError):
            ml.move(999, 0)

    def test_remove_by_name_raises_key_error(self) -> None:
        ml = MarkerList(self._data("A"))
        with pytest.raises(KeyError):
            ml.remove_by_name("X")

    def test_move_negative_new_time_raises(self) -> None:
        ml = MarkerList(self._data("A"))
        with pytest.raises(ValueError, match="non-negative"):
            ml.move(0, -1)


# ── REV-edge_cases-008: extend_dynamic_caption validates duration ──


class TestExtendDynamicCaptionValidation:
    def test_zero_duration_raises(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            extend_dynamic_caption({"duration": EDIT_RATE}, 0.0)

    def test_negative_duration_raises(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            extend_dynamic_caption({"duration": EDIT_RATE}, -1.0)

    def test_nan_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            extend_dynamic_caption({"duration": EDIT_RATE}, float("nan"))

    def test_inf_raises(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            extend_dynamic_caption({"duration": EDIT_RATE}, float("inf"))


# ── REV-edge_cases-009: save_dynamic_caption_preset rejects empty name ──


class TestSavePresetEmptyName:
    def test_empty_name_raises(self, tmp_path: Path) -> None:
        from camtasia.timeline.captions import DynamicCaptionStyle

        style = DynamicCaptionStyle(name="test")
        with pytest.raises(ValueError, match="empty"):
            save_dynamic_caption_preset(style, "", presets_dir=tmp_path)

    def test_whitespace_name_raises(self, tmp_path: Path) -> None:
        from camtasia.timeline.captions import DynamicCaptionStyle

        style = DynamicCaptionStyle(name="test")
        with pytest.raises(ValueError, match="empty"):
            save_dynamic_caption_preset(style, "   ", presets_dir=tmp_path)


# ── REV-error_handling-007: merge_tracks validates offset_seconds ──


class TestMergeTracksValidation:
    def test_negative_offset_raises(self, project) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            merge_tracks(project, project, offset_seconds=-1.0)


# ── REV-error_handling-010: apply_to_clips wraps callback errors ──


class TestApplyToClipsErrorHandling:
    def test_callback_error_wrapped(self) -> None:
        clips = [MagicMock(id=i) for i in range(3)]
        clips[1].side_effect = None  # first succeeds

        def bad_fn(clip: Any) -> None:
            if clip.id == 1:
                raise RuntimeError("boom")

        with pytest.raises(RuntimeError, match="Callback failed on clip 1"):
            apply_to_clips(clips, bad_fn)


# ── REV-error_handling-008: EDL export warns on missing media ──


class TestEdlMissingMediaWarning:
    def test_warns_on_missing_media(self, project, tmp_path: Path) -> None:
        from camtasia.export.edl import export_edl

        track = project.timeline.tracks[0]
        track.add_clip("AMFile", 9999, start=0, duration=EDIT_RATE)
        out = tmp_path / "test.edl"
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            export_edl(project, out)
        warned = [x for x in w if "9999" in str(x.message)]
        assert len(warned) >= 1


# ── REV-error_handling-012: export_audio warns on empty solo_track ──


class TestExportAudioSoloTrackWarning:
    def test_warns_on_nonexistent_track(self, project, tmp_path: Path) -> None:
        from camtasia.export.audio import export_audio

        out = tmp_path / "audio.csv"
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            export_audio(project, out, solo_track="nonexistent_track_xyz")
        warned = [x for x in w if "nonexistent_track_xyz" in str(x.message)]
        assert len(warned) >= 1


# ── REV-error_handling-016: UnifiedMedia.audio improved error message ──


class TestUnifiedMediaAudioMessage:
    def test_error_suggests_alternative(self) -> None:
        from camtasia.timeline.clips.unified import UnifiedMedia

        data: dict[str, Any] = {
            "_type": "UnifiedMedia",
            "id": 1,
            "start": 0,
            "duration": EDIT_RATE,
            "video": {"_type": "VMFile", "id": 2, "src": 0, "start": 0, "duration": EDIT_RATE,
                       "trackNumber": 0, "attributes": {"ident": ""}},
        }
        clip = UnifiedMedia(data)
        with pytest.raises(AttributeError, match=r"track\.add_audio"):
            _ = clip.audio


# ── REV-fuzz-003: save() handles deep nesting without RecursionError ──


class TestDeepNestingSave:
    def test_500_deep_nesting_saves(self, project) -> None:
        nested: Any = "leaf"
        for _ in range(500):
            nested = {"a": nested}
        project._data.setdefault("metadata", {})["deep"] = nested
        project.save()  # should not raise RecursionError


# ── REV-fuzz-004: save() raises on NaN ──


class TestSaveNaNRaises:
    def test_nan_raises_value_error(self, project) -> None:
        project._data["someField"] = float("nan")
        with pytest.raises(ValueError, match="NaN"):
            project.save()


# ── REV-fuzz-008: negative trackIndex warns ──


class TestNegativeTrackIndex:
    def test_negative_track_index_warns(self) -> None:
        from camtasia.timeline.track import Track

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            Track({}, {"trackIndex": -1, "medias": []})
        warned = [x for x in w if "negative trackIndex" in str(x.message)]
        assert len(warned) == 1


# ── REV-error_handling-014: import_libzip validates manifest ──


class TestImportLibzipManifestValidation:
    def test_missing_assets_key_raises(self, tmp_path: Path) -> None:
        import zipfile

        from camtasia.library.libzip import import_libzip

        zpath = tmp_path / "bad.libzip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("manifest.json", json.dumps({"no_assets": True}))
        with pytest.raises(ValueError, match=r"assets.*must be a list"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import_libzip(zpath)

    def test_asset_missing_file_key_raises(self, tmp_path: Path) -> None:
        import zipfile

        from camtasia.library.libzip import import_libzip

        zpath = tmp_path / "bad.libzip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("manifest.json", json.dumps({"assets": [{"no_file": True}]}))
        with pytest.raises(ValueError, match="missing 'file' key"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import_libzip(zpath)

    def test_asset_missing_name_key_raises(self, tmp_path: Path) -> None:
        import zipfile

        from camtasia.library.libzip import import_libzip

        zpath = tmp_path / "bad.libzip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("manifest.json", json.dumps({"assets": [{"file": "a.json"}]}))
            zf.writestr("a.json", json.dumps({"kind": "effect"}))
        with pytest.raises(ValueError, match="missing 'name' key"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import_libzip(zpath)


# ── REV-error_handling-013: slide_import preserves traceback ──


class TestSlideImportTraceback:
    def test_from_exc_preserves_cause(self) -> None:
        from unittest.mock import patch

        with patch.dict("sys.modules", {"pptx": None}):
            import importlib

            import camtasia.builders.slide_import as mod

            importlib.reload(mod)
            try:
                with pytest.raises(ImportError, match="python-pptx"):
                    mod._extract_slides_as_images(Path("/fake.pptx"), Path("/fake"))
            finally:
                importlib.reload(mod)
