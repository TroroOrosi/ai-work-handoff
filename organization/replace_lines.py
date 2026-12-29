"""Apply reviewed whole-line edits to a new local UTF-8 text file."""
import argparse
import json
from pathlib import Path
import sys


def apply_changes(original, changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError("修正前と修正後の行を組にした配列が必要です。")
    edits = {}
    for pair in changes:
        if not (isinstance(pair, list) and len(pair) == 2
                and all(isinstance(s, str) and s.strip() and "\r" not in s and "\n" not in s for s in pair)):
            raise ValueError("修正前と修正後はそれぞれ空でない1行にしてください。")
        before, after = pair
        if before == after or before in edits:
            raise ValueError("同じ行の再指定や変更のない指定は使えません。")
        edits[before] = after
    # Match on the original, never on the result of a preceding edit.
    seen = set()
    output = []
    for line in original.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        if body in edits:
            if body in seen:
                raise ValueError("修正前と一致する行が複数あります。原本で対象を確認してください。")
            seen.add(body)
            line = edits[body] + line[len(body):]
        output.append(line)
    if len(seen) != len(edits):
        raise ValueError("一致しない修正前の行があります。版と空白を確かめてください。")
    return "".join(output)


def main():
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("changes", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        data = args.source.read_bytes()
        encoding = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
        pairs = json.loads(args.changes.read_text(encoding="utf-8-sig"))
        result = apply_changes(data.decode(encoding), pairs).encode(encoding)
        with args.output.open("xb") as dest:
            dest.write(result)
    except FileExistsError:
        parser.exit(1, "出力先が既にあります。新しいファイル名を指定してください。\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
