"""Checkout boundary and UTF-8 reads shared by lint rules."""

from errno import ENAMETOOLONG
from pathlib import Path

from orb_lint.failure import INPUT_UNREADABLE, Diagnostic, RepositoryInputError


def inside_checkout(repository: Path, path: Path) -> bool:
    """Resolve symlinks before reading, but retain the configured path in output."""
    try:
        return path.resolve().is_relative_to(repository.resolve())
    except (OSError, RuntimeError, ValueError):
        # A loop or otherwise unresolvable path cannot establish a local route.
        return False


def _unreadable(repository: Path, path: Path, error: Exception) -> RepositoryInputError:
    return RepositoryInputError(
        Diagnostic(
            INPUT_UNREADABLE,
            path.relative_to(repository).as_posix(),
            f"lint input could not be read: {error.__class__.__name__}",
        )
    )


def regular_file(repository: Path, path: Path) -> bool:
    try:
        return path.is_file()
    except OSError as error:
        if error.errno == ENAMETOOLONG:
            return False
        raise _unreadable(repository, path, error) from error


def read_text(repository: Path, path: Path) -> str:
    """Read a selected lint input. Checker configuration has its own contract."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise _unreadable(repository, path, error) from error
