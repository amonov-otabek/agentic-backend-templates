#!/usr/bin/env python3
"""forge-sync: publish the kit's state to Forgejo (or Gitea) issues. Zero LLM tokens.

One issue per feature (capabilities as a task list) and one per bug. One-way: the files in
context/ are the source of truth; issues are a read-only view for people. Edits made to an
issue in the web UI are overwritten on the next sync.

Config (environment, never committed):
  FORGE_URL    https://git.example.com          (instance root, no /api/v1)
  FORGE_REPO   owner/repo
  FORGE_TOKEN  a personal access token with read + write access to issues
FORGE_URL and FORGE_REPO may instead be in `.forge-sync.json` ({"url": "...", "repo": "..."});
the token is read from the environment only.

Usage (from the project root):
  python3 forge_sync.py             sync; does nothing and exits 0 when not configured
  python3 forge_sync.py --dry-run   show what would change, no writes
  python3 forge_sync.py --check     verify the URL, repo and token, change nothing
Exit code 1 only on a real failure (bad token, network error, API error).
Python 3.8+ standard library only.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CTX = Path("context")
MARK = "<!-- kit:{key} -->"
FOOTER = ("\n\n---\n_Generated from `{src}` by the build kit. Edit the file, not this issue — "
          "changes made here are overwritten on the next sync._")
LABELS = {  # name -> colour
    "kit:feature": "1d76db", "kit:bug": "d73a4a",
    "status:todo": "cfd3d7", "status:in-progress": "fbca04", "status:done": "0e8a16",
    "status:open": "d93f0b", "status:needs-decision": "5319e7", "status:solved": "0e8a16",
    "status:wont-fix": "cfd3d7",
    "severity:critical": "b60205", "severity:important": "d93f0b", "severity:minor": "fef2c0",
}


class ForgeError(Exception):
    pass


class Forge:
    def __init__(self, url, repo, token):
        self.base = url.rstrip("/") + "/api/v1/repos/" + repo.strip("/")
        self.token = token

    def call(self, method, path, body=None, query=None):
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "token " + self.token, "Accept": "application/json",
            "Content-Type": "application/json", "User-Agent": "kit-forge-sync"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            hint = {401: " — the token is missing, wrong or expired",
                    403: " — the token lacks permission for issues on this repo",
                    404: " — check FORGE_URL and FORGE_REPO (owner/repo)"}.get(e.code, "")
            raise ForgeError(f"{method} {path} → HTTP {e.code}{hint}. {detail}") from None
        except urllib.error.URLError as e:
            raise ForgeError(f"{method} {path} → cannot reach the server: {e.reason}") from None

    def paged(self, path, query):
        out, page = [], 1
        while True:
            batch = self.call("GET", path, query=dict(query, page=page, limit=50)) or []
            out += batch
            if len(batch) < 50:
                return out
            page += 1


def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip("\n") if m else ""


def head(text, key):
    m = re.search(rf"^- {key}:\s*(.+?)\s*$", text, re.M)
    return m.group(1) if m else None


def read_bugs():
    path = CTX / "bugs.md"
    if not path.exists():
        return []
    t = path.read_text(encoding="utf-8")
    bugs = []
    for m in re.finditer(r"^### (BUG-\d{2}-[a-z]+)\s*[—-]\s*(.+?)$(.*?)(?=^### |\Z)", t, re.M | re.S):
        body = m.group(3).strip("\n")
        f = lambda k: (re.search(rf"^- {k}:\s*(.+?)\s*$", body, re.M) or [None, ""])[1]
        status = (f("Status").split() or ["open"])[0]
        sev = (f("Severity").split() or ["minor"])[0]
        bugs.append({"key": m.group(1), "title": m.group(2).strip(), "body": body,
                     "status": status, "severity": sev, "feat": m.group(1)[4:6]})
    return bugs


def desired_items():
    items, bugs = [], read_bugs()
    for f in sorted((CTX / "features").glob("[0-9][0-9]-*.md")):
        t = f.read_text(encoding="utf-8")
        nn = f.name[:2]
        key = f"FEAT-{nn}"
        title = (re.search(r"^# Feature \d+\s*[—-]\s*(.+)$", t, re.M) or [None, f.stem])[1].strip()
        caps = section(t, "Capabilities")
        lines = [ln for ln in caps.split("\n") if not ln.startswith("`[x]` =")]
        ticked = len(re.findall(r"^\s*- \[x\]", caps, re.M))
        total = len(re.findall(r"^\s*- \[[ x]\]", caps, re.M))
        status = head(t, "Status") or "todo"
        meta = [f"**Status:** {status} · **Capabilities:** {ticked}/{total}"]
        for k in ("Depends on", "Prototype", "Contract"):
            if head(t, k):
                meta.append(f"**{k}:** {head(t, k)}")
        mine = [b for b in bugs if b["feat"] == nn and b["status"] in ("open", "needs-decision")]
        body = "\n".join(meta) + "\n\n## Goal\n\n" + section(t, "Goal") + \
               "\n\n## Capabilities\n\n" + "\n".join(lines).strip()
        if mine:
            body += "\n\n## Open bugs\n\n" + "\n".join(f"- {b['key']} — {b['title']} ({b['status']})" for b in mine)
        body += FOOTER.format(src=str(f)) + "\n" + MARK.format(key=key)
        items.append({"key": key, "title": f"[{key}] {title} — {ticked}/{total}", "body": body,
                      "closed": status == "done",
                      "labels": ["kit:feature", f"status:{status}" if f"status:{status}" in LABELS else "status:todo"]})
    for b in bugs:
        st = b["status"] if f"status:{b['status']}" in LABELS else "open"
        sev = b["severity"] if f"severity:{b['severity']}" in LABELS else "minor"
        body = b["body"] + FOOTER.format(src="context/bugs.md") + "\n" + MARK.format(key=b["key"])
        items.append({"key": b["key"], "title": f"[{b['key']}] {b['title']}", "body": body,
                      "closed": st in ("solved", "wont-fix"),
                      "labels": ["kit:bug", f"status:{st}", f"severity:{sev}"]})
    return items


def config():
    cfg = {}
    p = Path(".forge-sync.json")
    if p.exists():
        cfg = json.loads(p.read_text(encoding="utf-8"))
    return (os.environ.get("FORGE_URL") or cfg.get("url"),
            os.environ.get("FORGE_REPO") or cfg.get("repo"),
            os.environ.get("FORGE_TOKEN"))


def main():
    ap = argparse.ArgumentParser(description="Sync features and bugs to Forgejo / Gitea issues")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    url, repo, token = config()
    if not (url and repo and token):
        missing = [n for n, v in (("FORGE_URL", url), ("FORGE_REPO", repo), ("FORGE_TOKEN", token)) if not v]
        print(f"forge-sync: not configured (missing {', '.join(missing)}) — skipped")
        return 1 if a.check else 0
    if not CTX.is_dir():
        print("forge-sync: no context/ folder here — run from the project root")
        return 1
    forge = Forge(url, repo, token)
    try:
        if a.check:
            forge.call("GET", "")
            forge.call("GET", "/labels", query={"limit": 1})
            print(f"forge-sync: connection ok — {url} · {repo}")
            return 0
        items = desired_items()
        existing = {}
        for i in forge.paged("/issues", {"state": "all", "type": "issues"}):
            m = re.search(r"<!-- kit:([A-Z]+-[\w-]+) -->", i.get("body") or "")
            if m and not i.get("pull_request"):
                existing[m.group(1)] = i
        label_ids = {l["name"]: l["id"] for l in forge.paged("/labels", {})}
        needed = {n for it in items for n in it["labels"]} - set(label_ids)
        for name in sorted(needed):
            if a.dry_run:
                print(f"would create label {name}")
                label_ids[name] = -1
            else:
                label_ids[name] = forge.call("POST", "/labels", {"name": name, "color": "#" + LABELS[name]})["id"]
        created = updated = same = 0
        for it in items:
            want_state = "closed" if it["closed"] else "open"
            ids = sorted(label_ids[n] for n in it["labels"])
            cur = existing.get(it["key"])
            if cur is None:
                created += 1
                if a.dry_run:
                    print(f"would create  {it['title']}  [{want_state}]")
                    continue
                new = forge.call("POST", "/issues", {"title": it["title"], "body": it["body"], "labels": ids})
                if it["closed"]:
                    forge.call("PATCH", f"/issues/{new['number']}", {"state": "closed"})
                continue
            patch = {}
            if cur.get("title") != it["title"]:
                patch["title"] = it["title"]
            if (cur.get("body") or "").strip() != it["body"].strip():
                patch["body"] = it["body"]
            if cur.get("state") != want_state:
                patch["state"] = want_state
            cur_ids = sorted(l["id"] for l in cur.get("labels") or [])
            if not patch and cur_ids == ids:
                same += 1
                continue
            updated += 1
            if a.dry_run:
                what = list(patch) + (["labels"] if cur_ids != ids else [])
                print(f"would update  #{cur['number']} {it['key']}  ({', '.join(what)})")
                continue
            if patch:
                forge.call("PATCH", f"/issues/{cur['number']}", patch)
            if cur_ids != ids:
                forge.call("PUT", f"/issues/{cur['number']}/labels", {"labels": ids})
        gone = sorted(set(existing) - {it["key"] for it in items})
        for key in gone:
            print(f"note: issue #{existing[key]['number']} ({key}) has no feature or bug in context/ — left untouched")
        print(f"forge-sync{' (dry run)' if a.dry_run else ''}: {created} created, {updated} updated, "
              f"{same} unchanged · {url}/{repo}/issues")
        return 0
    except ForgeError as e:
        print(f"forge-sync: failed — {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
