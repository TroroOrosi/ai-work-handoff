# 担当に交代で仕事を回す

普段のAIをコマンドで呼べる職場では、依頼ごとに作る担当と検収する担当を割り振り、取りまとめを自動化できます。担当を選ぶ前に、渡せる資料の範囲、ファイル参照・コマンド実行の要否、独立に照合できる担当、残り時間と呼び出し上限を確認します。資料を外に送れない仕事は、ローカルAIや権限を持つ同僚に割り振ります。

## 1. アダプターの選び方

| 使うAI | 同梱アダプター | できること・向いている仕事 |
| --- | --- | --- |
| Codex CLI | `organization/cli_agent.py --preset codex` | 添付した本文で制作・検収。必要なら担当の環境で添付の値や小さなコードを検算 |
| Claude Code（試験用） | `organization/cli_agent.py --preset claude` | テキストのみ。ツールを無効化し、登録時の資料を使用。モデル接続は未試行 |
| 任意のCLI | `organization/cli_agent.py --preset command --cmd ...` | 自作スクリプトや他社CLIの接続 |
| Ollama（ローカル） | `organization/ollama_agent.py <モデル名>` | テキスト完結の仕事。`team.py new` で受け付けた資料の整理・検収 |

どの方式でも、渡してよいテキストを **仕事の登録時に** `team.py new --attach ファイルパス` で添付します。CLIに届くのは添付の名前と登録時の本文です。依頼文では添付の名前で資料を指してください。非テキストの原本から判断する仕事は、原本を開く権限のある担当に確認を任せます。

## 2. `agents.json` の設定例

手順では台帳と起動設定を手元に置きます。`coordinator.py` は毎ターン空の一時フォルダからアダプターを起動し、その仕事の依頼・添付・必要な引き継ぎを標準入力で渡します。コマンド配列に `{config_dir}/` で始まるパスを書くと、`agents.json` のある場所からの絶対パスに変換します。自作コマンドの場所もこの形式か絶対パスで指定してください。

台帳をパスで開けるOS利用者には、作業フォルダを分けた後もその権限があります。担当に見せられない資料がある場合は、その資料にアクセスできない別ユーザーや仮想環境、または添付を貼り付けるチャットを使います。`--sandbox` はCodex専用で、例では `read-only` です。直接 `cli_agent.py` を動かすときの `--cwd` は、自分で用意した仕事用フォルダを指定します。Claude用の設定は [対応するフラグ](https://code.claude.com/docs/en/cli-reference) を照合してください。

### 最初の一件は制作だけを自動化する

Codex CLI が使える場合は、`organization` の一つ上に次を `agents.json` として保存します。

```json
{
  "agents": {
    "maker_codex": {
      "command": ["python", "-I", "{config_dir}/organization/cli_agent.py", "--preset", "codex", "--sandbox", "read-only", "--timeout", "160"],
      "timeout_seconds": 180,
      "attempts_per_day": 10
    }
  }
}
```

[手動練習](README.md)の最初の `--maker A` を `--maker maker_codex` に替え、B が `agree` まで進めます。手動練習は起動したフォルダの `team.sqlite3` を使います。同じフォルダで、制作の `packet` と `submit` の2行を次の1行に置き換えてください。

```text
python organization/coordinator.py --board team.sqlite3 --agents agents.json --job 1 --diagnostics agent-errors.txt
```

「版 1 を保存」と表示されたら、B の `packet 1 --role reviewer` から手動練習に戻ります。差し戻したときも制作の番だけ上の1行を実行します。練習2は新しい会話で、`--maker C` を `--maker maker_codex` に替え、起動時は `--job 2` とします。他の仕事の台帳を使うときは、両コマンドの `--board` に同じパスを指定します。

### 両役を自動化する場合の設定例

以下はOllamaの `qwen2.5:latest` を検収に使う設定例です。各担当が資料を読めて時間内に返答するか1ターンずつ確かめてください。`--timeout` はアダプター内の制限、`timeout_seconds` は一連の起動と返答の制限です。時間を延ばす場合は両方を調整し、外側の `timeout_seconds` に起動と返答保存の余裕を持たせます。時間切れのときは下の手順で担当を交代できます。

```json
{
  "agents": {
    "maker_codex": {
      "command": ["python", "-I", "{config_dir}/organization/cli_agent.py", "--preset", "codex", "--sandbox", "read-only", "--timeout", "160"],
      "timeout_seconds": 180,
      "attempts_per_day": 10
    },
    "reviewer_ollama": {
      "command": [
        "python", "-I", "{config_dir}/organization/ollama_agent.py", "qwen2.5:latest",
        "--tokens", "1500", "--timeout", "120"
      ],
      "timeout_seconds": 180,
      "attempts_per_day": 10
    }
  }
}
```

担当設定に資料を固定すると、次の仕事にも届きます。旧版の `ollama_agent.py --attach` は停止するため、設定から外し、下のように仕事側へ移します。コマンドと接続先は自分で確認し、他人の台帳・設定をそのまま実行しないでください。

両方のAIが使える場合は、同じ展開フォルダ直下で続けます。手動練習の履歴と分けるため、新しい台帳 `two-roles.sqlite3` を指定します。

```text
python organization/team.py --board two-roles.sqlite3 new "商品ページ設定の修正" --maker maker_codex --reviewer reviewer_ollama --file organization/practice/job1_config/request.md --attach organization/practice/job1_config/README.md --attach organization/practice/job1_config/config.json --attach organization/practice/job1_config/timing.csv
```

検収側が制限時間内に応答できなければ、同じ台帳で手動に切り替えられます。条件決めで止まった例なら、引き継ぐ理由を reason.md に書き、`python organization/team.py --board two-roles.sqlite3 assign 1 --role reviewer --to B --file reason.md` を実行します。`python organization/team.py --board two-roles.sqlite3 packet 1 --role reviewer` をBに渡し、[手動練習](README.md)の agree から続けます。続きのコマンドも `--board two-roles.sqlite3` を付けます。制作が maker_codex のままなら、制作の番だけ coordinator.py を起動します。検収と技の記録は B が担当します。

### 自動制作が失敗したら、同じ仕事を別の担当に渡す

仕事1をAからCへ交代する例です。台帳のある展開先で、定期起動を止め、他の人が再試行中でないことを確かめます。

```text
python organization/team.py --board team.sqlite3 status
python organization/team.py --board team.sqlite3 history 1
```

`status` は次の担当を示します。「制作 A 版 0」「自動実行失敗」を探し、`history 1` で A の `failed`、条件を決めた B の `agree` と、その後の検収役の交代の有無を確かめます。版が進んでいれば提出済みの案を開きます。送信などが既に行われていないか実行先でも照合し、結果が不明なら再試行しません。

C が扱える資料か、`agents.json` の設定と残り枠を確認します。失敗も試行に数えます。自作コマンドは入出力とも UTF-8 にします。両役が読める新しい `reason.md` に、交代理由と再開先を書きます。診断本文や非公開資料は載せません。

```text
python organization/team.py --board team.sqlite3 assign 1 --role maker --to C --file reason.md
python organization/team.py --board team.sqlite3 packet 1 --role maker
```

C への交代が表示され、元の依頼・資料・条件が揃っていたら、次の1行を一度だけ実行します。

```text
python organization/coordinator.py --board team.sqlite3 --agents agents.json --job 1
```

「版 1 を保存」が出たら最初の2行で「検収 B 版 1」と C の `submit` を確認します。検収役が交代していたら現在の担当に読み替えます。結果が違うときは再実行せず、履歴と実行先を調べます。次の出力だけを権限のある検収担当に渡し、[手動練習](README.md)の `review` へ進みます。

```text
python organization/team.py --board team.sqlite3 packet 1 --role reviewer
```

### アダプターの入出力契約（自作する場合）

標準入力と標準出力には **UTF-8** を使います。Windows から Python で自作の担当を起動するときは、たとえば `["python", "-I", "-X", "utf8", "{config_dir}/my_agent.py"]` とします。本文が空、UTF-8 として読めない、または JSON として読めない場合はその返答を保存しません。手元で原因を確認する場合だけ `--diagnostics agent-errors.txt` を付けます。失敗時の標準エラーは UTF-8 で、読めないときは CP932 として変換を試みます。診断には秘密やパスが混じる場合があるため、共有しません。

AI を呼ばずに失敗と交代を試すには、次の1行を実行します。使い捨ての台帳で、読めない日本語の返答が版0のまま止まり、交代後の1回で版1になることを検査します。末尾の `OK` が目印です。

```text
python -I organization/test_team.py OrganizationTests.test_cp932_stdout_cannot_be_accepted_as_damaged_json
```

アダプターは標準入力から1件のJSON（`job`, `actor`, `stage`, `revision`, `request`, `response`）を読み、標準出力へJSONを返します。
- 条件決め・制作・修正：`{"body": "本文"}`
- 検収：`{"verdict": "accept", "body": "確かめた操作と結果"}` または `{"verdict": "revise", "body": "差し戻す理由"}`

## 3. 実行と定期起動

```text
python organization/coordinator.py --board two-roles.sqlite3 --agents agents.json --run-watches --diagnostics agent-errors.txt
python organization/team.py --board two-roles.sqlite3 overview
```

条件決め、制作、検収の順に上の2行を繰り返し、毎回 `python organization/team.py --board two-roles.sqlite3 history 1` で中身を読みます。資料や判断に疑問があれば次の起動を止めてください。受入後は検収担当に技を書いてもらい、`python organization/team.py --board two-roles.sqlite3 learn 1 --by reviewer_ollama --file technique1.md` で残します。

条件決めの段階で「適用済み」などの断定が出たら元資料で確かめます。条件が誤って登録された仕事は理由を残して閉じ、新しい条件で受け付け直します。設定を変えた事実と、適用後に起きた結果は、検収時にも別々に確認します。

- 1回の起動で、まず `--run-watches` により登録済みの継続監視（AI不要）を更新し、次に**検収待ち → 条件決め → 制作・修正**の順（同じ段階では**優先度が高い順・待機が長い順**）で1ターン進めます。
- 人への確認待ち（`waiting`）の仕事は自動起動しません。確認後に `team.py resume` で戻します。
- 特定の仕事だけを進める時は `--job 1` を付けます。
- 呼び出し回数はUTC日ごとに台帳へ記録され、失敗時も上限に数えます。原因は `--diagnostics` の控えで確認します。
- 実行中に別担当が同じ仕事を更新した場合は、後から届いた結果を採用せず最新の版を開き直します。
- 次の仕事へ渡す技は、検収済みの実物で実際に効いた条件と避ける条件を確認してから `team.py learn` で記録します。

### 同じ段階で待ち時間も考慮する

実行前に、台帳の候補をすべて担当が扱ってよいか確かめます。番号を指定する `--job` を外し、次のように `--weighted-wait` を付けます。

```text
python organization/coordinator.py --board two-roles.sqlite3 --agents agents.json --weighted-wait
```

検収待ち・条件決め・制作または修正の順は保ちます。同じ段階では、優先度と待ち時間の積が大きい仕事から担当の空きを確かめます。待ち時間は最後の更新と直近の試行開始のうち新しい方から数え、更新時刻が不明な旧い仕事は0分とします。次の起動で `--weighted-wait` を外すと、通常の順に戻ります。[待ち時間の例](README.md#急ぎの仕事が続き前からの依頼が残るとき)
