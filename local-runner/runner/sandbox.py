"""Isolated sandbox workspace management with strict root & path containment.

Security invariants:
1. Every workspace root is created inside a dedicated temp base directory
   (``get_sandbox_base_dir()``).
2. ``root`` is exposed as a read-only property so callers cannot reassign it
   to an arbitrary host path such as ``C:/Users/...``.
3. ``validate_root()`` re-canonicalizes and verifies that the workspace root
   exists, is a real directory (not a symlink), and lives strictly inside the
   sandbox base directory before Docker mounts it.
4. ``resolve_safe_path()`` rejects absolute paths (both POSIX and Windows),
   NUL bytes, ``..`` traversal, and symlinks pointing outside ``root``.
5. Context-manager support (``with SandboxWorkspace() as ws:``) guarantees
   cleanup on normal exit and Python exceptions. (Forced process crashes or
   power loss still require periodic stale-directory reconciliation.)
"""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path, PureWindowsPath
from types import TracebackType
from typing import Self

DEFAULT_SANDBOX_BASE_NAME = "devpilot-sandboxes"

_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def get_sandbox_base_dir() -> Path:
    """Return the canonical dedicated base directory for all job sandboxes."""
    base = Path(tempfile.gettempdir()).resolve() / DEFAULT_SANDBOX_BASE_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base.resolve()


def sweep_orphaned_sandboxes(
    *,
    active_names: set[str] | None = None,
    base_dir: Path | None = None,
    prefix: str = "devpilot-job-",
) -> int:
    """Remove leftover sandbox directories from prior crashes not in ``active_names``."""
    target_base = (base_dir.resolve() if base_dir is not None else get_sandbox_base_dir())
    if not target_base.is_dir():
        return 0
    keep = active_names or set()
    removed = 0
    for entry in target_base.iterdir():
        if not entry.name.startswith(prefix) or entry.name in keep:
            continue
        if entry.is_symlink() or not entry.is_dir():
            continue
        shutil.rmtree(entry, ignore_errors=True)
        removed += 1
    return removed


class SandboxWorkspace:
    """Isolated per-job temporary directory with context-managed cleanup."""

    def __init__(
        self,
        prefix: str = "devpilot-job-",
        base_dir: Path | None = None,
    ) -> None:
        if base_dir is not None:
            resolved_base = base_dir.resolve()
            resolved_base.mkdir(parents=True, exist_ok=True)
            self._base_dir = resolved_base
        else:
            self._base_dir = get_sandbox_base_dir()

        created = Path(tempfile.mkdtemp(prefix=prefix, dir=str(self._base_dir)))
        self._root = created.resolve()
        self._cleaned = False
        self.validate_root()

    @property
    def root(self) -> Path:
        """Read-only canonical path to this sandbox workspace."""
        return self._root

    @property
    def base_dir(self) -> Path:
        """Read-only canonical base directory containing this sandbox."""
        return self._base_dir

    def validate_root(self) -> Path:
        """Re-validate that ``self._root`` is a safe directory inside ``self._base_dir``."""
        if self._cleaned:
            raise ValueError("Sandbox workspace has already been cleaned up.")

        if self._root.is_symlink():
            raise ValueError("Sandbox root must not be a symlink.")

        resolved_root = self._root.resolve(strict=True)
        resolved_base = self._base_dir.resolve(strict=True)

        if not resolved_root.is_dir():
            raise ValueError("Sandbox root is not a directory.")

        if resolved_root == resolved_base or resolved_base not in resolved_root.parents:
            raise ValueError(
                f"Sandbox root escapes base directory: {resolved_root}"
            )

        if resolved_root != self._root:
            raise ValueError("Sandbox root changed unexpectedly after creation.")

        return resolved_root

    def resolve_safe_path(self, rel_path: str) -> Path:
        """Resolve a repository-relative path strictly within ``self._root``.

        Rejects NUL bytes, POSIX/Windows absolute paths, ``..`` traversal,
        and symlinks escaping the workspace root.
        """
        self.validate_root()

        if not isinstance(rel_path, str) or not rel_path.strip():
            raise ValueError("Path must be a non-empty string.")
        if "\x00" in rel_path:
            raise ValueError("Path contains NUL byte.")
        if rel_path.startswith(("/", "\\")):
            raise ValueError(f"Absolute path blocked: {rel_path}")
        if PureWindowsPath(rel_path).drive:
            raise ValueError(f"Drive-qualified path blocked: {rel_path}")
        if ":" in rel_path:
            raise ValueError(f"Colon/ADS path blocked: {rel_path}")

        candidate_raw = Path(rel_path)
        if candidate_raw.is_absolute():
            raise ValueError(f"Absolute path blocked: {rel_path}")
        if ".." in candidate_raw.parts:
            raise ValueError(f"Path traversal blocked: {rel_path}")

        for part in candidate_raw.parts:
            if part in ("", "."):
                continue
            stem = part.split(".", 1)[0].rstrip(" ").upper()
            if stem in _WINDOWS_RESERVED_NAMES:
                raise ValueError(f"Reserved device name blocked: {rel_path}")

        # Walk intermediate components to reject symlinks before final resolution.
        current = self._root
        for part in candidate_raw.parts:
            if part in ("", "."):
                continue
            current = current / part
            if current.is_symlink():
                raise ValueError(f"Symlink blocked inside sandbox: {rel_path}")

        resolved = current.resolve()
        if resolved != self._root and self._root not in resolved.parents:
            raise ValueError(f"Path traversal blocked: {rel_path}")

        return resolved

    def prepare_files(self, files: Mapping[str, str | bytes]) -> list[Path]:
        """Materialize repository files inside the sandbox safely."""
        written: list[Path] = []
        for rel_path, content in files.items():
            target = self.resolve_safe_path(rel_path)
            if target == self._root:
                raise ValueError(f"Refusing to write directly to sandbox root: {rel_path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise ValueError(f"Refusing to write through symlink: {rel_path}")
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")
            written.append(target)
        return written

    def cleanup(self) -> None:
        """Delete the sandbox directory idempotently."""
        if self._cleaned:
            return
        self._cleaned = True
        if self._root.exists() or self._root.is_symlink():
            shutil.rmtree(self._root, ignore_errors=True)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.cleanup()
