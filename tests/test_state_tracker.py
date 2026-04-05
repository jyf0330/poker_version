from poker_tracker.core.state_tracker import compare_snapshots
from poker_tracker.model.hand import HeroState, PlayerState, TableState


# 验证 compare_snapshots 能同时识别新增、更新和移除座位。
def test_compare_snapshots_detects_removed_player() -> None:
    previous = TableState(
        hero=HeroState(seat=1, name="hero", chips=100.0, bet=0.0, cards=["Ah", "Ad"]),
        stage="flop",
        pot=12.5,
        current_bet=2.0,
        players=[
            PlayerState(seat=2, name="alice", chips=50.0, bet=1.0, status="active", position="btn"),
            PlayerState(seat=3, name="bob", chips=75.0, bet=2.0, status="active", position="bb"),
        ],
    )
    current = TableState(
        hero=HeroState(seat=1, name="hero", chips=100.0, bet=0.0, cards=["Ah", "Ad"]),
        stage="flop",
        pot=12.5,
        current_bet=2.0,
        players=[
            PlayerState(seat=3, name="bob", chips=80.0, bet=2.0, status="all-in", position="bb"),
            PlayerState(seat=4, name="carol", chips=60.0, bet=0.0, status="active", position="co"),
        ],
    )

    delta = compare_snapshots(previous, current)

    changes_by_seat = {item["seat"]: item for item in delta.player_changes}
    assert changes_by_seat[2]["change"] == "removed"
    assert changes_by_seat[2]["previous"]["name"] == "alice"
    assert changes_by_seat[3]["change"] == "updated"
    assert changes_by_seat[3]["fields"]["chips"] == {"previous": 75.0, "current": 80.0}
    assert changes_by_seat[4]["change"] == "added"
    assert changes_by_seat[4]["current"]["name"] == "carol"
