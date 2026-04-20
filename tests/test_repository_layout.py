from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_repository_root_is_cleaned_and_categorized() -> None:
    expected_paths = [
        PROJECT_ROOT / "tools" / "windows" / "bring-back.bat",
        PROJECT_ROOT / "tools" / "windows" / "bring-back.ps1",
        PROJECT_ROOT / "tools" / "windows" / "cleanup_broken_context_menu_handlers.ps1",
        PROJECT_ROOT / "tools" / "windows" / "block_slow_context_menu_extensions_current_user.ps1",
        PROJECT_ROOT / "tools" / "windows" / "unblock_context_menu_extensions_current_user.ps1",
        PROJECT_ROOT / "tools" / "windows" / "restore_new_folder_context_menu.reg",
        PROJECT_ROOT / "tools" / "windows" / "restore_new_folder_context_menu_README.txt",
        PROJECT_ROOT / "reports" / "skills_inventory",
        PROJECT_ROOT / "artifacts" / "logs",
        PROJECT_ROOT / "artifacts" / "tmp",
        PROJECT_ROOT / "artifacts" / "releases",
        PROJECT_ROOT / "backups" / "context_menu",
        PROJECT_ROOT / "research" / "notebooks",
        PROJECT_ROOT / "research" / "workbench",
    ]

    for path in expected_paths:
        assert path.exists(), f"expected organized path to exist: {path}"

    moved_from_root = [
        PROJECT_ROOT / "bring-back.bat",
        PROJECT_ROOT / "bring-back.ps1",
        PROJECT_ROOT / "cleanup_broken_context_menu_handlers.ps1",
        PROJECT_ROOT / "block_slow_context_menu_extensions_current_user.ps1",
        PROJECT_ROOT / "unblock_context_menu_extensions_current_user.ps1",
        PROJECT_ROOT / "restore_new_folder_context_menu.reg",
        PROJECT_ROOT / "restore_new_folder_context_menu_README.txt",
        PROJECT_ROOT / "dist",
        PROJECT_ROOT / "notebooks",
    ]

    for path in moved_from_root:
        assert not path.exists(), f"expected root clutter to be relocated: {path}"
