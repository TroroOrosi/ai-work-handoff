"""Unit tests for organization/team.py, coordinator.py, cli_agent.py, and ollama_agent.py."""

from contextlib import closing
import json
from pathlib import Path
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
TEAM = ROOT / "team.py"
COORD = ROOT / "coordinator.py"
CLI_AGENT = ROOT / "cli_agent.py"
OLLAMA_AGENT = ROOT / "ollama_agent.py"
CHECK_CONFIG = ROOT / "practice" / "check_config.py"


def run_py(script, *args, cwd=None, stdin_text=None, check=True):
    proc = subprocess.run(
        [sys.executable, "-I", str(script), *[str(a) for a in args]],
        cwd=cwd,
        input=stdin_text,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if check and proc.returncode != 0:
        raise AssertionError(f"{script.name} {args} failed ({proc.returncode}): {proc.stdout} {proc.stderr}")
    return proc


class OrganizationTests(unittest.TestCase):
    def test_adapter_boundaries(self):
        from unittest.mock import patch
        import argparse
        import importlib.util
        spec = importlib.util.spec_from_file_location("local_cli", CLI_AGENT)
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        options = argparse.Namespace(model=None, cwd=None, timeout=1, sandbox=None)
        calls = []

        def capture(cmd, **kwargs):
            calls.append(cmd)
            if "--output-schema" in cmd:
                Path(cmd[cmd.index("-o")+1]).write_text('{"body":"ok"}', encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, b'{"structured_output":{"body":"ok"}}', b"")

        with patch.object(cli.subprocess, "run", capture):
            for invoke in (cli.run_codex, cli.run_claude):
                self.assertEqual(invoke(options, "test", cli.build_schema("make")), {"body":"ok"})
        codex, claude = calls
        self.assertEqual(codex[codex.index("-s")+1], "read-only")
        self.assertNotIn("--ignore-rules", codex)
        for flag in ("--safe-mode", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, claude)
        self.assertEqual(claude[claude.index("--tools")+1], "")
        turn = {"request": "資料本文", "response": {"body": "返答"}}
        self.assertIn("ファイルを直接読む機能はありません", cli.build_prompt(turn, "claude"))
        self.assertNotIn("ファイルを直接読む機能はありません", cli.build_prompt(turn, "codex"))
        for preset in ("claude","command"):
            out = run_py(CLI_AGENT, "--preset", preset, "--sandbox", "read-only", check=False)
            self.assertEqual(out.returncode, 2)
        out = run_py(OLLAMA_AGENT, "unused", "--attach", "old.txt", check=False)
        self.assertEqual(out.returncode, 2)

    def test_material_is_bound_to_one_job_and_not_inherited(self):
        def call(*args, **kwargs):
            return run_py(TEAM, "--board", self.board, *args, **kwargs)
        req = self.write("req", "依頼")
        def create(n, *extras, **kwargs):
            return call("new", n, "--maker", "A", "--reviewer", "B", "--file", req, *extras, **kwargs)
        self.assertNotEqual(create("一", "--attach", self.tmp/"missing", check=False).returncode, 0)
        src = self.write("data", "登録時の版")
        create("一", "--attach", src)
        self.write("data", "後日の版")
        call("agree", 1, "--by", "B", "--file", req)
        call("submit", 1, "--by", "A", "--file", req)
        call("review", 1, "--by", "B", "--rev", 1, "--verdict", "revise",
             "--file", self.write("rev", "差し戻しの根拠"))
        call("assign", 1, "--role", "maker", "--to", "C", "--file", self.write("handover","原本を再読"))
        call("submit", 1, "--by", "C", "--file", req)
        call("assign", 1, "--role", "reviewer", "--to", "D", "--file", req)
        for role in ("maker","reviewer"):
            packet = call("packet", 1, "--role", role).stdout
            for expected in ("登録時の版","差し戻しの根拠","原本を再読"):
                self.assertEqual(packet.count(expected), 1)
            self.assertNotIn("後日の版", packet)
        call("review", 1, "--by", "D", "--rev", 2, "--verdict", "accept", "--file", req)
        report = self.write("tech","別件の検収文\n\n照合の技\n別の技")
        for bad in (0, 2, 5):
            self.assertNotEqual(call("learn", 1, "--by", "D", "--file", report, "--line", bad, check=False).returncode, 0)
        call("learn", 1, "--by", "D", "--file", report, "--line", 3)
        create("二", "--inherit", 1, "--attach", self.write("next","次の資料"))
        call("agree", 2, "--by", "B", "--file", req)
        control = call("packet", 2, "--role", "maker", "--without-technique").stdout
        self.assertIn("次の資料", control)
        self.assertNotIn("照合の技", control)
        packet = call("packet", 2, "--role", "maker").stdout
        self.assertEqual(control, packet.replace("\n## 前の担当から継ぐ技（仕事 1）\n照合の技\n", ""))
        self.assertIn("照合の技", packet)
        reviewer = call("packet", 2, "--role", "reviewer").stdout
        self.assertNotIn("照合の技", reviewer)
        self.assertNotIn("前の担当から継ぐ技", reviewer)
        self.assertIn("次の資料", reviewer)
        self.assertEqual(reviewer, call("packet", 2, "--role", "reviewer", "--without-technique").stdout)
        call("submit", 2, "--by", "A", "--file", self.write("draft", "比較後に選んだ案"))
        review = call("packet", 2, "--role", "reviewer").stdout
        self.assertNotIn("照合の技", review)
        self.assertIn("比較後に選んだ案", review)
        found = call("techniques", "照合", "技").stdout
        self.assertIn("2(review・版1)", found)
        self.assertIn("照合の技", found)
        self.assertNotIn("別件の検収文", found)
        self.assertNotIn("別の技", found)
        self.assertNotIn("次の資料", found)
        self.assertNotIn("登録時の版", found)
        self.assertNotIn("照合の技", call("techniques", "照合", "欠落").stdout)
        for private in ("登録時の版","差し戻しの根拠","原本を再読"):
            self.assertNotIn(private, packet)

    def test_reviewer_cannot_later_make_the_same_work(self):
        req = self.write("request", "本文")
        def call(*args, **kwargs):
            return run_py(TEAM, "--board", self.board, *args, **kwargs)

        call("new", "案件", "--maker", "A", "--reviewer", "B", "--file", req)
        call("agree", 1, "--by", "B", "--file", req)
        call("assign", 1, "--role", "reviewer", "--to", "C", "--file", req)
        call("submit", 1, "--by", "A", "--file", req)
        call("review", 1, "--by", "C", "--rev", 1, "--verdict", "revise", "--file", req)
        call("assign", 1, "--role", "reviewer", "--to", "D", "--file", req)
        for reviewer in ("b", "C"):
            result = call("assign", 1, "--role", "maker", "--to", reviewer, "--file", req, check=False)
            self.assertEqual(result.returncode, 1)
            self.assertIn("担当は分けて", result.stderr)
        call("priority", 1, "--value", 2.0, "--by", "E")
        call("assign", 1, "--role", "maker", "--to", "E", "--file", req)

    def test_watch_collision_preserves_other_updates_and_manual_job(self):
        def call(*args):
            return run_py(TEAM, "--board", self.board, *args, cwd=self.tmp).stdout

        req = self.write("manual", "手動の依頼")
        self.write("watch.py", "from pathlib import Path\nif not Path('recovered').exists(): print('broken')\n")
        command = subprocess.list2cmdline([sys.executable, "watch.py"]) if sys.platform == "win32" else shlex.join([sys.executable, "watch.py"])
        call("new", "[見張り] W1", "--maker", "A", "--reviewer", "B", "--file", req)
        for watch in ("w1", "W2"):
            call("watch", "add", watch, "--cmd", command, "--maker", "A", "--reviewer", "B")
        call("watch", "run")
        result = call("watch", "run")
        self.assertIn("同名の仕事 1 が進行中", result)
        self.assertIn("W2  2回連続異常 → 仕事 2", result)
        self.write("recovered", "ok")
        self.assertIn("仕事 2 を自動終了", call("watch", "run"))
        self.assertIn("1  [見張り] W1  条件決め", call("status"))

    def test_config_checker_accepts_bom_and_reports_wrong_shape(self):
        path = self.tmp / "bom.json"
        path.write_text('{"image_quality":85,"cache":true,"cache_minutes":60}', encoding="utf-8-sig")
        self.assertEqual(run_py(CHECK_CONFIG, path).stdout, "")
        path.write_text("[]", encoding="utf-8-sig")
        result = run_py(CHECK_CONFIG, path, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("設定にはJSONオブジェクトが必要です", result.stdout)

    def test_config_quality_must_be_a_finite_number(self):
        for raw in ("NaN", "Infinity", "-Infinity", "1e400", "true", "false", "null", '"85"', "59.99", "60", "85.5"):
            with self.subTest(raw=raw):
                path = self.write("input.json", '{"cache":true,"image_quality":' + raw + '}')
                out = run_py(CHECK_CONFIG, path, check=False)
                good = raw in ("60", "85.5")
                self.assertEqual(out.returncode, 0 if good else 1)
                self.assertEqual(out.stderr, "")
                self.assertEqual(out.stdout == "", good)

    def test_withdrawn_technique_stays_withdrawn_from_prior_receivers(self):
        def call(*args, **kwargs):
            return run_py(TEAM, "--board", self.board, *args, **kwargs)

        req = self.write("request", "依頼")
        old = self.write("old", "旧技の本文")
        new = self.write("new", "改訂した技")
        reason = self.write("reason", "比較で悪化した")
        for title, number, technique in (("元の案件", 1, old), ("別の元の案件", 2, req)):
            call("new", title, "--maker", "A", "--reviewer", "B", "--file", req)
            call("agree", number, "--by", "B", "--file", req)
            call("submit", number, "--by", "A", "--file", req)
            call("review", number, "--by", "B", "--rev", 1, "--verdict", "accept", "--file", req)
            call("learn", number, "--by", "B", "--file", technique)
        call("new", "継承先", "--maker", "C", "--reviewer", "D", "--file", req, "--inherit", 2, "--inherit", 1)
        self.assertIn("旧技の本文", call("packet", 3, "--role", "maker").stdout)
        blind = call("packet", 3, "--role", "reviewer").stdout
        self.assertNotIn("旧技の本文", blind)
        self.assertEqual(call("unlearn", 1, "--by", "A", "--file", reason, check=False).returncode, 1)
        call("unlearn", 1, "--by", "B", "--file", reason)
        self.assertEqual(blind, call("packet", 3, "--role", "reviewer").stdout)
        self.assertNotIn("旧技の本文", call("techniques").stdout)
        self.assertEqual(call("new", "次の案件", "--maker", "C", "--reviewer", "D", "--file", req,
                              "--inherit", 1, check=False).returncode, 1)
        call("learn", 1, "--by", "B", "--file", new)
        call("new", "次の案件", "--maker", "C", "--reviewer", "D", "--file", req, "--inherit", 1)
        prior = call("packet", 3, "--role", "maker").stdout
        self.assertIn("継承停止（仕事 1）", prior)
        self.assertIn("前の担当から継ぐ技（仕事 2）", prior)
        self.assertNotIn("旧技の本文", prior)
        self.assertNotIn("改訂した技", prior)
        self.assertIn("改訂した技", call("packet", 4, "--role", "maker").stdout)
        audit = call("history", 1).stdout
        self.assertIn("旧技の本文", audit)
        self.assertIn("比較で悪化した", audit)

    def test_withdrawn_during_blind_review_is_not_accepted(self):
        def call(*args):
            return run_py(TEAM, "--board", self.board, *args).stdout

        req = self.write("req", "元資料")
        for n, extras in ((1, []), (2, ["--inherit", 1])):
            call("new", str(n), "--maker", "A", "--reviewer", "B", "--file", req, *extras)
            call("agree", n, "--by", "B", "--file", req)
            call("submit", n, "--by", "A", "--file", req)
            if n == 1:
                call("review", 1, "--by", "B", "--rev", 1, "--verdict", "accept", "--file", req)
                call("learn", 1, "--by", "B", "--file", self.write("private", "比較用の一文"))
        reviewer = self.write("review.py", """
import json, subprocess, sys
assert '比較用の一文' not in json.loads(sys.stdin.buffer.read())['request']
subprocess.run([sys.executable, '-I', *sys.argv[1:]], capture_output=True, check=True)
print(json.dumps({'verdict':'accept','body':'旧条件での検収'}))
""")
        profile = self.write("review.json", json.dumps({"agents": {"B": {
            "command": [sys.executable, "-I", str(reviewer), str(TEAM), "--board", str(self.board),
                        "unlearn", "1", "--by", "B", "--file", str(req)],
            "timeout_seconds": 15, "attempts_per_day": 2,
        }}}))
        failed = run_py(COORD, "--board", self.board, "--agents", profile, "--job", 2, check=False)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("実行中に仕事が更新", failed.stderr)
        self.assertIn("継承停止", call("packet", 2, "--role", "maker"))
        self.assertNotIn("継承停止", call("packet", 2, "--role", "reviewer"))
        self.assertNotIn("旧条件での検収", call("history", 2))
        self.assertIn("検収  B  版 1", call("status"))

    def test_coordinator_starts_each_turn_in_a_fresh_directory(self):
        other = self.write("private.md", "別件固有の資料")
        request = self.write("request", "添付の記録を読んで作る")
        attachment = self.write("public.md", "資料から確認した値は85")
        self.write("agent.py", """
import json
from pathlib import Path
import sys
assert not list(Path.cwd().iterdir())
ask = json.load(sys.stdin)['request']
assert '資料から確認した値は85' in ask
assert '別件固有の資料' not in ask
Path('scratch').touch()
print(json.dumps({'body': str(Path.cwd())}))
""")
        profiles = self.write("agents.json", json.dumps({"agents": {"B": {
            "command": [sys.executable, "-X", "utf8", "{config_dir}/agent.py"],
            "attempts_per_day": 3, "timeout_seconds": 10,
        }}}))
        for title, data in (("別件", other), ("対象1", attachment), ("対象2", attachment)):
            run_py(TEAM, "--board", self.board, "new", title, "--maker", "A", "--reviewer", "B",
                   "--file", request, "--attach", data)
        workdirs = []
        for number in (2, 3):
            run_py(COORD, "--board", self.board, "--agents", profiles, "--job", number, cwd=self.tmp)
            log = run_py(TEAM, "--board", self.board, "history", number).stdout
            workdirs.append(Path(log.splitlines()[-1]))
        self.assertNotEqual(*workdirs)
        self.assertTrue(all(path != self.tmp and not path.exists() for path in workdirs))

    def start_turn(self, command, *, through_cli=False):
        req = self.write("req", "引き継ぐ依頼")
        def team(*args):
            return run_py(TEAM, "--board", self.board, *args).stdout
        team("new", "引継ぎ", "--maker", "A", "--reviewer", "B", "--file", req)
        team("agree", 1, "--by", "B", "--file", self.write("terms", "当初の条件"))
        if through_cli:
            command = [sys.executable, "-I", str(CLI_AGENT), "--preset", "command", "--cmd", *command]
        retry = self.write("retry.py", """
import json, sys
prompt = json.loads(sys.stdin.buffer.read().decode("utf-8"))["request"]
assert all(x in prompt for x in ("引き継ぐ依頼", "当初の条件", "障害後の再開"))
print(json.dumps({"body": "交代した担当の案"}))
""")
        def profile(cmd):
            return {"command": cmd, "attempts_per_day": 1, "timeout_seconds": 12}
        config = self.write("agents.json", json.dumps({"agents": {
            "A": profile(command), "C": profile([sys.executable, "-I", str(retry)]),
        }}))
        def turn():
            return run_py(COORD, "--board", self.board, "--agents", config, "--job", 1,
                          "--diagnostics", self.tmp / "diag", check=False)
        failed = turn()
        with closing(sqlite3.connect(self.board)) as db:
            self.assertEqual(db.execute("SELECT state FROM executions").fetchall(), [("failed",)])
            self.assertEqual(db.execute("SELECT stage,revision FROM jobs").fetchone(), ("make", 0))
        self.assertEqual(failed.returncode, 1)
        self.assertNotIn("Traceback", failed.stderr)
        self.assertNotIn("UnicodeDecodeError", failed.stderr)
        self.assertIn("自動実行失敗", team("status"))
        team("assign", 1, "--role", "maker", "--to", "C", "--file", self.write("why", "障害後の再開"))
        second = turn()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("版 1 を保存", second.stdout)
        self.assertNotIn("自動実行失敗", team("status"))
        self.assertIn("自動実行失敗", team("history", 1))
        self.assertIn("交代した担当の案", team("packet", 1, "--role", "reviewer"))
        with closing(sqlite3.connect(self.board)) as db:
            self.assertEqual(db.execute("SELECT actor,state FROM executions ORDER BY id").fetchall(),
                             [("A", "failed"), ("C", "recorded")])
        return failed

    def test_cp932_stdout_cannot_be_accepted_as_damaged_json(self):
        cmd = [sys.executable, "-I", "-c",
               """import sys; sys.stdout.buffer.write('{"body":"日本語の案"}'.encode('cp932'))"""]
        self.assertIn("UTF-8", self.start_turn(cmd).stderr)

    def test_empty_output_and_unwritable_diagnostics_still_allow_handoff(self):
        (self.tmp / "diag").mkdir()
        result = self.start_turn([sys.executable, "-I", "-c", "import sys; sys.stderr.write('warning')"])
        self.assertIn("標準出力が空", result.stderr)
        self.assertIn("保存できません", result.stderr)

    def test_cp932_stdout_through_command_adapter(self):
        cmd = [sys.executable, "-I", "-c",
               """import sys; sys.stdout.buffer.write('{"body":"日本語の案"}'.encode('cp932'))"""]
        self.start_turn(cmd, through_cli=True)

    def test_cp932_diagnostics_and_immediate_handoff(self):
        cmd = [sys.executable, "-I", "-c",
               "import sys; sys.stderr.buffer.write('日本語の障害'.encode('cp932')); sys.exit(7)"]
        result = self.start_turn(cmd)
        self.assertIn("終了コード 7", result.stderr)
        self.assertNotIn("日本語の障害", result.stderr)
        self.assertIn("日本語の障害", (self.tmp / "diag").read_text(encoding="utf-8"))

    def test_japanese_cli_error_survives_both_pipes(self):
        cmd = [sys.executable, "-I", "-c",
               "import sys; sys.stderr.buffer.write('入力を確認'.encode()); sys.exit(3)"]
        self.start_turn(cmd, through_cli=True)
        self.assertIn("入力を確認", (self.tmp / "diag").read_text(encoding="utf-8"))

    def test_invalid_adapter_arguments_are_utf8(self):
        for script, args, text in ((OLLAMA_AGENT, ["unused", "--attach", "old"], "担当固定"),
                                   (CLI_AGENT, ["--preset", "command", "--sandbox", "read-only"], "専用")):
            self.assertIn(text, run_py(script, *args, check=False).stderr)

    def test_exact_edits_preserve_original_and_only_change_named_lines(self):
        source = self.tmp / "source.csv"
        source.write_bytes("列\r\n一\r\n二\n三".encode("utf-8-sig"))
        changes = self.write("changes.json", json.dumps([["一","二"],["二","四"]]))
        out = self.tmp / "output.csv"
        run_py(ROOT / "replace_lines.py", source, changes, out)
        self.assertEqual(out.read_bytes(), "列\r\n二\r\n四\n三".encode("utf-8-sig"))
        self.assertEqual(source.read_bytes(), "列\r\n一\r\n二\n三".encode("utf-8-sig"))
        for dest in (source, changes, out):
            before = dest.read_bytes()
            self.assertEqual(run_py(ROOT / "replace_lines.py", source, changes, dest, check=False).returncode, 1)
            self.assertEqual(before, dest.read_bytes())

    def test_line_edits_reject_ambiguous_incomplete_or_blank_changes(self):
        source = self.write("source", "見出し\n同名\n原案\n同名\n")
        out = self.tmp / "edited.txt"
        for pairs in ([], {}, ["同名"], [["同名","変更"]], [["原案","訂正"],["欠落","別案"]],
                      [["原案","訂正"],["原案","別案"]], [["原案","改\n行"]], [["原案",""]]):
            changes = self.write("pairs.json", json.dumps(pairs))
            result = run_py(ROOT / "replace_lines.py", source, changes, out, check=False)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(out.exists())


    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.board = self.tmp / "team.sqlite3"

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_multiple_answers_survive_reassignment(self):
        def call(*args):
            return run_py(TEAM, "--board", self.board, *args).stdout
        path = self.write("input.md", "案内の作成")
        call("new", "案内", "--maker", "A", "--reviewer", "B", "--file", path)
        for question, answer in (("配布先", "部内限り"), ("形式", "UTF-8")):
            call("wait", 1, "--by", "A", "--kind", "other", "--file", self.write("q", question))
            call("resume", 1, "--by", "owner", "--file", self.write("a", answer))
        call("assign", 1, "--role", "maker", "--to", "C", "--file", path)
        for role in ("maker", "reviewer"):
            packet = call("packet", 1, "--role", role)
            ordered = [packet.index(word) for word in ("配布先", "部内限り", "形式", "UTF-8")]
            self.assertEqual(ordered, sorted(ordered))

    def test_01_different_roles_and_shared_target(self):
        req = self.write("req.md", "元の依頼")
        fail = run_py(TEAM, "--board", self.board, "new", "案内文", "--maker", "A", "--reviewer", "a", "--file", req, check=False)
        self.assertNotEqual(fail.returncode, 0)
        run_py(TEAM, "--board", self.board, "new", "案内文", "--maker", "A", "--reviewer", "B", "--file", req)
        dup = run_py(TEAM, "--board", self.board, "new", "案内文", "--maker", "C", "--reviewer", "D", "--file", req, check=False)
        self.assertNotEqual(dup.returncode, 0)

    def test_02_full_loop_and_multi_inherit(self):
        req1 = self.write("req1.md", "依頼1")
        cond1 = self.write("cond1.md", "条件1")
        draft1 = self.write("draft1.md", "版1")
        rev1 = self.write("rev1.md", "修正が必要")
        draft2 = self.write("draft2.md", "版2")
        ok1 = self.write("ok1.md", "版2を確認し合格")
        tech1 = self.write("tech1.md", "技1：元資料の数値と制約を先に読む")

        run_py(TEAM, "--board", self.board, "new", "仕事1", "--maker", "A", "--reviewer", "B", "--file", req1)
        run_py(TEAM, "--board", self.board, "agree", "1", "--by", "B", "--file", cond1)
        run_py(TEAM, "--board", self.board, "submit", "1", "--by", "A", "--file", draft1)
        # 古い版番号の検収は拒否
        bad_rev = run_py(TEAM, "--board", self.board, "review", "1", "--by", "B", "--rev", "2", "--verdict", "accept", "--file", ok1, check=False)
        self.assertNotEqual(bad_rev.returncode, 0)
        run_py(TEAM, "--board", self.board, "review", "1", "--by", "B", "--rev", "1", "--verdict", "revise", "--file", rev1)
        run_py(TEAM, "--board", self.board, "submit", "1", "--by", "A", "--file", draft2)
        run_py(TEAM, "--board", self.board, "review", "1", "--by", "B", "--rev", "2", "--verdict", "accept", "--file", ok1)
        run_py(TEAM, "--board", self.board, "learn", "1", "--by", "B", "--file", tech1)

        # 仕事2でも技を残し、仕事3で1と2の両方を継承
        run_py(TEAM, "--board", self.board, "new", "仕事2", "--maker", "A", "--reviewer", "B", "--file", req1)
        run_py(TEAM, "--board", self.board, "agree", "2", "--by", "B", "--file", cond1)
        run_py(TEAM, "--board", self.board, "submit", "2", "--by", "A", "--file", draft2)
        run_py(TEAM, "--board", self.board, "review", "2", "--by", "B", "--rev", "1", "--verdict", "accept", "--file", ok1)
        tech2 = self.write("tech2.md", "技2：未確認の効果は書かない")
        run_py(TEAM, "--board", self.board, "learn", "2", "--by", "B", "--file", tech2)

        run_py(TEAM, "--board", self.board, "new", "仕事3", "--maker", "C", "--reviewer", "D", "--file", req1, "--inherit", "1", "--inherit", "2")
        pkt = run_py(TEAM, "--board", self.board, "packet", "3", "--role", "maker").stdout
        self.assertIn("技1：元資料の数値と制約を先に読む", pkt)
        self.assertIn("技2：未確認の効果は書かない", pkt)

    def test_03_assign_handover_and_close_reopen(self):
        req = self.write("req.md", "依頼")
        hand = self.write("hand.md", "交代理由：時間切れ。次は版1の根拠を確認。")
        reason = self.write("reason.md", "不要になったため終了")
        run_py(TEAM, "--board", self.board, "new", "対象X", "--maker", "A", "--reviewer", "B", "--file", req)
        run_py(TEAM, "--board", self.board, "assign", "1", "--role", "maker", "--to", "C", "--file", hand)
        pkt = run_py(TEAM, "--board", self.board, "packet", "1", "--role", "maker").stdout
        self.assertIn("交代理由：時間切れ", pkt)
        run_py(TEAM, "--board", self.board, "close", "1", "--by", "C", "--file", reason)
        # 終了済みは同じ対象を再受付できる
        run_py(TEAM, "--board", self.board, "new", "対象X", "--maker", "C", "--reviewer", "D", "--file", req)
        # 終了済みの仕事は --inherit できない
        bad_inh = run_py(TEAM, "--board", self.board, "new", "対象Y", "--maker", "C", "--reviewer", "D", "--file", req, "--inherit", "1", check=False)
        self.assertNotEqual(bad_inh.returncode, 0)

    def test_04_wait_resume_and_coordinator_skips_waiting(self):
        req = self.write("req.md", "公開依頼")
        wait_f = self.write("wait.md", "社外公開の最終許可が必要")
        res_f = self.write("res.md", "オーナー承認済み")
        run_py(TEAM, "--board", self.board, "new", "公開物", "--maker", "A", "--reviewer", "B", "--file", req)
        run_py(TEAM, "--board", self.board, "wait", "1", "--by", "B", "--kind", "send", "--file", wait_f)
        st = run_py(TEAM, "--board", self.board, "status").stdout
        self.assertIn("確認待ち", st)
        self.assertIn("外部送信・公開", st)

        agents = self.write("agents.json", json.dumps({
            "agents": {
                "A": {"command": [sys.executable, "-c", "print('{\"body\":\"ok\"}')"], "timeout_seconds": 10, "attempts_per_day": 5},
                "B": {"command": [sys.executable, "-c", "print('{\"body\":\"cond\"}')"], "timeout_seconds": 10, "attempts_per_day": 5},
            }
        }))
        out = run_py(COORD, "--board", self.board, "--agents", agents).stdout
        self.assertIn("実行する順番はありません", out)

        run_py(TEAM, "--board", self.board, "resume", "1", "--by", "owner", "--file", res_f)
        out2 = run_py(COORD, "--board", self.board, "--agents", agents).stdout
        self.assertIn("仕事 1 の条件を登録", out2)

    def test_05_priority_order_in_coordinator(self):
        req = self.write("req.md", "依頼")
        run_py(TEAM, "--board", self.board, "new", "低優先", "--maker", "A", "--reviewer", "B", "--file", req, "--priority", "0.5")
        run_py(TEAM, "--board", self.board, "new", "高優先", "--maker", "A", "--reviewer", "B", "--file", req, "--priority", "2.5")
        agents = self.write("agents.json", json.dumps({
            "agents": {
                "B": {"command": [sys.executable, "-I", "-X", "utf8", "-c", "print('{\"body\":\"条件OK\"}')"], "timeout_seconds": 10, "attempts_per_day": 5},
            }
        }))
        out = run_py(COORD, "--board", self.board, "--agents", agents).stdout
        self.assertIn("仕事 2 の条件を登録", out)

    def test_weighted_wait_is_optional_and_obeys_stage_and_last_attempt(self):
        import time
        req = self.write("req.md", "依頼")
        profile = self.write("agents.json", json.dumps({"agents": {"B": {
            "command": [sys.executable, "-I", "-c", """print('{"body":"OK"}')"""],
            "attempts_per_day": 10, "timeout_seconds": 5,
        }}}))

        def call(*args):
            return run_py(TEAM, "--board", self.board, *args).stdout

        def turn(*args):
            run_py(COORD, "--board", self.board, "--agents", profile, *args)
            with closing(sqlite3.connect(self.board)) as db:
                return db.execute("SELECT job FROM executions ORDER BY id DESC LIMIT 1").fetchone()[0]

        for index in range(1, 7):
            call("new", str(index), "--maker", "A", "--reviewer", "B", "--file", req,
                 "--priority", "0.5" if index < 3 else "3")
        with closing(sqlite3.connect(self.board)) as db:
            db.execute("UPDATE jobs SET updated_at=? - CASE id WHEN 1 THEN 36000 WHEN 2 THEN 30000 ELSE 300 END",
                       (time.time(),))
            db.commit()
        self.assertEqual(turn(), 3)
        self.assertEqual(turn("--weighted-wait"), 1)
        now = time.time()
        with closing(sqlite3.connect(self.board)) as db:
            db.execute("INSERT INTO executions VALUES (NULL,2,'B',?,?,'failed')", (now, now+15))
            db.commit()
        self.assertEqual(turn("--weighted-wait"), 4)
        self.assertEqual(turn("--weighted-wait", "--job", 2), 2)
        call("submit", 1, "--by", "A", "--file", req)
        self.assertEqual(turn("--weighted-wait", "--job", 5), 5)
        with closing(sqlite3.connect(self.board)) as db:
            db.execute("UPDATE jobs SET updated_at=? WHERE id=6", (time.time()-36000,))
            db.commit()
        # The configured agent does not return a verdict. Its failed attempt
        # still proves that the reviewer took precedence over ordinary jobs.
        result = run_py(COORD, "--board", self.board, "--agents", profile, "--weighted-wait", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("仕事 1 ／ B", result.stderr)
        self.assertIn("accept", result.stderr)


    def test_06_watch_two_failures_and_auto_recovery(self):
        flag = self.tmp / "broken.flag"
        flag.write_text("1", encoding="utf-8")
        checker = self.write(
            "check_state.py",
            f"from pathlib import Path\nimport sys\nif Path({str(flag)!r}).exists():\n    print('設定異常を検知')\n    sys.exit(1)\n",
        )
        cmd = f'"{sys.executable}" -I "{checker}"'
        run_py(TEAM, "--board", self.board, "watch", "add", "状態監視", "--cmd", cmd, "--maker", "A", "--reviewer", "B")
        r1 = run_py(TEAM, "--board", self.board, "watch", "run").stdout
        self.assertIn("異常(1回目)", r1)
        self.assertIn("仕事はまだありません", run_py(TEAM, "--board", self.board, "status").stdout)

        r2 = run_py(TEAM, "--board", self.board, "watch", "run").stdout
        self.assertIn("2回連続異常", r2)
        self.assertIn("[見張り] 状態監視", run_py(TEAM, "--board", self.board, "status").stdout)

        # 回復すると自動終了
        flag.unlink()
        r3 = run_py(TEAM, "--board", self.board, "watch", "run").stdout
        self.assertIn("正常回復", r3)
        self.assertIn("終了", run_py(TEAM, "--board", self.board, "status").stdout)

    def test_07_improve_lifecycle_keep_and_revert(self):
        plan = self.write("plan.md", "改善案：添付資料を明示する")
        ev = self.write("ev.md", "実測：差し戻しが60%から15%へ低下")
        out = run_py(
            TEAM, "--board", self.board, "improve", "add", "資料添付の明示",
            "--metric", "初回差し戻し率", "--baseline", "60%", "--target", "20%",
            "--judge-after", "0", "--by", "lead", "--file", plan,
        ).stdout
        self.assertIn("改善 1 を登録", out)
        lst = run_py(TEAM, "--board", self.board, "improve", "list").stdout
        self.assertIn("判定到来", lst)
        judged = run_py(
            TEAM, "--board", self.board, "improve", "judge", "1",
            "--verdict", "keep", "--result", "15%", "--by", "reviewer", "--file", ev,
        ).stdout
        self.assertIn("残す（keep）", judged)

    def test_improve_rejects_dates_the_platform_cannot_represent(self):
        plan = self.write("plan.md", "検収時に資料を添える")
        args = ("--board", self.board, "improve", "add", "判定日の確認",
                "--metric", "差し戻し件数", "--baseline", "2", "--target", "1",
                "--by", "lead", "--file", plan)
        for days in ("NaN", "Infinity", "-Infinity", "1e400", "1e99"):
            with self.subTest(days=days):
                result = run_py(TEAM, *args, f"--judge-after={days}", check=False)
                self.assertEqual(result.returncode, 1)
                self.assertIn("--judge-after", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        result = run_py(TEAM, *args, "--judge-after=1.5")
        self.assertIn("改善 1 を登録", result.stdout)

    def test_08_coordinator_rejects_weak_and_echo_replies(self):
        req = self.write("req.md", "依頼")
        run_py(TEAM, "--board", self.board, "new", "検査", "--maker", "A", "--reviewer", "B", "--file", req)
        agents_bad_scope = self.write("agents1.json", json.dumps({
            "agents": {
                "B": {"command": [sys.executable, "-c", "print('{\"body\":\"{\"}')"], "timeout_seconds": 10, "attempts_per_day": 5},
            }
        }))
        res = run_py(COORD, "--board", self.board, "--agents", agents_bad_scope, check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("読める文章", res.stderr)

        # 正常に条件・提出まで進めた後、実物の写しだけの検収は拒否
        run_py(TEAM, "--board", self.board, "agree", "1", "--by", "B", "--file", self.write("c.md", "条件OK"))
        run_py(TEAM, "--board", self.board, "submit", "1", "--by", "A", "--file", self.write("d.md", "成果物テキスト"))
        agents_echo = self.write("agents2.json", json.dumps({
            "agents": {
                "B": {"command": [sys.executable, "-I", "-X", "utf8", "-c", "print('{\"verdict\":\"accept\",\"body\":\"成果物テキスト\"}')"], "timeout_seconds": 10, "attempts_per_day": 5},
            }
        }))
        res2 = run_py(COORD, "--board", self.board, "--agents", agents_echo, check=False)
        self.assertNotEqual(res2.returncode, 0)
        self.assertIn("実物の写し", res2.stderr)

    def test_09_cli_agent_custom_command_and_diagnostics(self):
        req = self.write("req.md", "依頼")
        run_py(TEAM, "--board", self.board, "new", "CLI連携", "--maker", "A", "--reviewer", "B", "--file", req)
        echo_script = self.write(
            "mock_cli.py",
            "import json, sys\n_ = sys.stdin.read()\nprint('```json\\n' + json.dumps({'body': '受け手条件：数値が一致すること'}, ensure_ascii=False) + '\\n```')\n",
        )
        agents = self.write("agents_cli.json", json.dumps({
            "agents": {
                "B": {
                    "command": [sys.executable, "-I", str(CLI_AGENT), "--preset", "command", "--cmd", sys.executable, "-I", "-X", "utf8", str(echo_script)],
                    "timeout_seconds": 20,
                    "attempts_per_day": 3,
                }
            }
        }))
        out = run_py(COORD, "--board", self.board, "--agents", agents).stdout
        self.assertIn("仕事 1 の条件を登録", out)
        self.assertIn("受け手条件：数値が一致すること", run_py(TEAM, "--board", self.board, "history", 1).stdout)

        # エラー時の診断ファイル出力
        fail_script = self.write("fail_cli.py", "import sys; sys.stderr.write('DIAG_ERR_LINE\\n'); sys.exit(2)\n")
        agents_fail = self.write("agents_fail.json", json.dumps({
            "agents": {
                "A": {"command": [sys.executable, "-I", str(fail_script)], "timeout_seconds": 10, "attempts_per_day": 2}
            }
        }))
        diag = self.tmp / "diag.txt"
        res = run_py(COORD, "--board", self.board, "--agents", agents_fail, "--diagnostics", diag, check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("DIAG_ERR_LINE", diag.read_text(encoding="utf-8"))

    def test_10_legacy_board_migration_and_practice_files(self):
        # 旧スキーマの台帳をそのまま開けること
        with closing(sqlite3.connect(self.board)) as db:
            with db:
                db.executescript("""
                    CREATE TABLE jobs (
                        id INTEGER PRIMARY KEY, target TEXT NOT NULL, target_key TEXT NOT NULL,
                        request TEXT NOT NULL, maker TEXT NOT NULL, reviewer TEXT NOT NULL,
                        stage TEXT NOT NULL DEFAULT 'scope', acceptance TEXT,
                        revision INTEGER NOT NULL DEFAULT 0, source INTEGER, technique TEXT
                    );
                    INSERT INTO jobs VALUES (1, '旧仕事', '旧仕事', '依頼', 'A', 'B', 'accepted', '条件', 1, NULL, '旧技');
                """)
        ov = run_py(TEAM, "--board", self.board, "overview").stdout
        self.assertIn("旧仕事", ov)
        # 同梱の練習題が揃っていること
        for rel in (
            "practice/job1_config/README.md",
            "practice/job1_config/config.json",
            "practice/job1_config/timing.csv",
            "practice/job1_config/request.md",
            "practice/job2_release_note/README.md",
            "practice/job2_release_note/settings.json",
            "practice/job2_release_note/metrics.csv",
            "practice/job2_release_note/draft_notes.txt",
            "practice/job2_release_note/request.md",
            "practice/check_config.py",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"missing {rel}")
        # check_config.py の異常検知と正常通過を確認
        bad = run_py(ROOT / "practice/check_config.py", ROOT / "practice/job1_config/config.json", check=False)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("cache", bad.stdout)
        good_cfg = self.write("good_config.json", json.dumps({"image_quality": 85, "cache": True, "cache_minutes": 60}))
        good = run_py(ROOT / "practice/check_config.py", good_cfg)
        self.assertEqual(good.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
