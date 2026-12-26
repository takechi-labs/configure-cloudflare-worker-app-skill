# configure-cloudflare-worker-app-skill

Web ページを Cloudflare Workers に置き、決めた人だけがログインして見られるようにするアプリケーションスキル。
GitHub のリポジトリを直すと、自動で公開されるようにするところまで行う。

## 必要なもの

- [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) か [Codex](https://developers.openai.com/codex)
- [Cloudflare](https://dash.cloudflare.com/sign-up) のアカウント
- ページを置く GitHub のリポジトリと、[GitHub CLI](https://cli.github.com/)（`gh`）
- [Node.js](https://nodejs.org/)
- `uv`（Python 3.11 以上）
- `SKILL.md` の frontmatter の `metadata.dependencies` に書いてある依存するスキル

## インストール

プロジェクトのフォルダで、Claude Code では `.claude/skills/` に、Codex では `.agents/skills/` にクローンする。

```bash
git clone https://github.com/takechi-labs/configure-cloudflare-worker-app-skill.git .claude/skills/configure-cloudflare-worker-app-skill
```

## セットアップ

1. 依存するスキルを、このスキルと同じ `skills/` フォルダに並べて置く。
2. `gh auth login` で、ページを置くリポジトリに書き込めるアカウントにログインする。
3. Cloudflare の[画面](https://dash.cloudflare.com/)で「Zero Trust」を開き、使い始める。すでに使っていれば要らない。無料のプランでも、支払い方法の登録が要る。

## 使い方

スキル名だけを指定して呼ぶ。指名しないと、このスキルは読み込まれない。Codex では、例の `/` を `$` に替えて指名する。

```
/configure-cloudflare-worker-app-skill
```
