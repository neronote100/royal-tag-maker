# ROYAL TAG MAKER 🌙

公開noteページからタグ候補を毎日収集し、Discordへ差分を通知するシステム。

## 導入
1. Discord案内チャンネルの設定 → 連携サービス → ウェブフック → 新規作成。
2. このリポジトリの Settings → Secrets and variables → Actions → New repository secret で DISCORD_WEBHOOK_URL を登録。URLを公開ファイル・チャットに貼らない。
3. noteの利用規約・データ再利用条件を確認し、許容される場合のみ Actions → Royal Tag Daily → Run workflow で初回確認する。
4. 初回成功後は毎朝6:00 JSTに実行予定（GitHub側の遅延あり）。

## データ
data/seed.json: 初期505候補（報告実績はタグ名・真偽値のみ。元投稿や画像なし）。
data/master.json: 累積タグ、日付、公式一覧掲載状態。
data/pending.json: 未配信通知（公開情報のみ）。

公式一覧掲載タグは最大2個。コングラ獲得を保証しない。非掲載は開催終了とは限らない。
コンテストは公開HTML、トピックはPlaywrightの公開ページ描画と最大12回のスクロール。robots.txtで禁止されたnote.comのリクエストは中止し、403/429/503を検知した場合は残りのカテゴリ取得を中断する。カテゴリ追加検知・募集期限自動取得は未対応。部分取得時は成功分を保存・通知するが、最終検証ステップは失敗扱いとする。
通知に失敗した場合は未送信データを保持。送信成功後のGit保存失敗時などには重複通知の可能性あり。
GitHub Actionsは標準のubuntu-latestを使用。公開リポジトリにWebhookや個人情報を入れない。
テスト: pip install -r requirements.txt && python -m unittest -v
