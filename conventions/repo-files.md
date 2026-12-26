# リポジトリに置くファイル

公開するリポジトリに置くファイルと、その形。`<>` を、そのリポジトリの値に替える。すでに同じ役目のファイルがあれば、足りない所だけを足す。

## web/wrangler.jsonc

```jsonc
{
  "name": "<Worker>",
  "main": "worker.js",
  "compatibility_date": "<公開する日の YYYY-MM-DD>",
  "workers_dev": true,
  "preview_urls": false
}
```

## web/worker.js

ページは `web/page.html` に置き、Worker に埋め込む。`assets` を足さない。

```js
import page from "./page.html";

export default {
  fetch(request, env, ctx) {
    if (!ctx.access) return new Response("Forbidden", { status: 403, headers: { "Cache-Control": "no-store" } });
    return new Response(page, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "private, no-store" } });
  },
};
```

## .github/workflows/deploy-web.yml

自動の公開が要らなければ、`push` を消し、`workflow_dispatch` だけにする。ページを作るコマンドがあれば、公開の前に足す。

```yaml
name: deploy-web
on:
  push:
    branches: [main]
    paths: ["web/**", ".github/workflows/deploy-web.yml"]
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: deploy-web
jobs:
  deploy:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v6
      - run: npx --yes wrangler@4.173.1 deploy
        working-directory: web
        env:
          CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
```
