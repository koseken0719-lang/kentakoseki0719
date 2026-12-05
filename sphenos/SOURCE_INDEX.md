# SOURCE_INDEX.md — 参考資料・成果物の所在と概要

> 原則：ここで所在を確認し、**必要な箇所だけ**読む。大きいファイルは grep / 行指定で抽出。

## A. 成果物（最新 = v1.1）
**所在：元セッションのクラウドコンテナ `/home/user/sphenos/sphenos_ai_2027/` と、ユーザーへの送付物のみ。このリポジトリには未取込（TASKS T0）。**
| ファイル | 内容 |
|---|---|
| `output/01_事業計画_A4横1枚_社内用_v1.1.pdf/.pptx` | 社内用A4（5区画）最新版 |
| `output/02_AI導入事業者向け_共同事業提案_v1.1.pdf/.pptx` | 外部提案9p 最新版 |
| `output/01_…社内用.pdf/.pptx`、`output/02_…提案.pdf/.pptx` | v1.0（p4のみ改訂済み） |
| `output/assumptions_and_decisions.md` | 前提と決定（v1.0時点＋p4改訂。v1.1反映は要確認） |
| `review/revision_log_v1.1.md` | v1.1修正履歴・承認事項10項目（第5章） |
| `review/claude_self_review.md` | 自己レビュー（旧名 codex_review.md、71/73点） |
| `output/_build/` | 再生成スクリプト：`lib.py`（パレット）、`build_onepager(_v11).py`、`build_pitch(_v11).py`、`pitch_v11_sections.py`、`render.sh <pptx>`（PDF＋PNG出力） |
| `/home/user/sphenos/sphenos_ai_2027_output.zip` | 上記一式（png・pycache除く、11:08版） |
- 再生成に必要：`fonts-noto-cjk`、fontconfigで BIZ UDPGothic → Noto Sans CJK JP のエイリアス、python-pptx、LibreOffice、poppler-utils。
- ユーザー送付済みファイルID（元セッションのチャットからダウンロード可）：v1.1 PDF 01 `e68e379b…` / 02 `007b6e56…`、PPTX 01 `184b19cb…` / 02 `113aad67…`、revision_log `4c2d5032…`（詳細は archive 参照）。

## B. 原本（ユーザー提供 `sphenos_ai_2027.zip`、124KB、ユーザー手元にあり）
| ファイル | 概要 |
|---|---|
| `AGENTS.md` | 共通ルール（日本語、business_spec基準、決定/仮説/要協議/外部確認の区別、売上・利益・AC・獲得費を混同しない、公開・送信・契約・支出は責任者承認、85点・重大ゼロ） |
| `CLAUDE.md` | @AGENTS.md。Claudeは制作担当 |
| `README.md` | 制作→レビュー→修正の手順、今後の拡張 |
| `context/business_spec.md` | 事業仕様 v1.0（数値の出典）。更新は責任者 |
| `context/seminar_transcript.txt`（42KB） | 他社登壇者（AI支援で約1年に1億円超、自己申告）のセミナー文字起こし。**全文読まず時刻で引く**：初心者調整まで半年売上なし 18:05–19:41／素朴なニーズ 4:10–5:59／20〜30社参加・相談20%以上 5:59–6:14／集客単価2,000〜3,000円 10:51–11:30／入口商品1,558万円・集客費の10倍以上 1:43–2:09／3地域以上比較・会報誌到着から約1か月 13:48–17:57, 19:56–22:13／紙・FAX申込 18:05–19:50, 22:34–24:19／中心部の会議所は後回し 7:45–8:29／電話で聞く 14:21–14:38／予算10〜12月 14:12, 17:48／営業でなく講師として出会える 5:09–5:51 |
| `drafts/01_business_onepager.md`, `drafts/02_partner_pitch.md` | 原稿（8p構成案） |
| `prompts/01_claude_create.md` / `02_codex_review.md` / `03_claude_revise.md` | 制作指示／レビュー基準・配点／修正指示 |

## C. このリポジトリ内
| パス | 概要 | 読むタイミング |
|---|---|---|
| `sphenos/HANDOVER.md` | 新セッション引継ぎ | 毎回最初 |
| `sphenos/business_spec.md` | 仕様要約・確定/仮説 | 数値・仕様を使う時 |
| `sphenos/DECISIONS.md` | 意思決定履歴 | 判断の理由を確認する時・決定時に追記 |
| `sphenos/DESIGN_RULES.md` | 品質基準 | 資料制作・レビュー時 |
| `sphenos/TASKS.md` | タスク | 作業開始・終了時 |
| `sphenos/MCP_TOOLS.md` | MCP方針 | ツール選択時 |
| `sphenos/archive/2026-12-05_session_extract.md`（34KB） | 元セッション全記録の抽出（原典） | 上記で不明な時のみ、grepで該当箇所 |
| ルート `index.html`, `assets/` | 別案件「財務道場LP」（完成） | スフェノス作業では不要 |

## D. 関連セッション
- 元セッション：「スフェノス2027年新規法人開拓資料」 `session_01P1JscetGcSUNLCW45GHGg8`（コンテキスト約87%＝346k/400k、IDLE）。
- 関連（参考）：「多摩エリア財務コンサル事業設計」「財務コーチング事業の構想」「サイバーリスク経営診断ツール開発」。
