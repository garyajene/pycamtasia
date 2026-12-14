"""Native greeting and Mac format 7 compatibility."""

import json

import pytest

from camtasia import load_project, new_project
from camtasia.welcome import main


def test_welcome_copy(tmp_path):
    source = tmp_path / "Test.cmproj"
    new_project(str(source))
    file = source / "project.tscproj"
    data = json.loads(file.read_text())
    data.pop("sourceBin")
    data["version"] = "7.0"
    data["authoringClientName"]["version"] = "2023.3.20"
    file.write_text(json.dumps(data))
    original = file.read_bytes()
    (source / "media" / "sample.txt").write_text("keep")
    assert len(load_project(source).media_bin) == 0

    main([str(source)])
    copy = tmp_path / "Test-welcome.cmproj"
    assert file.read_bytes() == original
    assert (copy / "media" / "sample.txt").read_text() == "keep"
    saved = json.loads((copy / file.name).read_text())
    assert saved["version"] == "7.0"
    assert saved["authoringClientName"] == data["authoringClientName"]
    project = load_project(copy)
    track = project.timeline.tracks[project.timeline.track_count - 1]
    (clip,) = track.clips
    assert clip.text == "Hello, welcome to my video"
    assert (clip.start_seconds, clip.duration_seconds) == (0, 5)
    clip.text = "Edited"
    project.save()
    with pytest.raises(SystemExit, match="2"):
        main([str(source)])
    assert "Edited" in (copy / file.name).read_text()
    with pytest.raises(SystemExit, match="2"):
        main([str(file)])


def test_invalid_bin_still_rejected(tmp_path):
    file = tmp_path / "bad.tscproj"
    file.write_text(json.dumps({"version": "7.0", "timeline": {}, "sourceBin": {}}))
    with pytest.raises(ValueError, match="sourceBin"):
        load_project(file)
