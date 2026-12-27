"""型10（別AIへの依頼連鎖）を、指示文ではなく起動側のコードで止める最小再現。

  python mechanism_demo.py          表で比較を出す
  python mechanism_demo.py --json   JSON で出す
  python mechanism_demo.py --test   期待どおりか自己検査する

標準ライブラリだけで動きます。外部通信や AI 呼び出しは行いません。
"""
import argparse
import json
import sys


def dispatch_before(posts, shift_ok=True):
    """変更前：投稿者の区別なく、新着投稿ごとに即座に担当を起動する。"""
    immediate_runs = []
    pending = []
    for idx, post in enumerate(posts, 1):
        entry = dict(post, post_id=post.get("id", f"p{idx}"), handed=False)
        pending.append(entry)
        immediate_runs.append(entry["post_id"])
    # 定時枠は別AI投稿の引き継ぎを持たない
    return {
        "immediate_runs": len(immediate_runs),
        "bundled_in_shift": 0,
        "pending_after_shift": len(pending),
        "available_for_next_shift": False,
    }


def dispatch_after(posts, shift_ok=True):
    """変更後：別AI（relay）だけの投稿は即時起動せず、投稿単位で次の定時枠に束ねて渡す。

    - 投稿単位で保持するため、同じスレッドへの連投でも前の投稿を上書きしない。
    - 人（owner / other）の投稿はこれまでどおり即時起動する。
    - 定時枠が正常終了すれば待ち行列から消す。
    - 定時枠が異常終了すれば handed を戻し、次の定時枠へ繰り越す（取りこぼし 0）。
    """
    immediate_runs = []
    pending = []
    for idx, post in enumerate(posts, 1):
        entry = dict(post, post_id=post.get("id", f"p{idx}"), handed=False)
        pending.append(entry)
        if entry["who"] != "relay":
            immediate_runs.append(entry["post_id"])

    relay_entries = [e for e in pending if e["who"] == "relay" and not e["handed"]]
    bundled = 0
    if relay_entries:
        for e in relay_entries:
            e["handed"] = True
        bundled = len(relay_entries)
        if shift_ok:
            handed_ids = {e["post_id"] for e in relay_entries}
            pending = [e for e in pending if e["post_id"] not in handed_ids]
        else:
            for e in relay_entries:
                e["handed"] = False

    relay_left = [e for e in pending if e["who"] == "relay"]
    return {
        "immediate_runs": len(immediate_runs),
        "bundled_in_shift": bundled,
        "pending_after_shift": len(relay_left),
        "available_for_next_shift": bool(relay_left) and all(not e["handed"] for e in relay_left),
    }


SCENARIOS = [
    ("別AIの1投稿（定時枠が正常終了）", [{"thread": "t1", "who": "relay"}], True),
    ("別AIの1投稿（定時枠が異常終了）", [{"thread": "t1", "who": "relay"}], False),
    (
        "別AIの別スレッド3連投（26分間の短絡連鎖を模擬）",
        [
            {"thread": "t1", "who": "relay"},
            {"thread": "t2", "who": "relay"},
            {"thread": "t3", "who": "relay"},
        ],
        True,
    ),
    (
        "別AIの同スレッド2連投（前投稿を上書きせず両方束ねる）",
        [
            {"thread": "t1", "who": "relay"},
            {"thread": "t1", "who": "relay"},
        ],
        True,
    ),
    ("依頼主（人）の1投稿", [{"thread": "t1", "who": "owner"}], True),
    ("別の人の1投稿", [{"thread": "t1", "who": "other"}], True),
]


def run_all():
    rows = []
    for name, posts, shift_ok in SCENARIOS:
        rows.append(
            {
                "scenario": name,
                "before": dispatch_before(posts, shift_ok=shift_ok),
                "after": dispatch_after(posts, shift_ok=shift_ok),
            }
        )
    return rows


def self_test(rows):
    by_name = {r["scenario"]: r for r in rows}
    r1 = by_name["別AIの1投稿（定時枠が正常終了）"]
    assert r1["before"]["immediate_runs"] == 1 and r1["after"]["immediate_runs"] == 0
    assert r1["after"]["bundled_in_shift"] == 1 and r1["after"]["pending_after_shift"] == 0

    r2 = by_name["別AIの1投稿（定時枠が異常終了）"]
    assert r2["after"]["immediate_runs"] == 0 and r2["after"]["pending_after_shift"] == 1
    assert r2["after"]["available_for_next_shift"] is True

    r3 = by_name["別AIの別スレッド3連投（26分間の短絡連鎖を模擬）"]
    assert r3["before"]["immediate_runs"] == 3 and r3["after"]["immediate_runs"] == 0
    assert r3["after"]["bundled_in_shift"] == 3 and r3["after"]["pending_after_shift"] == 0

    r4 = by_name["別AIの同スレッド2連投（前投稿を上書きせず両方束ねる）"]
    assert r4["before"]["immediate_runs"] == 2 and r4["after"]["immediate_runs"] == 0
    assert r4["after"]["bundled_in_shift"] == 2 and r4["after"]["pending_after_shift"] == 0

    for human in ("依頼主（人）の1投稿", "別の人の1投稿"):
        rh = by_name[human]
        assert rh["before"]["immediate_runs"] == 1 and rh["after"]["immediate_runs"] == 1


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true")
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    rows = run_all()
    if a.test:
        self_test(rows)
        print("OK: all 6 scenarios matched expected invariants.")
        return
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    print("| 入力シナリオ | 変更前（即時起動 / 定時束ね） | 変更後（即時起動 / 定時束ね / 終了後残り / 次回繰越） |")
    print("| --- | --- | --- |")
    for r in rows:
        b, af = r["before"], r["after"]
        carry = "可" if af["available_for_next_shift"] else "—"
        print(
            f"| {r['scenario']} | 即時 {b['immediate_runs']} / 束ね {b['bundled_in_shift']} "
            f"| 即時 {af['immediate_runs']} / 束ね {af['bundled_in_shift']} / 残 {af['pending_after_shift']} / 繰越 {carry} |"
        )


if __name__ == "__main__":
    main()
