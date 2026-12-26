# 名前と在りか

Cloudflare と GitHub に作るものの名前と、値がどこにあるか。判断ではなく、この導入先の環境の取り決め。

| もの | 名前・在りか |
|---|---|
| ログインのプロファイル | アカウントを指す短い語（例：`work`）。手元にすでにあれば、つながるアカウントを確かめて、それを使う |
| Worker | 小文字・数字・ハイフンだけ。リポジトリの `wrangler.jsonc` の `name` が正 |
| ページの URL | `https://<Worker>.<アカウントの workers.dev の名前>.workers.dev/`。公開の出力に出る |
| 見せる人 | Access のポリシー「`<Worker>` members」。ファイルには書かない |
| Access のアプリ | 「`<Worker>`」。その Worker に付いたアプリがすでにあれば、名前を変えずに使う |
| 公開用の鍵 | リポジトリの GitHub Actions の secret の `CLOUDFLARE_API_TOKEN`。`.env`・スキル・README には無い |
| アカウント ID | 同じ secret の `CLOUDFLARE_ACCOUNT_ID` |
