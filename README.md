# ROYAL TAG MAKER 🌙

公開noteページからタグ候補を毎日収集し、Discordへ差分を通知するシステム。

## 導入
1. Discord案内チャンネルの設定 → 連携サービス → ウェブフック → 新規作成。
2. このリポジトリの Settings → Secrets and variables → Actions → New repository secret で DISCORD_WEBHOOK_URL を登録。URLを公開ファイル・チャットに貼らない。
3. noteの利用規約・データ再利用条件を確認し、許容される場合のみ Actions → Royal Tag Daily → Run workflow で初回確認する。
4. 初回成功後は毎朝5:17 JSTに実行予定（6:37・7:17に予備実行）（GitHub側の遅延あり）。

## データ
data/seed.json: 初期505候補（報告実績はタグ名・真偽値のみ。元投稿や画像なし）。
data/master.json: 累積タグ、日付、公式一覧掲載状態。
data/pending.json: 未配信通知（公開情報のみ）。

公式一覧掲載タグは最大2個。コングラ獲得を保証しない。非掲載は開催終了とは限らない。
コンテストは公開HTML、トピックはPlaywrightの公開ページ描画と最大12回のスクロール。robots.txtで禁止されたnote.comのリクエストは中止し、403/429/503を検知した場合は残りのカテゴリ取得を中断する。カテゴリ追加検知・募集期限自動取得は未対応。部分取得時は成功分を保存・通知するが、最終検証ステップは失敗扱いとする。
通知に失敗した場合は未送信データを保持。送信成功後のGit保存失敗時などには重複通知の可能性あり。
GitHub Actionsは標準のubuntu-latestを使用。公開リポジトリにWebhookや個人情報を入れない。
テスト: pip install -r requirements.txt && python -m unittest -v

## 専用サイト（静的ビルド）
Python 3.12 で `python3 build_site.py` を実行すると public/ に静的サイトと最新データを生成。ビルドに外部API・秘密情報は不要。
ローカル確認: `python3 -m http.server 8000 --directory public`。
公開候補は Cloudflare Pages (Git連携)。リポジトリ neronote100/royal-tag-maker、main、フレームワーク None、ルート /、ビルドコマンド python3 build_site.py、出力 public。公開URLの発行後、Actionsの repository variable ROYAL_SITE_URL に実際のHTTPS URLを設定すると通知にリンクが付く。公開サイトは誰でも閲覧可能。会員限定が必要な場合は別途認証を設計する。
公開されるのはタグ名・カテゴリ・公開観測に基づくスコア・報告の真偽のみ。記事本文はサイトへ入力・送信しない。利用規約・データ再利用条件を守る。
公開用ファイル: tags.json（詳細）、ai.json（列定義＋行の軽量版）、tags.csv、categories.json（ジャンル索引）、categories/*.csv。
日別のページ観測順・カテゴリ・スコアは master.json に直近60日保持。欠測をゼロ扱いせず、比較期間各3日以上かつ共通カテゴリのみで勢いを算出。従来データに観測順位はないため暫定表示。観測順は公式の人気順位ではなく、スコアは閲覧・スキ・コングラ獲得率ではない。公式一覧からの非掲載は終了確定ではない。
日次収集はスケジュール・手動・ワークフロー設定変更時に起動し、当日分の完了後は重複収集をスキップする。サイト検証は独立したCIで実施し、再収集やDiscord通知を行わない。

## 急上昇の独立収集
Royal Tag Trend は日本時間0:27から3時間おきに公開 /trend を取得（実際のnote更新間隔は未確定、GitHub側の遅延あり）。上位5件のナビと本文を照合し、下部までのスクロールで連続した順位を取得する。19件未満・不整合・アクセス制限は失敗扱いとし、直前の成功データを維持する。観測時刻付きの直近60日間の記録は日別差分ページで閲覧できる。毎回の正常観測をDiscord通知（変化なしも通知）。通常収集と同一のconcurrency groupで書き込み競合を防ぐ。

## Cloudflare予備起動
worker.mjs は毎時7・22・37・52分に GitHub Actions の実行履歴を確認。予定から20分以上経過し、正常終了がなく、両方の収集処理が停止中の場合に workflow_dispatch を送る。同一枠の失敗後は30分以上空け、最大3回まで。既存のGitHub cronも維持。公開HTTPは静的ファイルのみで、外部から起動を要求する公開エンドポイントはない。
Cloudflareの royal-tag-maker の Settings > Variables and Secrets に **Secret** として GITHUB_DISPATCH_TOKEN を登録する。GitHubの fine-grained PAT は neronote100/royal-tag-maker のみに限定し、Actions: Read and write を許可する。トークンはリポジトリ、公開ページ、チャットに記載しない。有効期限を管理する。異常通知も利用する場合は同じDiscord webhookの値を WATCHDOG_DISCORD_WEBHOOK としてCloudflareのSecretに別途登録する。既存GitHub Secretの値は自動転送されない。秘密未設定時は予備起動を行わず既存サイトは閲覧可能。Cronの反映と実際のAPI起動はCloudflareのログで確認する。テスト: node test_worker.mjs（APIモック）。
