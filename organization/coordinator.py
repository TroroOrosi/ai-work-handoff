"""Run one available turn with the agents named in a local configuration."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import team
from adapter_io import ReplyError, diagnostic, read_reply


EXECUTIONS = """
CREATE TABLE IF NOT EXISTS executions (
    id INTEGER PRIMARY KEY,
    job INTEGER NOT NULL REFERENCES jobs(id),
    actor TEXT NOT NULL,
    started REAL NOT NULL,
    expires REAL NOT NULL,
    state TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS execution_start ON executions(job, started);
"""
CONFIG_PREFIX = "{config_dir}/"


def read_profiles(path):
    data = json.loads(team.read_file(path))
    if not isinstance(data, dict) or not isinstance(data.get("agents"), dict):
        raise team.Refused("担当の設定には agents が必要です。")
    for actor, profile in data["agents"].items():
        if not isinstance(profile, dict):
            raise team.Refused(f"{actor} の設定を確認してください。")
        command = profile.get("command")
        if not isinstance(command, list) or not command or not all(
            isinstance(part, str) and part for part in command
        ):
            raise team.Refused(f"{actor} の command は空でない文字列の配列にしてください。")
        for key in ("attempts_per_day", "timeout_seconds"):
            if type(profile.get(key)) is not int or profile[key] < 1:
                raise team.Refused(f"{actor} の {key} には正の整数が必要です。")
        profile["command"] = [
            str((path.resolve().parent / part[len(CONFIG_PREFIX):]).resolve())
            if part.startswith(CONFIG_PREFIX) else part for part in command
        ]
    return data["agents"]


def last_event(db, job_id):
    # A withdrawal changes the maker's instructions even when the reviewer
    # is deliberately kept blind to the source of the technique.
    return db.execute(
        "SELECT max(id), (SELECT count(*) FROM withdrawn_sources WHERE job=?) FROM events WHERE job=?",
        (job_id, job_id),
    ).fetchone()


def reserve(db, agents, requested, weighted_wait=False):
    now = time.time()
    day = int(now // 86400) * 86400
    with db:
        db.execute("BEGIN IMMEDIATE")
        if requested is not None:
            team.find(db, requested)
        candidates = db.execute(
            "SELECT * FROM jobs WHERE stage NOT IN ('accepted', 'closed', 'waiting') AND (? IS NULL OR id=?) "
            "ORDER BY CASE stage WHEN 'review' THEN 0 WHEN 'scope' THEN 1 ELSE 2 END, "
            # Age from the later of the last job update and the last attempt.
            # Never treat an unknown legacy timestamp as a wait since 1970.
            "CASE WHEN ? AND updated_at > 0 THEN priority * max(0, ? - max(updated_at, "
            "coalesce((SELECT max(started) FROM executions WHERE job=jobs.id), 0))) ELSE 0 END DESC, "
            "priority DESC, updated_at ASC, id ASC",
            (requested, requested, weighted_wait, now),
        ).fetchall()
        skipped = []
        for job in candidates:
            stage = job["stage"]
            role = "maker" if stage in ("make", "revise") else "reviewer"
            actor = job[role]
            profile = agents.get(actor)
            if profile is None:
                skipped.append(f"{job['id']} {actor} の起動先が未設定")
                continue
            active = db.execute(
                "SELECT 1 FROM executions WHERE job=? AND state='running' AND expires>?",
                (job["id"], now),
            ).fetchone()
            if active:
                skipped.append(f"{job['id']} は実行中")
                continue
            count = db.execute(
                "SELECT count(*) FROM executions WHERE actor=? AND started>=?", (actor, day)
            ).fetchone()[0]
            if count >= profile["attempts_per_day"]:
                skipped.append(f"{job['id']} {actor} は本日の設定回数に達した")
                continue
            cursor = db.execute(
                "INSERT INTO executions VALUES (NULL, ?, ?, ?, ?, 'running')",
                (job["id"], actor, now, now + profile["timeout_seconds"] + 30),
            )
            request = team.packet(db, job, argparse.Namespace(role=role))
            return cursor.lastrowid, job, actor, last_event(db, job["id"]), profile, request
    return "実行する順番はありません。" + (" " + " ／ ".join(skipped) if skipped else "")


def turn_payload(job, actor, request):
    stage = job["stage"]
    reply = (
        {"verdict": "accept または revise", "body": "実物を確かめた操作、結果、未確認"}
        if stage == "review" else {"body": "担当として返す編集可能なテキスト"}
    )
    return json.dumps({
        "job": job["id"], "actor": actor, "stage": stage, "revision": job["revision"],
        "request": request, "response": reply,
    }, ensure_ascii=False)


def complete(db, run, snapshot, actor, previous, request, result):
    if not isinstance(result, dict) or not isinstance(result.get("body"), str) or not result["body"].strip():
        raise team.Refused("担当の返答に編集可能な本文がありません。")
    body = result["body"].strip()
    if snapshot["stage"] in ("scope", "review") and not any(char.isalnum() for char in body):
        raise team.Refused("合格条件や検収結果を、読める文章で返してください。")
    with tempfile.TemporaryDirectory() as temp:
        response = Path(temp) / "response.txt"
        response.write_text(body, encoding="utf-8")
        args = argparse.Namespace(by=actor, file=response, rev=snapshot["revision"], verdict=result.get("verdict"))
        with db:
            db.execute("BEGIN IMMEDIATE")
            job = team.find(db, snapshot["id"])
            if last_event(db, job["id"]) != previous:
                raise team.Refused("実行中に仕事が更新されました。最新の状態から続けてください。")
            role = "maker" if job["stage"] in ("make", "revise") else "reviewer"
            if team.packet(db, job, argparse.Namespace(role=role)) != request:
                raise team.Refused("実行中に担当へ渡す資料または技が更新されました。最新の状態から続けてください。")
            if job["stage"] == "scope":
                message = team.agree(db, job, args)
            elif job["stage"] == "review":
                if args.verdict not in ("accept", "revise"):
                    raise team.Refused("検収の返事に accept または revise が必要です。")
                if body == team.latest(db, job, "submit")["body"].strip():
                    raise team.Refused("実物の写しが返りました。検収で見た条件と結果を書いてください。")
                message = team.review(db, job, args)
            else:
                message = team.submit(db, job, args)
            db.execute("UPDATE executions SET state='recorded' WHERE id=?", (run,))
    return message


def failure_message(failure):
    if isinstance(failure, (team.Refused, ReplyError)):
        return str(failure)
    if isinstance(failure, subprocess.TimeoutExpired):
        return "担当から設定時間内に返答がありません。"
    if isinstance(failure, subprocess.CalledProcessError):
        return f"担当のコマンドが終了コード {failure.returncode} を返しました。"
    if isinstance(failure, json.JSONDecodeError):
        return "標準出力をJSONとして読めません。アダプターの返答形式を確認してください。"
    return f"担当の実行を続けられません（{type(failure).__name__}）。"


def save_diagnostic(path, stderr):
    if path is None or not stderr:
        return ""
    try:
        with path.open("a", encoding="utf-8") as log:
            log.write(diagnostic(stderr).rstrip() + "\n")
    except OSError:
        return " 標準エラーの控えを保存できませんでした。"
    return f" 標準エラーの控え: {path}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path, default=Path("team.sqlite3"))
    parser.add_argument("--agents", required=True, type=Path)
    parser.add_argument("--job", type=int, help="指定した仕事だけを進める")
    parser.add_argument("--weighted-wait", action="store_true",
                        help="同じ段階では優先度×待ち時間の大きい仕事を先に実行。"
                             "最終更新と直近の試行開始の遅い方から計算。更新時刻不明の旧件は0秒。"
                             "省略時は優先度順。検収の先行と --job の指定は保ちます。")
    parser.add_argument("--run-watches", action="store_true", help="起動前に登録済みの継続監視を実行する")
    parser.add_argument("--diagnostics", type=Path, help="失敗時の標準エラーを残す手元のファイル")
    args = parser.parse_args()
    try:
        profiles = read_profiles(args.agents)
        with closing(sqlite3.connect(args.board)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(team.SCHEMA + EXECUTIONS)
            team.ensure_migrations(db)
            if args.run_watches:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    watch_out = team.watch_run(db, argparse.Namespace(name=None))
                if watch_out and watch_out != "登録された見張りはありません。":
                    print("[見張り]\n" + watch_out)
            chosen = reserve(db, profiles, args.job, args.weighted_wait)
            if isinstance(chosen, str):
                print(chosen)
                return
            run, job, actor, previous, profile, request = chosen
            recorded = False
            result = None
            try:
                with tempfile.TemporaryDirectory(prefix="handoff-turn-") as work:
                    result = subprocess.run(
                        profile["command"], input=turn_payload(job, actor, request).encode("utf-8"),
                        cwd=work, capture_output=True, check=True, timeout=profile["timeout_seconds"],
                    )
                reply = json.loads(read_reply(result.stdout))
                message = complete(db, run, job, actor, previous, request, reply)
                recorded = True
            except (OSError, ValueError, TypeError, OverflowError, RecursionError, subprocess.SubprocessError) as failure:
                stderr = getattr(failure, "stderr", None) if result is None else result.stderr
                detail = save_diagnostic(args.diagnostics, stderr)
                raise team.Refused(f"仕事 {job['id']} ／ {actor} ／ {failure_message(failure)}{detail}") from failure
            finally:
                if not recorded:
                    with db:
                        db.execute("UPDATE executions SET state='failed' WHERE id=? AND state='running'", (run,))
                        if last_event(db, job["id"]) == previous:
                            team.event(db, job, actor, "failed", "自動実行失敗。再開前に実行先と現在の版を確認してください。")
            print(message)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
