"""Reserve an empty output directory before writing a workflow run."""

from pathlib import Path


def reserve_run_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    message = f"Output directory is already in use: {path}. Choose a new or empty output directory."
    if any(path.iterdir()):
        raise ValueError(message)
    # Exclusive creation also handles two runs starting in the same empty directory.
    try:
        (path / ".pkdummy-run").touch(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError(message) from exc
