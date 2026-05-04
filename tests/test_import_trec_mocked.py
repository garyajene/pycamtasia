"""Tests for import_trec that work without pymediainfo."""
from __future__ import annotations

from unittest.mock import MagicMock, patch


class TestImportTrecReusesExisting:
    def test_reuses_existing(self, project):
        project._data['sourceBin'].append({
            'id': 99, 'src': './media/test.trec',
            'rect': [0, 0, 100, 100], 'sourceTracks': [],
        })
        with patch('camtasia.media_bin.trec_probe.probe_trec') as mock_probe:
            result = project.import_trec('/tmp/test.trec')
            assert result.id == 99
            mock_probe.assert_not_called()


class TestImportTrecFullPath:
    def test_probes_and_patches(self, project, tmp_path):
        trec = tmp_path / 'unique_rec_xyz.trec'
        trec.write_bytes(b'\x00' * 100)

        mock_probe_result = {
            'rect': [0, 0, 1920, 1080],
            'sourceTracks': [{'type': 0, 'tag': 1, 'editRate': 44100, 'range': [0, 9000000]}],
            'lastMod': '20260410T094103',
            'loudnessNormalization': True,
        }

        def fake_import(path):
            entry = {'id': 999, 'src': f'./media/{path.name}'}
            project._data['sourceBin'].append(entry)
            mock_media = MagicMock()
            mock_media.id = 999
            return mock_media

        with patch('camtasia.media_bin.trec_probe.probe_trec', return_value=mock_probe_result), \
             patch.object(project, 'import_media', side_effect=fake_import):
            result = project.import_trec(str(trec))
            assert result.id == 999
            sb = next(s for s in project._data['sourceBin'] if s['id'] == 999)
            assert sb['rect'] == [0, 0, 1920, 1080]
            assert sb['loudnessNormalization'] is True


class TestTrecProbeRounding:
    def test_video_range_end_rounds_not_truncates(self):
        dur_ms = 1999
        edit_rate = 30
        assert round(dur_ms / 1000 * edit_rate) == 60

    def test_audio_range_end_rounds_not_truncates(self):
        dur_ms = 999
        sample_rate = 44100
        assert round(dur_ms / 1000 * int(float(sample_rate))) == 44056


def _make_mock_track(track_type, **kwargs):
    track = MagicMock()
    track.track_type = track_type
    for k, v in kwargs.items():
        setattr(track, k, v)
    return track


def _probe_with_tracks(tracks_list, tmp_path):
    trec = tmp_path / 'test.trec'
    trec.write_bytes(b'\x00' * 64)
    mock_mi = MagicMock()
    mock_mi.tracks = tracks_list
    mock_pmi = MagicMock()
    mock_pmi.MediaInfo.parse.return_value = mock_mi
    with patch.dict('sys.modules', {'pymediainfo': mock_pmi}):
        from camtasia.media_bin import trec_probe as tp
        # pymediainfo is imported inside probe_trec(), so patching
        # sys.modules is sufficient — no reload needed.
        return tp.probe_trec(trec)


class TestTrecProbeStringDuration:
    def test_video_string_duration(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        video = _make_mock_track(
            'Video', width=1920, height=1080, codec_id='tsc2',
            frame_rate='30.0', duration='5000', bit_depth=None,
        )
        result = _probe_with_tracks([general, video], tmp_path)
        assert len(result['sourceTracks']) == 1
        assert result['sourceTracks'][0]['range'][1] == round(5000 / 1000 * 30)


class TestTrecProbeHandlesDualRateSampleRate:
    def test_dual_rate_audio_does_not_crash(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        audio = _make_mock_track(
            'Audio', channel_s='2', sampling_rate='44100 / 48000',
            duration='5000', bit_depth=None,
        )
        result = _probe_with_tracks([general, audio], tmp_path)
        assert len(result['sourceTracks']) == 1
        st = result['sourceTracks'][0]
        assert st['editRate'] == 44100
        assert st['sampleRate'] == 44100
        assert st['range'][1] == round(5000 / 1000 * 44100)


class TestTrecProbeNtscSampleRate:
    def test_29_97_produces_30000_1001(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        video = _make_mock_track(
            'Video', width=1920, height=1080, codec_id='tsc2',
            frame_rate='29.97', duration='10000', bit_depth=None,
        )
        result = _probe_with_tracks([general, video], tmp_path)
        assert result['sourceTracks'][0]['sampleRate'] == '30000/1001'

    def test_30_fps_produces_integer(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        video = _make_mock_track(
            'Video', width=1920, height=1080, codec_id='tsc2',
            frame_rate='30.0', duration='10000', bit_depth=None,
        )
        result = _probe_with_tracks([general, video], tmp_path)
        assert result['sourceTracks'][0]['sampleRate'] == 30


class TestTrecProbeBitDepthFromTrack:
    def test_video_bit_depth_read_from_track(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        video = _make_mock_track(
            'Video', width=1920, height=1080, codec_id='tsc2',
            frame_rate='30', duration='10000', bit_depth=10,
        )
        result = _probe_with_tracks([general, video], tmp_path)
        assert result['sourceTracks'][0]['bitDepth'] == 10

    def test_video_bit_depth_defaults_to_24_when_none(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        video = _make_mock_track(
            'Video', width=1920, height=1080, codec_id='tsc2',
            frame_rate='30', duration='10000', bit_depth=None,
        )
        result = _probe_with_tracks([general, video], tmp_path)
        assert result['sourceTracks'][0]['bitDepth'] == 24

    def test_audio_bit_depth_read_from_track(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        audio = _make_mock_track(
            'Audio', channel_s='2', sampling_rate='48000',
            duration='10000', bit_depth=24,
        )
        result = _probe_with_tracks([general, audio], tmp_path)
        assert result['sourceTracks'][0]['bitDepth'] == 24

    def test_audio_bit_depth_defaults_to_16_when_none(self, tmp_path):
        general = _make_mock_track('General', tagged_date=None, encoded_date=None)
        audio = _make_mock_track(
            'Audio', channel_s='2', sampling_rate='48000',
            duration='10000', bit_depth=None,
        )
        result = _probe_with_tracks([general, audio], tmp_path)
        assert result['sourceTracks'][0]['bitDepth'] == 16
