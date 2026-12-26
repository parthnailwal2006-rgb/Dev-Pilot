"""Security and lifecycle tests for SandboxWorkspace."""

from __future__ import annotations

from pathlib import Path

import pytest

from runner.sandbox import SandboxWorkspace


def test_context_manager_cleans_up_on_exception(tmp_path: Path) -> None:
    captured_root: Path | None = None
    with pytest.raises(RuntimeError, match="boom"), SandboxWorkspace(base_dir=tmp_path) as ws:
        captured_root = ws.root
        assert captured_root.is_dir()
        raise RuntimeError("boom")
    assert captured_root is not None
    assert not captured_root.exists()


def test_root_property_is_immutable(tmp_path: Path) -> None:
    with SandboxWorkspace(base_dir=tmp_path) as ws, pytest.raises(AttributeError):
        ws.root = Path("C:/Users")  # type: ignore[misc]


def test_validate_root_rejects_cleaned_workspace(tmp_path: Path) -> None:
    ws = SandboxWorkspace(base_dir=tmp_path)
    ws.cleanup()
    with pytest.raises(ValueError, match="cleaned up"):
        ws.validate_root()


@pytest.mark.parametrize(
    "bad_path",
    [
        "../../secret",
        "subdir/../../secret",
        "/etc/passwd",
        "\\Windows\\System32\\cmd.exe",
        "C:\\Users\\admin\\.ssh\\id_rsa",
        "file\x00.py",
        "app.py:stream",
        "CON",
        "subdir/NUL.txt",
        "",
    ],
)
def test_resolve_safe_path_blocks_traversal_and_absolute_paths(
    tmp_path: Path,
    bad_path: str,
) -> None:
    with SandboxWorkspace(base_dir=tmp_path) as ws, pytest.raises(ValueError):
        ws.resolve_safe_path(bad_path)


def test_resolve_safe_path_blocks_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    sandbox_base = tmp_path / "sandboxes"

    with SandboxWorkspace(base_dir=sandbox_base) as ws:
        link = ws.root / "escape.txt"
        try:
            link.symlink_to(outside)
        except OSError:
            pytest.skip("OS does not permit creating symlinks without elevated privileges.")
        with pytest.raises(ValueError, match="Symlink blocked"):
            ws.resolve_safe_path("escape.txt")


def test_prepare_files_writes_safely_inside_sandbox(tmp_path: Path) -> None:
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        written = ws.prepare_files({"src/app.py": "x = 1\n", "README.md": "hello\n"})
        assert len(written) == 2
        assert (ws.root / "src" / "app.py").read_text(encoding="utf-8") == "x = 1\n"
