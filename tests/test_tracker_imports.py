from poker_tracker import HeroState, PlayerState, TableState, parse_image
from poker_tracker.core import StateTracker, compare_snapshots, run_pipeline
from poker_tracker.storage import append_jsonl_record, load_json_file, save_json_file, save_snapshot
from poker_tracker.ui import MainWindow, ReviewDialog


# 校验新的 tracker 结构可以被正常导入。
def test_tracker_modules_are_importable():
    assert HeroState is not None
    assert PlayerState is not None
    assert TableState is not None
    assert parse_image is not None
    assert run_pipeline is not None
    assert compare_snapshots is not None
    assert StateTracker is not None
    assert save_json_file is not None
    assert load_json_file is not None
    assert save_snapshot is not None
    assert append_jsonl_record is not None
    assert MainWindow is not None
    assert ReviewDialog is not None
