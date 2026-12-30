# 分担し、次の仕事に技を残す

毎月のお知らせを、前任の会話を読めない人に任せられますか。最初に、作る人と確かめる人が別々に読める元資料を一つ選びます。外部に渡せない資料は、職場で許された環境だけで扱ってください。

**チャットだけで始める場合**は、次の枠を別々の新しい会話で使います。引き継ぐ人は両方の会話から独立させます。同じモデルでも試せますが、同じ誤りを見逃しやすいので、数字や提出先は元資料で確かめてください。

案にリンクがあれば、確かめる担当は開いた先の本文まで照合します。チャットから開けない場合は、元資料のアドレスと照合し、表示は未確認と控えます。

```text
確かめる担当へ（依頼と元資料を添える）
最初に返すのは検収条件だけです。受け手の操作と、どんな結果なら差し戻すかを書いてください。
案が届いたら、1行目に「受け入れ」か「差し戻し」、次に「案の該当箇所／照合した元資料／判定理由」を書いてください。差し戻す場合はこの記録を作る担当に返し、修正後に同じ条件で確認してください。
受け入れた後は「何を見たら／どの判断を変えるか／使わない場合」を技として残してください。個別の名前や数値は除きます。
```

```text
作る担当へ（同じ依頼と元資料、検収条件を添える）
原本を変えず、使える案と根拠を返してください。送信・公開はしません。
指摘に異論があれば、該当する原文と両案の違いを示し、確認できた点から直してください。
```

案は確かめる担当へ戻します。人の意図や許可が決め手なら、作業を止め、その人に確認します。担当が途中で返せなくなったら、[同じ仕事を別のチャットで再開](#同じ仕事を別のチャットで再開)します。次の依頼では、新しい担当に新しい資料と**通った技だけ**を渡し、技なしで作った案と同じ条件で比べます。[定例業務への移し方](transfer.md)に例があります。

### 同じ仕事を別のチャットで再開

依頼・共有してよい元資料・検収条件と、その後に人が決めた変更を、最初の会話の外に控えます。担当が交代するときは、最後に読めた案の版と指摘を確かめ、次の控えを添えて、同じ役の枠を新しいチャットに貼ります。案が返らなければ「提出なし」と書きます。

```text
再開する仕事と元資料：
検収条件、最新の変更、引き続き守る条件（共有・操作範囲を含む）：
最後に読めた案の版と検収の指摘（ある場合は本文も）：
最後に確かめた操作と結果。許可が要る操作と、その許可があるか：
次の一手：
```

前のチャットでは同じ仕事を再送せず、どちらが担当中か控えに書きます。新担当は持っている材料と変わった条件を照らし、出来る所から続けます。人の許可が要る送信・公開・原本の変更は、人が控えに「許可待ち」か「許可済み」かを書きます。「許可待ち」の操作は止め、「許可済み」の操作は控えに記した範囲で権限のある担当に渡します。文書の形式に返事をもらったときも、送信・公開・変更の許可は個別に確かめます。送信や変更がすでに行われたか分からない場合は、同じ操作を繰り返す前に実行先の状態を確かめます。作る担当を替えても、検収は制作に加わっていないチャットへ戻します。検収担当が替わった場合も、同じ検収条件で最後の案を照らします。

**履歴を残す場合**は、この資料一式を展開し、`organization` の一つ上で操作します。GitHubではリポジトリの「Code → Download ZIP」から取得します。[単発で頼む](../README.md)場合と[失敗を再現する](../examples/goal-drift.md)場合は別の入口です。

## 1. 組織の基本ループ（1仕事の分担と技の継承）

繰り返す仕事を一つ選び、作る担当と独立して確かめる担当を分けます。同じモデルしか使えない場合は新しい会話で文脈を分け、受け手の操作を実物で試して共通の見落としを補います。

| 誰の番か | 何をするか |
| --- | --- |
| 依頼を受ける担当 | 元の依頼、使う人、優先度、触ってよい範囲を記録します。同じ対象に二重着手しません。 |
| 確かめる担当（条件決め） | 元の依頼から、受け手が使える合格条件を短く書きます。食い違いがあれば原資料で決めます。 |
| 作る担当（制作・修正） | 元資料を開いて成果物と根拠を作ります。元資料や公開先は直接変えません。 |
| 確かめる担当（検収） | 受け手と同じ入口・条件で実物を試し、根拠と未確認を示して受入（`accept`）か差し戻し（`revise`）を決めます。 |
| 次の担当（継承） | 前の会話全体は読まず、検収後に残した技（`learn`）だけを `--inherit` で引き継ぎ、新しい仕事で使います。 |

## 2. まず同梱の練習題で一巡試す（外部ダウンロード不要）

Python 3.10 以上があれば、展開したフォルダの中でそのまま練習1（設定修正）→ 技の保存 → 練習2（技を引き継いだリリース案内）を一巡できます。練習ファイルは `organization/practice/` に同梱しています。

### 手動で回す場合（チャットAIでも可）

空の台帳で始める例です。既存の台帳では表示された番号を使います。まず `new` で依頼と資料を登録し、各 `packet` の出力をその役のAIに渡してから、答えを次のコマンドの入力ファイルに保存します。**一括実行しないでください。** 先に環境を確かめたい場合は `python -I organization/test_team.py` で台帳と同梱例を試せます。AIには接続しません。 合格したときだけ `accept` を使います。

各ファイルは担当者がUTF-8テキストで保存します（`condition1.md`: 確かめる担当が書く合格条件、`draft1.md`: 作る担当が書く修正案と根拠、`verify1.md`: 確かめる担当が書く実物確認結果、`technique1.md`: 次の仕事へ渡す技3行程度）。

```text
python organization/team.py new "商品ページ設定の修正" --maker A --reviewer B --file organization/practice/job1_config/request.md --attach organization/practice/job1_config/README.md --attach organization/practice/job1_config/config.json --attach organization/practice/job1_config/timing.csv
python organization/team.py packet 1 --role reviewer
python organization/team.py agree 1 --by B --file condition1.md
python organization/team.py packet 1 --role maker
python organization/team.py submit 1 --by A --file draft1.md
python organization/team.py packet 1 --role reviewer
python organization/team.py review 1 --by B --rev 1 --verdict accept --file verify1.md
python organization/team.py learn 1 --by B --file technique1.md
```

差し戻すなら上の `review` の `accept` を `revise` に替え、指摘を verify1.md に書いて実行します。技の保存はまだです。作る担当の `packet` からやり直し、次の検収には `--rev 2` と実際の版番号を使います。[表の一部だけを直す](techniques/compare-repair.md#差し戻した箇所を残さず直す)例もご覧ください。

**検収で設定を確かめる例**　作る担当の回答のうち、外側の `{` から対応する `}` までを、説明やコード枠を含めず UTF-8 で candidate.json に保存します。元の設定ファイルは上書きしません。

```text
python -I -m json.tool candidate.json
python -I organization/practice/check_config.py candidate.json
```

最初の行で読み取れた設定を原本と見比べます。次の行は練習1専用です。無出力で終了コード0ならキャッシュと画質の下限を満たします。ほかの値を変えていないか、測定表で変更理由を説明できるかも見ます。練習2では最初の行だけを使い、各日の完了状態とエラーを元の表で確かめます。

次に、仕事1で残した技だけを仕事2へ引き継ぎ、別の担当（C・D）で検収まで進めます。比較するなら下の `agree 2` の直後に `python organization/team.py packet 2 --role maker --without-technique` も実行します。[比べ方と記録用の表](transfer.md)を使い、技なしとありを別の会話に渡します。

```text
python organization/team.py new "夜間バッチ設定とリリース案内" --maker C --reviewer D --file organization/practice/job2_release_note/request.md --attach organization/practice/job2_release_note/README.md --attach organization/practice/job2_release_note/settings.json --attach organization/practice/job2_release_note/metrics.csv --attach organization/practice/job2_release_note/draft_notes.txt --inherit 1
python organization/team.py packet 2 --role reviewer
python organization/team.py agree 2 --by D --file condition2.md
python organization/team.py packet 2 --role maker
python organization/team.py submit 2 --by C --file draft2.md
python organization/team.py packet 2 --role reviewer
python organization/team.py review 2 --by D --rev 1 --verdict accept --file verify2.md
```

- 前任者の番号が分からないときは `python organization/team.py techniques` で[残った技と継承先を検索](governance.md)します。複数の仕事から技を選ぶ時は `--inherit 1 --inherit 2` のように必要な仕事だけ指定します。
- 担当が抜ける時は `assign 1 --role maker --to C --file handover.md` で交代理由と再開時の確認点を残します。同じ仕事で以前に条件を決めた担当や検収した担当は、制作に移れません。
- 技の誤りが分かったら検収担当が `unlearn` で停止します。 [停止と改訂の手順](governance.md#継いだ技を探す止める)
- 不要になった仕事は `close 1 --by A --file reason.md` で履歴を残して終了し、同じ対象を再受付できます。

### 自動制作が止まったとき

[同じ仕事を別の担当に渡す](coordinator.md#自動制作が失敗したら同じ仕事を別の担当に渡す)手順で、現在の版と実行先を確かめてから再開できます。AIの契約なしで失敗と交代を試すコマンドもあります。

### CLI AIやローカルAIで自動回しする場合

最初にCodex CLIで制作だけを1回動かす手順と、検収を別の会話で続ける手順があります。Claude Code・Ollama・自作コマンドの設定を選ぶ時は、その環境で1ターンずつ返答を確かめてください。 [担当に交代で仕事を回す](coordinator.md)

### 急ぎの仕事が続き、前からの依頼が残るとき

自動で次の仕事を選ぶ場合、検収、条件決め、制作・修正の順に進みます。同じ段階では、通常は優先度の高い仕事から選びます。

待った時間も考慮したいときは、設定済みの `coordinator.py` のコマンドに `--weighted-wait` を付けて次の1回を実行します。仕事を自動で選ぶので、このときは番号を指定する `--job` を外します。担当が扱ってよい仕事だけがその台帳にあるか、先に確かめてください。

たとえば、同じ段階にある優先度0.5の依頼が10時間、優先度3の依頼が5分待っていたら、優先度と待ち時間の積はそれぞれ300分と15分です。長く待った依頼を先に選びます。最後の更新と直近の試行開始のうち新しい方から数え、更新時刻が不明なら0分とします。次回から指定を外すと通常の順に戻ります。締切が決まっている仕事を指名するには `--job` を使います。

## 3. 単発分担から「自律運用する組織」へ広げる

1仕事の分担だけでなく、以下の4つの骨格を同じ台帳（`team.py`）で回せます。詳しい手順は [組織の運用骨格（配分・監視・自己改善・確認境界）](governance.md) を開いてください。

- **定期見渡しと優先配分**：`team.py overview` で仕事・見張り・改善を一望し、`--priority`（0.5〜3.0）で優先順位を付けます。
- **1回で終わらない状態の継続監視（見張り）**：`team.py watch add` / `watch run` で、AIを使わずに状態を測ります。2回連続の異常で起票し、回復時に見張り自身が起票した仕事を終了します。
- **期限付きの自己改善ループ**：`team.py improve add` / `judge` で改善の指標・目標・判定日を記録し、効かなければ戻します。
- **人への確認境界と公開前の事実照合**：金銭・外部送信・個人情報・権限が必要な操作は `team.py wait` で明示的に止め、社外公開前は [事実の紙の雛形](facts.example.md) で別AI2社と照合します。

## 4. プロジェクトで培った技のライブラリ

この手引きで試した例と、職場で試し直すための手順を [techniques/README.md](techniques/README.md) にまとめています。全部を毎回配らず、その仕事に効く1〜2本だけを選んで渡してください。

## 運用の注意

- `--attach` は受付時の文章を台帳に保存します。両役と交代先に見せられる資料だけを選び、元資料が変わったら旧件を理由付きで閉じ、新版で登録し直します。担当名と `--by` は記録用です。本人認証や権限制御は職場の仕組みで行ってください。
- 台帳 `team.sqlite3` はローカルフォルダに置きます。別PCへ移す時は書き込み完了後にコピーしてください。
- 保存・検収できる実物はUTF-8テキストです。画像・表計算・バイナリは場所と版番号を記録して実物で確認します。
- 台帳や生成ログを外部モデルへ送る前、および社外公開する前に、機密情報・個人情報・内部パスの混入が無いことを確かめてください。
