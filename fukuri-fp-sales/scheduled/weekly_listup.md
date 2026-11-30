# 毎週のリストアップ（月曜・法人顧問FPサービスのフォーム営業用）

fukuri-fp-sales/CLAUDE.md を読み、ルールを厳守する（外部送信しない・捏造しない・承認欄に触れない・新しいスプレッドシートを作らない）。
目的：フォーム営業キュー（13_フォーム営業キュー）に、新しい送信先候補を毎週およそ50社追加する。

1. 準備：`cd fukuri-fp-sales && pip install -q -r requirements.txt`。`data/state/01_企業マスター.json` がなければ、Driveフォルダ「スフェノス_福利厚生FP相談_法人営業」（ID 1Hxyp6b3dSVuvqAXtDCTd4Z1HdwhXAczI）にある最新の `sfs_data_bundle_*.zip` をダウンロードし、`python -m sfs bundle load --file <zip>` で復元する。種リスト `data/seed/kenko_chusho_2026.xlsx` がなければ https://kenko-keiei.jp/houjin_list/ から中小規模法人部門の一覧を取得する。
2. 人の入力を取り込む（上書き防止）：営業管理スプレッドシート（ID 1rLW4qsGlxP5BDTJSSMU-SihAqW5jAQy5ycTfd1RwpDo）から
   - `13_フォーム営業キュー` の A列（法人番号）と O〜T列（承認・承認者・送信状態・送信日時・証跡・備考）を読み、見出しつきの2次元配列JSONにして `python -m sfs form-merge --file <json>`
   - `10_営業停止リスト` と `03_営業活動履歴` を全件読み、`python -m sfs values import <シート名> --file <json>`
   読むのはこの範囲だけにする（本文列など大きな列は読まない）。
3. 候補の追加：`python -W ignore -m sfs source stage1 --target <現在の対象規模の社数+60>`（近い順にgBizINFOで規模を判定）。
4. 公式サイトの特定：`python -m sfs source needs-site --limit 60`（足りなければ `--retry` で過去に見つからなかった会社も）。data/seed/SITE_BRIEF.md の手順で、各社の公式サイトと問い合わせページをWeb検索で特定し、`data/seed/sites_<日付>.json` に保存（社名と所在地の一致を確認できたものだけ。Web検索は1回の実行で150回以内）。`python -m sfs source merge-sites`。
5. 取り込みと判定：`python -W ignore -m sfs source stage3` → `python -W ignore -m sfs research-import data/research/seed_*.json` → `python -W ignore -m sfs form-queue --check`（新しい会社だけフォームを読み取り判定。送信はしない）。
6. 反映：`01_企業マスター`（A〜AQ列）、`02_優先営業リスト`（A〜O列）、`11_入口提案リスト`、`13_フォーム営業キュー` を既存のスプレッドシートに反映する。方法：`workbook.build(..., only=[...])` で一時xlsxを作りDriveにアップロード → 各シートを本体へコピー → 本体シートの該当範囲へ copyPaste → コピーしたシートと一時ファイルを削除。13は手順2を済ませてから反映すること。
7. 保存：`python -m sfs bundle save` のzipを `sfs_data_bundle_<日付>.zip` としてDriveフォルダにアップロードし、古いbundleをゴミ箱へ。コードを変更した場合はテスト後にコミット・プッシュ。
8. 報告（事実のみ・短く）：今週追加した社数、キューの内訳（送信可／手動対応／営業お断り／未確認）、未送信で承認待ちの社数、先週からの送信済み件数、失敗や未達とその理由、ユーザーに確認してほしい点。
