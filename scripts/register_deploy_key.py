#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""GitHub Actions から Cloudflare Workers へ公開するための鍵を、リポジトリの secret に登録する。指示者が、自分のターミナルで動かす。

Usage:
  uv run register_deploy_key.py <所有者/リポジトリ> --account <アカウントID>           鍵を作って登録する
  uv run register_deploy_key.py <所有者/リポジトリ> --account <アカウントID> --paste   画面で作った鍵を貼って登録する

どちらも、鍵の種類と、有効かを確かめてから登録する。鍵の値は、画面にもファイルにも出さない。
登録する secret は CLOUDFLARE_API_TOKEN と CLOUDFLARE_ACCOUNT_ID。
鍵を作るときは、鍵を作れる権限のログインを、ブラウザで承認する。このログインは、終わったら（失敗しても）取り消す。
登録に失敗したら、作った鍵も消す。
"""
import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare-generic-logic-skill", "scripts")))
import cf_cli  # noqa: E402

SCOPES = ["user-api-tokens.write", "account-settings.read", "user-details.read"]
PERMISSION = "Workers Scripts Write"


def gh(*args, value=None):
    r = subprocess.run([shutil.which("gh") or "gh", *args], input=value, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise cf_cli.CloudflareError(f"gh {' '.join(args[:3])}: {r.stderr.strip()[-300:]}")
    return r.stdout


def check_repo(repo):
    if not shutil.which("gh"):
        raise cf_cli.CloudflareError("GitHub CLI（gh）が無い")
    level = json.loads(gh("repo", "view", repo, "--json", "viewerPermission"))["viewerPermission"]
    if level not in ("ADMIN", "MAINTAIN", "WRITE"):
        raise cf_cli.CloudflareError(f"{repo} に secret を登録できる権限が無い（今の権限: {level}）")


def register(repo, account_id, token):
    gh("secret", "set", "CLOUDFLARE_API_TOKEN", "-R", repo, value=token)
    gh("secret", "set", "CLOUDFLARE_ACCOUNT_ID", "-R", repo, value=account_id)


def verify(token, account_id):
    """作ったばかりの鍵は、使えるまでに少しかかることがある。"""
    for wait in (1, 2, 4, 8, 0):
        try:
            return cf_cli.verify_api_token(token, account_id)
        except cf_cli.CloudflareTokenError:
            if not wait:
                raise
            time.sleep(wait)


def create(repo, account_id):
    profile = f"deploy-key-{os.getpid()}"
    print("ブラウザの画面で、鍵を作るためのログインを承認する。終わったら、このログインは取り消す。", flush=True)
    token = None
    try:
        cf_cli.login(profile, SCOPES)
        found = cf_cli.account(profile, account_id)
        groups = cf_cli.run(["user", "tokens", "permission-groups", "list"], profile, account_id)
        group = next((g for g in groups if g["name"] == PERMISSION), None)
        if not group:
            raise cf_cli.CloudflareError(f"権限「{PERMISSION}」が見つからない")
        body = {"name": f"{repo} deploy", "policies": [{"effect": "allow", "permission_groups": [{"id": group["id"]}],
                                                       "resources": {f"com.cloudflare.api.account.{account_id}": "*"}}]}
        token = cf_cli.run(["user", "tokens", "create", "--body", json.dumps(body)], profile, account_id)
        verify(token["value"], account_id)
        register(repo, account_id, token["value"])
        print(f"鍵「{body['name']}」を、{cf_cli.mask(found['name'])} に作った。権限は {PERMISSION} だけ。")
        token = None
    finally:
        try:
            if token and token.get("id"):
                cf_cli.run(["user", "tokens", "delete", token["id"], "--force"], profile, account_id)
                print("登録できなかったので、作った鍵を消した。", file=sys.stderr)
        except cf_cli.CloudflareError as e:
            print(f"作った鍵を消せなかった。Cloudflare の画面で「{repo} deploy」を消す: {e}", file=sys.stderr)
        if not cf_cli.logout(profile):
            print(f"ログイン「{profile}」が残っているかもしれない。", file=sys.stderr)


def paste(repo, account_id):
    token = getpass.getpass("API トークンを貼って Enter（画面には出ない）: ").strip()
    cf_cli.verify_api_token(token, account_id)
    register(repo, account_id, token)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo")
    p.add_argument("--account", required=True)
    p.add_argument("--paste", action="store_true")
    a = p.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", a.repo):
        sys.exit("リポジトリは <所有者>/<リポジトリ> の形で渡す")
    if not re.fullmatch(r"[0-9a-f]{32}", a.account):
        sys.exit("アカウントIDは、16進の32桁")
    check_repo(a.repo)
    (paste if a.paste else create)(a.repo, a.account)
    print(f"{a.repo} に CLOUDFLARE_API_TOKEN と CLOUDFLARE_ACCOUNT_ID を登録した。")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        main()
    except cf_cli.CloudflareError as e:
        sys.exit(f"登録していない。{type(e).__name__}: {e}")
    except KeyboardInterrupt:
        sys.exit("\n中断した。")
