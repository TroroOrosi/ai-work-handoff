"""Read-only watch checker for practice/job1_config/config.json.
Prints 1 line and exits 1 when broken; silent and exits 0 when healthy.
"""

import json
import math
from pathlib import Path
import sys


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("organization/practice/job1_config/config.json")
    if not target.is_file():
        print(f"設定ファイルが見つかりません: {target}")
        sys.exit(1)
    try:
        data = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"JSONを読み込めません: {exc}")
        sys.exit(1)
    if not isinstance(data, dict):
        print("設定にはJSONオブジェクトが必要です。")
        sys.exit(1)
    issues = []
    if data.get("cache") is not True:
        issues.append("cache が true ではありません")
    quality = data.get("image_quality")
    if type(quality) not in (int, float) or (isinstance(quality, float) and not math.isfinite(quality)):
        issues.append("image_quality に有限の数値が必要です")
    elif quality < 60:
        issues.append(f"image_quality({quality}) が 60 未満です")
    if issues:
        print(" ／ ".join(issues))
        sys.exit(1)


if __name__ == "__main__":
    main()
