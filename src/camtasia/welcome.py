"""Add an editable greeting to a sibling copy of a Camtasia bundle."""

import argparse
from pathlib import Path

from camtasia.project import load_project


def main(argv: list[str] | None = None) -> None:
    """Create a five-second native text callout on a new track."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to a .cmproj bundle")
    source = parser.parse_args(argv).project.expanduser()
    if source.suffix.lower() != ".cmproj" or not source.is_dir():
        parser.error("Expected a .cmproj directory")
    destination = source.with_name(f"{source.stem}-welcome.cmproj")
    try:
        project = load_project(source).copy_to(destination)
        track = project.timeline.add_track("Welcome")
        title = track.add_callout(
            "Hello, welcome to my video",
            start_seconds=0,
            duration_seconds=5,
            font_size=project.width / 20,
            id=project.next_available_id,
        )
        title.definition["width"] = project.width * 0.9
        project.save()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(destination)


if __name__ == "__main__":  # pragma: no cover
    main()
