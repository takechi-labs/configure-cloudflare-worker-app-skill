#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Worker を見られる人を、Cloudflare Access で決める。出力は JSON で、メールアドレスは伏せる。

Usage:
  uv run worker_access.py show <プロファイル> <Worker> [--account <IDか名前>]
      今、誰に見せているかを出す。何も変えない
  uv run worker_access.py set <プロファイル> <Worker> [--account <IDか名前>] [--allow <メール>...] [--remove <メール>...] [--dry-run]
      見せる人を足す・外す。ポリシーとアプリが無ければ作り、その Worker だけに付ける。--dry-run は、変えずに、変わることだけを出す
  uv run worker_access.py check <URL>
      ログインせずに開き、中身が見えるかを出す

ポリシーの名前は「<Worker> members」、アプリの名前は「<Worker>」。その Worker に付いたアプリがすでにあれば、名前が違っても、それを使う。
問題があれば終了コード1。
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare-generic-logic-skill", "scripts")))
import cf_cli  # noqa: E402

ACCESS = ("zero-trust", "access")


def emails(policy):
    return [r["email"]["email"].lower() for r in policy.get("include") or [] if "email" in r]


class Worker:
    def __init__(self, profile, name, wanted):
        self.profile, self.name = profile, name
        self.account = cf_cli.account(profile, wanted)
        hit = [w for w in self.cf("workers", "scripts", "search") if w["script_name"] == name]
        if len(hit) != 1:
            raise cf_cli.CloudflareError(f"Worker「{name}」が、{cf_cli.mask(self.account['name'])} に無い。先に公開する")
        self.id = hit[0]["id"]
        apps = [a for a in self.cf(*ACCESS, "applications", "list")
                if any(d.get("type") == "worker" and d.get("worker_id") == self.id for d in a.get("destinations") or [])]
        if len(apps) > 1:
            raise cf_cli.CloudflareError("この Worker に付いた Access のアプリが2つ以上ある: " + "、".join(a["name"] for a in apps))
        self.app = apps[0] if apps else None
        policies = self.cf(*ACCESS, "policies", "list")
        used = {p["id"] for p in (self.app or {}).get("policies") or []}
        hit = [p for p in policies if p["id"] in used] if self.app else [p for p in policies if p["name"] == f"{name} members"]
        if len(hit) > 1 or (self.app and len(used) != len(hit)):
            raise cf_cli.CloudflareError("この Worker のポリシーが2つ以上あるか、使い回せない形なので、変えない。Cloudflare の画面で直す")
        self.policy = hit[0] if hit else None

    def cf(self, *args):
        return cf_cli.run(list(args), self.profile, getattr(self, "account", {}).get("id"))

    def state(self):
        p = self.policy or {}
        return {"アカウント": cf_cli.mask(self.account["name"]), "Worker": self.name,
                "アプリ": self.app["name"] if self.app else None, "ポリシー": p.get("name"),
                "見せる人": [cf_cli.mask(e) for e in emails(p)], "ほかの条件": len(p.get("include") or []) - len(emails(p))}

    def set(self, allow, remove, dry):
        allow, remove = {e.lower() for e in allow}, {e.lower() for e in remove}
        bad = [e for e in allow | remove if e.count("@") != 1 or "." not in e.split("@")[1] or not e.split("@")[0]]
        if bad or allow & remove:
            raise cf_cli.CloudflareError("メールアドレスの形でないものか、足すと外すの両方にあるものがある")
        old = self.policy or {"include": []}
        now = set(emails(old))
        include = [r for r in old["include"] if "email" not in r or r["email"]["email"].lower() not in remove]
        include += [{"email": {"email": e}} for e in sorted(allow - now)]
        if not include:
            raise cf_cli.CloudflareError("見せる人が1人もいなくなるので、変えない")
        change = {"足す": [cf_cli.mask(e) for e in sorted(allow - now)], "外す": [cf_cli.mask(e) for e in sorted(remove & now)],
                  "もともといない": [cf_cli.mask(e) for e in sorted(remove - now)],
                  "ポリシーを作る": not self.policy, "アプリを作る": not self.app}
        if dry:
            return {"変わること": change, "変えた": False}
        if not self.policy:
            body = {"name": f"{self.name} members", "decision": "allow", "include": include}
            self.policy = self.cf(*ACCESS, "policies", "create", "--body", json.dumps(body))
        elif change["足す"] or change["外す"]:
            keep = ("name", "decision", "exclude", "require", "session_duration", "approval_required", "approval_groups",
                    "isolation_required", "purpose_justification_required", "purpose_justification_prompt")
            body = {k: old[k] for k in keep if old.get(k) is not None} | {"include": include}
            self.policy = self.cf(*ACCESS, "policies", "update", old["id"], "--body", json.dumps(body))
        if not self.app:
            body = {"type": "self_hosted", "name": self.name, "destinations": [{"type": "worker", "worker_id": self.id}],
                    "policies": [{"id": self.policy["id"], "precedence": 1}]}
            self.app = self.cf(*ACCESS, "applications", "create", "--body", json.dumps(body))
        return {"変わること": change, "変えた": True, "今": self.state()}


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def check(url):
    if urlsplit(url).scheme != "https":
        raise cf_cli.CloudflareError("https:// で始まる URL を渡す")
    try:
        with urllib.request.build_opener(Stay).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            code, to = r.status, ""
    except urllib.error.HTTPError as e:
        code, to = e.code, e.headers.get("Location") or ""
    except urllib.error.URLError as e:
        raise cf_cli.CloudflareError(f"つながらない: {e.reason}") from None
    host = urlsplit(to).hostname or ""
    if host.endswith(".cloudflareaccess.com"):
        return {"状態": "ログインした人だけに見せている", "守られている": True}
    if code == 403:
        return {"状態": "誰にも見えない", "守られている": True}
    if code == 200:
        return {"状態": "誰でも見られる", "守られている": False}
    if code == 404:
        return {"状態": "まだ何も置いていないか、置いた直後", "守られている": None}
    return {"状態": f"分からない（HTTP {code}{'、移る先 ' + host if host else ''}）", "守られている": None}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("show", "set"):
        s = sub.add_parser(name)
        s.add_argument("profile")
        s.add_argument("worker")
        s.add_argument("--account")
    s.add_argument("--allow", nargs="+", default=[])
    s.add_argument("--remove", nargs="+", default=[])
    s.add_argument("--dry-run", action="store_true")
    sub.add_parser("check").add_argument("url")
    a = p.parse_args()
    if a.command == "check":
        result = check(a.url)
        bad = result["守られている"] is not True
    else:
        w = Worker(a.profile, a.worker, a.account)
        result = w.state() if a.command == "show" else w.set(a.allow, a.remove, a.dry_run)
        bad = False
    print(json.dumps(result, ensure_ascii=False, indent=1))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        main()
    except cf_cli.CloudflareError as e:
        sys.exit(f"{type(e).__name__}: {e}")
