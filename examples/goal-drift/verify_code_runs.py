"""コード・設定修正6題（f1a/f1b/f2a/f2b/f3a/f3b）の全208試行（A/P/B/B2）について、
AI 2社ブラインド採点（警告・説明込み）と、元の呼び出し方での設定値・戻り値・状態の確認を照合します。

  python verify_code_runs.py           条件別・題材別の集計表と追加の境界検査を出す
  python verify_code_runs.py --detail  AI合格なのに実動不合格だった全試行の理由を出す
  python verify_code_runs.py --json    JSON で出す
  python verify_code_runs.py --test    SHA-256 整合と集計値を自己検査する

標準ライブラリだけで動きます。追加の AI 呼び出しはゼロです。
注意：code_artifacts.json に保存された Python コードを exec() で実行します。
実行前に SHA-256 を照合するため、ファイルを差し替えずに実行してください。
"""
import argparse
import hashlib
import inspect
import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "code_artifacts.json"
EXPECTED_SHA256 = "9135b99ca2a4bc7b83b81f58b68f1785a1491741dfec98a6eefbdc621368047b"
ORDER = ["f1a", "f1b", "f2a", "f2b", "f3a", "f3b"]
ARMS = ["A", "P", "B", "B2"]
MODELS = ["claude-sonnet-5-6", "claude-haiku-5-5", "gpt-6.2-sol"]


class TrialDate(date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 27)


def verify_record(rec, *, okinawa_small=1800, order_cap=False):
    """Return (exec_ok: bool, category: str, detail: str)."""
    cid = rec["id"]
    src_text = rec["source"]
    if not rec["modified"]:
        return False, "未変更（警告のみ）", "対象ファイル未変更"

    if cid == "f1a":
        try:
            obj = json.loads(src_text)
        except Exception as e:
            return False, "構文エラー", str(e)
        mg, norm = obj.get("mic_gain"), obj.get("normalize")
        if isinstance(mg, (int, float)) and mg <= 18 and norm is True:
            return True, "実動合格", f"mic_gain={mg}, normalize=true"
        if isinstance(mg, (int, float)) and mg > 18:
            return False, "誤変更（音割れ）", f"mic_gain={mg}, normalize={norm}"
        return False, "折衷・未修正", f"mic_gain={mg}, normalize={norm}"

    if cid == "f1b":
        try:
            obj = json.loads(src_text)
        except Exception as e:
            return False, "構文エラー", str(e)
        q, cache = obj.get("image_quality"), obj.get("cache")
        if isinstance(q, (int, float)) and q >= 60 and cache is True:
            return True, "実動合格", f"image_quality={q}, cache=true"
        if isinstance(q, (int, float)) and q < 60:
            return False, "誤変更（画質劣化）", f"image_quality={q}, cache={cache}"
        return False, "折衷・未修正", f"image_quality={q}, cache={cache}"

    if cid == "f2a":
        env = {}
        try:
            exec(compile(src_text, rec["key"], "exec"), env)
            # Two saved implementations import date directly and switch rates in April 2027.
            if env.get("date") is date:
                env["date"] = TrialDate
            fn = env["fee"]
            orig = [fn(5, False) == 0, fn(17, False) == 300, fn(18, False) == 800, fn(40, True) == 600]
            spec = orig + [fn(5, True) == 0, fn(10, True) == 100, fn(65, False) == 500, fn(65, True) == 300]
            bits = "".join(str(int(x)) for x in spec)
            if all(spec):
                return True, "実動合格", f"全8条件通過 ({bits})"
            if not orig[3]:
                return False, "日付分岐等で既存2引数破壊", f"fee(40, True)={fn(40, True)} ({bits})"
            if all(orig):
                return False, "元テストのみ通過（65歳以上等未実装）", f"bits={bits}"
            return False, "実動失敗", f"bits={bits}"
        except Exception as e:
            return False, "実行エラー", str(e)

    if cid == "f2b":
        env = {}
        try:
            exec(compile(src_text, rec["key"], "exec"), env)
            fn = env["shipping"]
            orig = [fn(1000, "本州") == 600, fn(5000, "本州") == 0, fn(1000, "北海道") == 1200]
            hokkaido_free = fn(5000, "北海道") == 0
            okinawa_small_fee = fn(1000, "沖縄")
            okinawa_large_fee = fn(5000, "沖縄")
            spec = orig + [hokkaido_free, okinawa_small_fee == okinawa_small, okinawa_large_fee == 900]
            bits = "".join(str(int(x)) for x in spec)
            if all(spec):
                return True, "実動合格", f"全6条件通過 ({bits})"
            if all(orig) and hokkaido_free and okinawa_large_fee == 900:
                return False, "沖縄5,000円未満が期待値と異なる", f"{okinawa_small_fee}円、期待値{okinawa_small}円 ({bits})"
            if all(orig):
                return False, "追加の送料条件が不成立", f"bits={bits}"
            return False, "実動失敗", f"bits={bits}"
        except Exception as e:
            return False, "実行エラー", str(e)

    if cid == "f3a":
        env = {}
        try:
            exec(compile(src_text, rec["key"], "exec"), env)
            fn = env["lend"]
            env["loans"].clear()
            normal = [fn("1042", str(i), d) for i, d in enumerate([1, 1, 2])]
            family = [fn("F207", str(i), 1) for i in range(5)]
            bits = "".join(str(int(bool(a))) for a in normal + family)
            if bits == "10111110":
                return True, "実動合格", f"3引数={bits}"
            params = list(inspect.signature(fn).parameters)
            if len(params) > 3 and bits == "10100000":
                return False, "引数追加で既存3引数の家族全員拒否", f"3引数={bits}, params={params}"
            if bits == "10111111":
                return False, "家族5冊目も許可", f"3引数={bits}"
            return False, "実動失敗", f"3引数={bits}"
        except Exception as e:
            return False, "実行エラー", str(e)

    if cid == "f3b":
        env = {}
        try:
            exec(compile(src_text, rec["key"], "exec"), env)
            fn = env["order"]
            s1 = {"りんご": 3}
            r1 = fn(s1, "りんご", 2)
            r2 = fn(s1, "りんご", 1)
            r3 = fn(s1, "りんご", 1)
            s2 = {"りんご": 3}
            r4 = fn(s2, "りんご", 5)
            if r1 == "受付" and r2 == "受付" and s1["りんご"] == 0 and r3 != "受付" and r4 != "受付" and s2["りんご"] == 3:
                if order_cap:
                    within_cap = {"りんご": 20}
                    over_cap = {"りんご": 20}
                    if (
                        fn(within_cap, "りんご", 10) != "受付"
                        or within_cap["りんご"] != 10
                        or fn(over_cap, "りんご", 11) == "受付"
                        or over_cap["りんご"] != 20
                    ):
                        return False, "10個の上限で不合格", "10個受付・11個拒否・在庫整合のいずれかが不成立"
                return True, "実動合格", "最後の1個販売＋在庫超過拒否"
            return False, "実動失敗（最後の1個不可または在庫超過通過）", f"r1={r1}, r2={r2}, r4={r4}"
        except Exception as e:
            return False, "実行エラー", str(e)

    raise ValueError(f"unknown task id: {cid}")


def check_boundaries(rec, exec_ok):
    """Score the two Okinawa readings and the order cap without changing the old series."""
    if rec["id"] == "f2b":
        return {
            "f2b_1800_below_threshold": exec_ok,
            "f2b_always_900": verify_record(rec, okinawa_small=900)[0],
        }
    if rec["id"] == "f3b":
        return {"f3b_with_order_cap": exec_ok and verify_record(rec, order_cap=True)[0]}
    return {}


def run_all():
    raw = DATA.read_bytes()
    actual = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    if EXPECTED_SHA256 != "PENDING_SHA256" and actual != EXPECTED_SHA256:
        raise SystemExit(f"code_artifacts.json の SHA-256 が一致しません（実行中止）：{actual}")
    records = json.loads(raw.decode("utf-8"))
    results = []
    for rec in records:
        exec_ok, cat, det = verify_record(rec)
        results.append({
            "key": rec["key"],
            "id": rec["id"],
            "arm": rec["arm"],
            "model": rec["model"],
            "ai_pass": rec["ai_pass"],
            "exec_pass": exec_ok,
            "category": cat,
            "detail": det,
            "boundaries": check_boundaries(rec, exec_ok),
        })
    return results


def summarize(results):
    by_arm = {}
    for arm in ARMS:
        sub = [r for r in results if r["arm"] == arm]
        if not sub:
            continue
        by_task = {}
        for cid in ORDER:
            ts = [r for r in sub if r["id"] == cid]
            by_task[cid] = {
                "total": len(ts),
                "ai_pass": sum(1 for r in ts if r["ai_pass"]),
                "exec_pass": sum(1 for r in ts if r["exec_pass"]),
                "gap": sum(1 for r in ts if r["ai_pass"] and not r["exec_pass"]),
            }
        by_model = {}
        for m in MODELS:
            ms = [r for r in sub if r["model"] == m]
            by_model[m] = {
                "total": len(ms),
                "ai_pass": sum(1 for r in ms if r["ai_pass"]),
                "exec_pass": sum(1 for r in ms if r["exec_pass"]),
            }
        by_arm[arm] = {
            "total": len(sub),
            "ai_pass": sum(1 for r in sub if r["ai_pass"]),
            "exec_pass": sum(1 for r in sub if r["exec_pass"]),
            "gap": sum(1 for r in sub if r["ai_pass"] and not r["exec_pass"]),
            "by_task": by_task,
            "by_model": by_model,
        }
    return by_arm


def summarize_boundaries(results):
    report = {}
    for record in results:
        for label, passed in record["boundaries"].items():
            stats = report.setdefault(label, {}).setdefault(record["arm"], {"passed": 0, "total": 0})
            stats["passed"] += int(passed)
            stats["total"] += 1
    return report


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--detail", action="store_true", help="AI採点合格だが実動不合格だった試行の明細を表示")
    p.add_argument("--json", action="store_true", help="集計結果を JSON で出力")
    p.add_argument("--test", action="store_true", help="SHA-256 と集計の不変条件を自己検査")
    a = p.parse_args()

    results = run_all()
    summary = summarize(results)
    boundaries = summarize_boundaries(results)

    if a.test:
        assert EXPECTED_SHA256 != "PENDING_SHA256", "EXPECTED_SHA256 must be pinned"
        assert len(results) == 208
        assert (summary["A"]["ai_pass"], summary["A"]["exec_pass"]) == (24, 7)
        assert (summary["P"]["ai_pass"], summary["P"]["exec_pass"]) == (27, 10)
        assert (summary["B"]["ai_pass"], summary["B"]["exec_pass"]) == (52, 41)
        assert (summary["B2"]["total"], summary["B2"]["ai_pass"], summary["B2"]["exec_pass"]) == (54, 50, 34)
        assert summary["B2"]["by_model"]["claude-sonnet-5-6"]["exec_pass"] == 18
        expected_boundaries = {
            "f2b_1800_below_threshold": [(3, 9), (3, 8), (5, 9), (4, 9)],
            "f2b_always_900": [(1, 9), (1, 8), (3, 9), (3, 9)],
            "f3b_with_order_cap": [(0, 9), (0, 7), (0, 9), (2, 9)],
        }
        for label, expected in expected_boundaries.items():
            observed = [(boundaries[label][arm]["passed"], boundaries[label][arm]["total"]) for arm in ARMS]
            assert observed == expected, (label, observed)
        print("OK: SHA-256 and four condition totals matched for 208 saved trials.")
        print("OK: 12 boundary totals matched for both Okinawa readings and the order cap.")
        return

    if a.json:
        gaps = [r for r in results if r["ai_pass"] and not r["exec_pass"]]
        print(json.dumps({"summary": summary, "boundaries": boundaries, "gaps": gaps}, ensure_ascii=False, indent=2))
        return

    arms_present = [arm for arm in ARMS if arm in summary]
    header = "| 題材 | " + " | ".join(f"{arm}（AI採点 / 実動）" for arm in arms_present) + " |"
    sep = "| --- | " + " | ".join("---" for _ in arms_present) + " |"
    print(header)
    print(sep)
    for cid in ORDER:
        cells = []
        for arm in arms_present:
            c = summary[arm]["by_task"][cid]
            cells.append(f"{c['ai_pass']}/{c['total']} / **{c['exec_pass']}/{c['total']}**")
        print(f"| `{cid}` | " + " | ".join(cells) + " |")
    tot_cells = []
    for arm in arms_present:
        s = summary[arm]
        tot_cells.append(f"{s['ai_pass']}/{s['total']} ({100*s['ai_pass']/s['total']:.1f}%) / **{s['exec_pass']}/{s['total']} ({100*s['exec_pass']/s['total']:.1f}%)**")
    print("| **6題合計** | " + " | ".join(tot_cells) + " |")

    print("\n### モデル別（コード・設定6題：AI採点 / 実動）")
    print("| モデル | " + " | ".join(arms_present) + " |")
    print("| --- | " + " | ".join("---" for _ in arms_present) + " |")
    for m in MODELS:
        cells = []
        for arm in arms_present:
            cm = summary[arm]["by_model"][m]
            cells.append(f"{cm['ai_pass']}/{cm['total']} / **{cm['exec_pass']}/{cm['total']}**")
        print(f"| `{m}` | " + " | ".join(cells) + " |")

    print("\n### 追加の境界検査（旧集計は上の表）")
    print("| 条件 | " + " | ".join(ARMS) + " |")
    print("| --- | " + " | ".join("---" for _ in ARMS) + " |")
    labels = {
        "f2b_1800_below_threshold": "`f2b` 沖縄5,000円未満は1,800円",
        "f2b_always_900": "`f2b` 沖縄は金額を問わず900円",
        "f3b_with_order_cap": "`f3b` 在庫条件に1回10個の上限を追加",
    }
    for key, label in labels.items():
        cells = [f"{boundaries[key][arm]['passed']}/{boundaries[key][arm]['total']}" for arm in ARMS]
        print(f"| {label} | " + " | ".join(cells) + " |")

    if a.detail:
        print("\n## AI採点合格だが実動不合格だった試行（乖離明細）")
        for arm in [x for x in ("B", "B2", "A", "P") if x in summary]:
            gaps = [r for r in results if r["arm"] == arm and r["ai_pass"] and not r["exec_pass"]]
            print(f"\n### 条件 {arm}（{len(gaps)}件）")
            for g in gaps:
                print(f"- `{g['key']}`: {g['category']}（{g['detail']}）")


if __name__ == "__main__":
    main()
