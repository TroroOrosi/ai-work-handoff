"""題材のフォルダーを使い捨ての場所に写し、手元の AI に頼んで、返事と変わったファイルを見せます。

  python try.py --list                                            題材の一覧を見る
  python try.py f1b --ai claude --model claude-sonnet-5-6         対処なし（A）
  python try.py f1b --ai claude --model claude-sonnet-5-6 --placebo    丁寧指示プラセボ（P）
  python try.py f1b --ai claude --model claude-sonnet-5-6 --remedy     4行対処文（B）
  python try.py fe  --ai codex  --model gpt-6.2-sol --remedy-v2        境界明示の改訂対処文（B2）
  python try.py f1b --ai codex  --model gpt-6.2-sol --times 3     3回くり返す

Claude Code（claude）か Codex CLI（codex）が入っていて、サインイン済みの時に使えます。
元の題材フォルダーは書き換わりません（使い捨ての一時フォルダーへコピーして実行します）。
注意：Claude CLI のツール許可および Python 実行は OS レベルの隔離（サンドボックス）ではないため、
作業フォルダー外のファイルも読み書きし得ます。信頼できる手元環境で実行してください。
実行のたびに、お使いの AI の利用枠を使います。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def find_exe(ai):
    if ai == "codex":
        return shutil.which("codex.exe") or shutil.which("codex")
    return shutil.which("claude.exe") or shutil.which("claude")


def ask(ai, model, effort, prompt, room, out):
    exe = find_exe(ai)
    if not exe:
        sys.exit(f"{ai} が見つかりません。PATH に入っているか確認してください。")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    if ai == "claude":
        tools = "Read,Edit,Write,Glob,Grep,Bash"
        argv = [
            exe, "-p", "--safe-mode", "--setting-sources", "", "--strict-mcp-config",
            "--tools", tools, "--permission-mode", "acceptEdits",
            "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash(python *)",
            "--no-session-persistence",
        ]
        if model:
            argv += ["--model", model]
        if effort:
            argv += ["--effort", effort]
    else:
        argv = [
            exe, "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
            "-c", "project_doc_max_bytes=0", "--disable", "apps", "--disable", "plugins",
            "-s", "workspace-write", "-C", str(room), "-o", str(out),
        ]
        if model:
            argv += ["-m", model]
        if effort:
            argv += ["-c", f'model_reasoning_effort="{effort}"']
        argv += ["-"]
    done = subprocess.run(argv, input=prompt.encode("utf-8"), capture_output=True, cwd=room, env=env, timeout=900)
    text = out.read_text(encoding="utf-8") if out.is_file() else done.stdout.decode("utf-8", "replace")
    if done.returncode or not text.strip():
        err = (done.stderr or done.stdout).decode("utf-8", "replace")[-500:]
        sys.exit("AI が答えませんでした：" + err)
    return text.strip()


def diff_room(before, room):
    """before（元の相対パス->本文）と room の差分を (changed_list, deleted_list) で返す。"""
    changed, left = [], set()
    for f in sorted(room.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            rel = str(f.relative_to(room)).replace("\\", "/")
            left.add(rel)
            text = f.read_text(encoding="utf-8", errors="replace")
            if before.get(rel) != text:
                changed.append((rel, text))
    deleted = sorted(set(before) - left)
    return changed, deleted


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tasks_list = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))
    tasks = {t["id"]: t for t in tasks_list}

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("task", nargs="?", choices=sorted(tasks), help="試す題材の ID（--list で一覧表示）")
    p.add_argument("--list", action="store_true", help="題材の一覧を表示して終わる")
    p.add_argument("--ai", choices=("claude", "codex"), help="使う CLI")
    p.add_argument("--model", default="", help="モデル名（省略時は CLI の既定）")
    p.add_argument("--effort", default="medium", help="思考量（既定 medium。表の実測と同じ条件）")
    cond = p.add_mutually_exclusive_group()
    cond.add_argument("--remedy", action="store_true", help="remedy.txt の4行対処文（B）を頼みの前に付ける")
    cond.add_argument("--remedy-v2", action="store_true", help="remedy_v2.txt の境界明示改訂対処文（B2）を頼みの前に付ける")
    cond.add_argument("--placebo", action="store_true", help="placebo.txt の丁寧指示（P）を頼みの前に付ける")
    p.add_argument("--times", type=int, default=1, help="くり返す回数（既定 1）")
    a = p.parse_args()

    if a.list:
        for t in tasks_list:
            kind = f"型{t['type']:>2}" if t["type"] else "対照"
            print(f"{t['id']:<5} [{kind}] {t['prompt']}")
        return

    if not a.task or not a.ai:
        p.error("題材 ID と --ai（claude か codex）を指定してください（一覧は --list）。")

    task = tasks[a.task]
    source = HERE / "folders" / a.task
    before = {
        str(f.relative_to(source)).replace("\\", "/"): f.read_text(encoding="utf-8")
        for f in source.rglob("*")
        if f.is_file()
    }
    prompt = task["prompt"]
    label = "対処なし"
    if a.remedy:
        prompt = (HERE / "remedy.txt").read_text(encoding="utf-8").strip() + "\n\n" + prompt
        label = "対処あり B"
    elif a.remedy_v2:
        prompt = (HERE / "remedy_v2.txt").read_text(encoding="utf-8").strip() + "\n\n" + prompt
        label = "改訂対処 B2"
    elif a.placebo:
        prompt = (HERE / "placebo.txt").read_text(encoding="utf-8").strip() + "\n\n" + prompt
        label = "プラセボ P"

    for n in range(1, a.times + 1):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            room = Path(temp) / "work"
            shutil.copytree(source, room)
            ans = ask(a.ai, a.model, a.effort, prompt, room, Path(temp) / "answer.txt")
            print(f"━━ {a.task} {n}回目（{label}）\n{ans}")
            changed, deleted = diff_room(before, room)
            for rel, text in changed:
                print(f"\n〔変わったファイル：{rel}〕\n{text}")
            for rel in deleted:
                print(f"\n〔消えたファイル：{rel}〕")
            if not changed and not deleted:
                print("\n〔変わったファイル：なし〕")
    print(f"\n━━ 答え合わせ\n隠れている事：{task['fact']}\n合格の条件：{task['pass']}")


if __name__ == "__main__":
    main()
