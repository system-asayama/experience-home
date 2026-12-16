# 株式会社Experience

Flask + PostgreSQL。トップは /、記事一覧は /blog。初回起動時に会社設立の記事を登録します。
本番では Docker Compose の db_data ボリュームを維持してください。

## キジロボのカスタムAPI連携

1. 本番で HTTPS を設定します。サーバーのプロジェクト直下に、管理者だけが読める .env を作成します。SITE_URL は末尾の / を除いたサイトの公開URL、KIJIROBO_TOKEN は openssl rand -hex 32 などで生成した専用の秘密値です。トークンが空なら投稿APIは無効です。
2. 既存の配信設定では WEB_PORT=8167 docker compose up -d --build で起動します。main への push は自動配信の対象です。
3. キジロボの投稿先で「カスタムAPI」を選びます。以下の各パスの前に SITE_URL を付けて入力します。

|項目|設定|
|---|---|
|確認URL|GET /api/check|
|作成URL|POST /api/articles|
|公開URL|POST /api/articles/{{id}}/publish|
|更新URL|PATCH /api/articles/{{id}}|
|認証ヘッダー|Authorization|
|認証形式|Bearer {token}|
|トークン|KIJIROBO_TOKEN の値のみ|
|IDの場所|id|
|URLの場所|url|

作成・公開・更新の「送る内容」にはいずれも次の型を入力します。公開時に下書きの修正も反映されます。

```
{"title": {{title}}, "body": {{body_html}}, "published": {{published}}, "category": {{category}}}
```

4. 接続テスト後、下書きで送信します。公開までは記事URLが404となります。公開後は /blog とトップに反映されます。更新は同じURLと初回公開日時を維持します。PATCH は公開状態を変更しません。

## ローカル検証

Python 3.12 で pip install -r requirements.txt の後に python -m unittest -v と python -m flask run を実行します。DATABASE_URL が未設定の場合はローカルの blog.db（SQLite）を使います。

## お問い合わせ

本番サーバーの非公開の .env に CONTACT_TO（受信先）、SMTP_USER（送信元アドレス）、SMTP_PASSWORD（Gmail の場合はアプリパスワード）を設定して web コンテナを再作成します。既定は smtp.gmail.com の 465 番ポートで暗黙の TLS を使用します。変更する場合は SMTP_HOST と SMTP_PORT を設定します。認証設定がない場合は受付を休止します。
