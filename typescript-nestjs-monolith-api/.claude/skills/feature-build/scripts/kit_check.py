#!/usr/bin/env python3
"""kit-check: free consistency check of the kit's tracking files. Zero LLM tokens.

Catches the drift agents cause between features, bugs, the tracker and the test layout:
  - feature Status that does not match its checkboxes and open bugs
  - a capability ticked [x] while a bug against it is still open
  - progress-tracker rows that disagree with the feature files
  - duplicate / malformed bug IDs, bugs pointing at missing features
  - test files outside test/ (or integration_test/), wrong spec suffixes
    (TS .spec.ts · Python _spec.py · Rust _spec.rs · Go _test.go · Dart _test.dart)
  - context files still holding TBD / template text (warnings)

Usage (from the project root):  python3 kit_check.py [--feature NN] [--status] [--debt] [--performer]
  --baseline  record today's misplaced test files as known legacy, so an adopted project is
              not blocked on day one; they become warnings until moved
  --status  print where every feature is on the path and its single next step
  --debt  also list every `shortcut:` comment in the code (known limits to revisit)
  --performer  for the performer subagent: fail if a tracking or feature file was changed
               (set KIT_BASE_REF to also check commits since the base)
Exit code 1 when any `error` is found; `warn` never fails. Python 3.8+ stdlib only.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

CTX = Path("context")
FEATURE_STATUSES = {"todo", "in-progress", "done"}
BUG_STATUSES = {"open", "needs-decision", "solved", "wont-fix"}
OPEN = {"open", "needs-decision"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "out", ".next", ".nuxt", ".dart_tool",
             "coverage", ".venv", "venv", "__pycache__", ".expo", ".turbo", ".cache", "ios",
             "android", ".gradle", "Pods", "vendor", ".claude"}
TEST_ROOTS = {"test", "integration_test"}
SOURCE_ROOTS = {"src", "app", "lib", "internal", "cmd"}
SPEC_RE = re.compile(r"(\.spec\.[cm]?[jt]sx?|\.e2e-spec\.[jt]s|\.test\.[cm]?[jt]sx?|_spec\.py|_test\.py|_test\.dart|_spec\.rs|_test\.go|(?:Spec|Test)\.kt|(?:Spec|Tests)\.swift|\.t\.sol)$|^test_.*\.py$")

findings = []
BASELINE = set()  # legacy test paths recorded by --baseline (adopted projects)


def add(sev, where, msg):
    findings.append((sev, where, msg))


def norm(s):
    return re.sub(r"[`*_]", "", re.sub(r"\s+", " ", s)).strip().lower()


def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def parse_deps(text):
    """Feature numbers named in a 'Depends on' line: FEAT-01, FEAT-02..07, FEAT-01 … FEAT-07, bare 01."""
    text = re.sub(r"\([^)]*\)", "", text or "")
    out = []
    for a, b in re.findall(r"(?:FEAT-)?(\d{2})\s*(?:…|\.{2,}|–|—|\bto\b)\s*(?:FEAT-)?(\d{2})", text):
        out += [f"{n:02d}" for n in range(int(a), int(b) + 1)]
    out += re.findall(r"(?:FEAT-|(?<![\w-]))(\d{2})(?![\w])", text)
    return sorted(set(out))


def parse_features(only):
    feats = {}
    fdir = CTX / "features"
    if not fdir.is_dir():
        add("error", str(fdir), "missing features folder")
        return feats
    for f in sorted(fdir.glob("[0-9][0-9]-*.md")):
        nn = f.name[:2]
        if only and nn != only:
            continue
        t = f.read_text(encoding="utf-8")
        where = str(f)
        head = lambda k: (re.search(rf"^- {k}:\s*(.+?)\s*$", t, re.M) or [None, None])[1]
        fid, status = head("Feature ID"), head("Status")
        for k in ("Feature ID", "Status", "Depends on", "App"):
            if head(k) is None:
                add("error", where, f"header line '- {k}:' missing")
        dep = head("Depends on") or ""
        if re.search(r"\d", re.sub(r"\([^)]*\)", "", dep)) and not parse_deps(dep):
            add("warn", where, f"'Depends on: {dep}' — name dependencies as FEAT-NN so --status can order the features")
        if fid and fid != f"FEAT-{nn}":
            add("error", where, f"Feature ID {fid} does not match the file number FEAT-{nn}")
        if status and status not in FEATURE_STATUSES:
            add("error", where, f"Status '{status}' is not one of {sorted(FEATURE_STATUSES)}")
        if section(t, "Goal") is None:
            add("error", where, "section '## Goal' missing")
        caps_txt = section(t, "Capabilities")
        if caps_txt is None:
            add("error", where, "section '## Capabilities' missing")
            caps_txt = ""
        caps = [(m.group(1) == "x", norm(m.group(2)))
                for m in re.finditer(r"^\s*- \[([ x~])\]\s*(.+)$", caps_txt, re.M)]
        if not caps and caps_txt is not None:
            add("warn", where, "no capability checkboxes")
        if re.search(r"^\s*- \[~\]", caps_txt, re.M):
            add("error", where, "'[~]' is not a valid checkbox — use [x] or [ ]")
        proto = head("Prototype")
        if (CTX / "design.md").exists() and status in ("in-progress", "done"):
            if proto is None or proto.startswith(("pending", "in review")):
                add("warn", where, "built without a locked prototype — path: /prototype NN → review → "
                                   "/prototype NN lock → build (or set '- Prototype: not needed (<reason>)')")
        if proto and proto.startswith("locked") and section(t, "Screens & flows") is None:
            add("error", where, "Prototype says locked but '## Screens & flows' is missing")
        contract = head("Contract")
        if contract is not None:
            body = section(t, "Contract") or ""
            if status in ("in-progress", "done") and contract.startswith(("pending", "in review")):
                add("warn", where, "built without a locked contract — path: /contract NN → review → "
                                   "/contract NN lock → build (or set '- Contract: not needed (<reason>)')")
            if contract.startswith("locked") and not body.lstrip().startswith("Locked"):
                add("error", where, "Contract says locked but '## Contract' does not start with 'Locked <date>'")
        title = (re.search(r"^# Feature \d+\s*[—-]\s*(.+)$", t, re.M) or [None, ""])[1]
        feats[nn] = {"file": where, "status": status, "caps": caps, "title": title.strip()}
    return feats


def parse_bugs():
    bugs, path = [], CTX / "bugs.md"
    if not path.exists():
        add("error", str(path), "missing bugs.md")
        return bugs, {}
    t = path.read_text(encoding="utf-8")
    table = {m.group(1): norm(m.group(2)) for m in
             re.finditer(r"^\|\s*(BUG-[\w-]+)\s*\|[^|]*\|[^|]*\|\s*([^|]+?)\s*\|", t, re.M)}
    seen = set()
    for m in re.finditer(r"^### (BUG-\S+)\s*[—-]\s*(.+?)$(.*?)(?=^### |\Z)", t, re.M | re.S):
        bid, body = m.group(1), m.group(3)
        where = f"{path} {bid}"
        if not re.fullmatch(r"BUG-\d{2}-[a-z]+", bid):
            add("error", where, "bug ID must look like BUG-NN-x (e.g. BUG-02-a)")
        if bid in seen:
            add("error", where, "duplicate bug ID — IDs are never reused")
        seen.add(bid)
        fm = re.search(r"^- Feature:\s*FEAT-(\d{2})\s*(?:·\s*Capability:\s*(.+))?$", body, re.M)
        sm = re.search(r"^- Status:\s*([\w-]+)", body, re.M)
        if not fm:
            add("error", where, "'- Feature: FEAT-NN · Capability: …' line missing")
        if not sm or sm.group(1) not in BUG_STATUSES:
            add("error", where, f"Status missing or not one of {sorted(BUG_STATUSES)}")
        feat = fm.group(1) if fm else None
        if feat and bid[4:6] != feat:
            add("error", where, f"ID number {bid[4:6]} does not match Feature FEAT-{feat}")
        bugs.append({"id": bid, "feat": feat, "cap": norm(fm.group(2) or "") if fm else "",
                     "status": sm.group(1) if sm else None, "where": where})
    for b in bugs:
        if b["id"] not in table:
            add("warn", b["where"], "not listed in the bugs.md summary table")
        elif b["status"] and table[b["id"]] != b["status"]:
            add("error", b["where"], f"summary table says '{table[b['id']]}', block says '{b['status']}'")
    return bugs, table


def check_features(feats, bugs):
    for nn, f in feats.items():
        open_bugs = [b for b in bugs if b["feat"] == nn and b["status"] in OPEN]
        ticked = sum(1 for x, _ in f["caps"] if x)
        total = len(f["caps"])
        derived = ("todo" if ticked == 0 else
                   "done" if ticked == total and not open_bugs else "in-progress")
        f.update(ticked=ticked, total=total, open=len(open_bugs), derived=derived)
        if f["status"] in FEATURE_STATUSES and f["status"] != derived:
            add("error", f["file"], f"Status '{f['status']}' but checkboxes ({ticked}/{total}) and "
                                    f"{len(open_bugs)} open bug(s) give '{derived}'")
        for b in open_bugs:
            if not b["cap"]:
                continue
            match = [x for x, text in f["caps"] if b["cap"] in text or text in b["cap"]]
            if not match:
                add("warn", b["where"], "its Capability text matches no line in the feature file")
            elif any(match):
                add("error", f["file"], f"capability ticked [x] while {b['id']} is {b['status']}")
    for b in bugs:
        if b["feat"] and b["feat"] not in feats and not ONLY:
            add("error", b["where"], f"points at FEAT-{b['feat']}, which has no feature file")


def check_tracker(feats):
    path = CTX / "progress-tracker.md"
    if not path.exists():
        add("error", str(path), "missing progress-tracker.md")
        return
    t = path.read_text(encoding="utf-8")
    if not re.search(r"^## Next\s*$", t, re.M):
        add("error", str(path), "'## Next' section missing")
    rows = {}
    for m in re.finditer(r"^\|\s*FEAT-(\d{2})\s*\|([^|]*)\|\s*([\w-]+)\s*\|\s*(\d+)\s*/\s*(\d+)\s*\|\s*(\d+)\s*\|", t, re.M):
        rows[m.group(1)] = (m.group(3), int(m.group(4)), int(m.group(5)), int(m.group(6)))
    for nn, f in feats.items():
        if "derived" not in f:
            continue
        r = rows.get(nn)
        where = f"{path} FEAT-{nn}"
        if not r:
            add("error", where, "no row in the Features table")
            continue
        st, tk, tot, ob = r
        if st != f["derived"]:
            add("error", where, f"row says '{st}', the feature file gives '{f['derived']}'")
        if (tk, tot) != (f["ticked"], f["total"]):
            add("error", where, f"row says {tk}/{tot}, the feature file has {f['ticked']}/{f['total']}")
        if ob != f["open"]:
            add("error", where, f"row says {ob} open bug(s), bugs.md has {f['open']}")
    if not ONLY:
        for nn in rows:
            if nn not in feats:
                add("error", f"{path} FEAT-{nn}", "row for a feature that has no file")


def in_test_root(parts):
    """True when the file sits in a test/ folder that is not inside a source folder.

    Single app: test/...   Monorepo: services/<name>/test/..., gateway/test/...
    Wrong: src/modules/x/test/..., app/x/test/...
    """
    for i, part in enumerate(parts):
        if part in TEST_ROOTS:
            return not any(p in SOURCE_ROOTS for p in parts[:i])
    return False


def gradle_test_set(parts, name):
    """Kotlin on Gradle: src/test and src/androidTest are the tool's fixed test source sets."""
    return name.endswith(".kt") and any(
        a == "src" and b in ("test", "androidTest") for a, b in zip(parts, parts[1:]))


def check_tests():
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        rel = Path(root).relative_to(".")
        top = rel.parts[0] if rel.parts else ""
        for name in files:
            if not SPEC_RE.search(name):
                continue
            p = str(rel / name)
            if re.search(r"Test\.kt$|Tests\.swift$", name):
                add("warn", p, "use the Spec suffix (FooSpec.kt / FooSpec.swift)")
            if gradle_test_set(rel.parts, name):
                continue
            if not in_test_root(rel.parts) and p in BASELINE:
                add("warn", p, "legacy test location (in context/.kit-baseline.json) — move it as part "
                               "of the structure-alignment feature")
            elif not in_test_root(rel.parts):
                add("error", p, "test file outside test/ — move it to the mirrored path in test/ "
                                "(architecture.md → Test structure)")
            if re.search(r"\.test\.[cm]?[jt]sx?$", name):
                add("warn", p, "use the .spec suffix (.spec.ts / .spec.tsx)")
            if re.match(r"^test_.*\.py$", name) or name.endswith("_test.py"):
                add("warn", p, "use the _spec.py suffix")


def check_templates_filled():
    for name in ("project-overview.md", "architecture.md"):
        p = CTX / name
        if p.exists():
            t = p.read_text(encoding="utf-8")
            n = len(re.findall(r"\bTBD\b|_e\.g\.|^_[A-Z0-9][^_\n]{3,}_\s*$", t, re.M))
            if n:
                add("warn", str(p), f"{n} TBD / template placeholder(s) — agents will stop and ask")
    ai = CTX / "ai-rules.md"
    if ai.exists():
        n = len(re.findall(r"\bTBD\b", ai.read_text(encoding="utf-8")))
        if n:
            add("warn", str(ai), f"{n} TBD value(s) (models, effort, eval thresholds) — gate \"Evals\" cannot judge until they are set")
    d = CTX / "design.md"
    if d.exists():
        s1 = section(d.read_text(encoding="utf-8"), "1. Design direction (HARD — developer fills before the first UI build)") \
             or section(d.read_text(encoding="utf-8"), "1. Design direction")
        if s1 and "TBD" in s1:
            add("warn", str(d), "§1 Design direction still has TBD — UI builds are blocked until it is filled")


CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte", ".py", ".go", ".rs", ".dart", ".kt", ".swift", ".qss", ".sol", ".css", ".scss", ".sql"}


def list_shortcuts():
    out = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") and d != "context"]
        for name in files:
            p = Path(root) / name
            if p.suffix not in CODE_EXT:
                continue
            try:
                for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
                    m = re.search(r"shortcut:\s*(.+)", line)
                    if m:
                        out.append((str(p.relative_to(".")), n, m.group(1).strip()[:160]))
            except (UnicodeDecodeError, OSError):
                pass
    return out


TRACKING = ("context/progress-tracker.md", "context/bugs.md", "context/api-context.md",
            "context/database.md", "context/storage.md", "context/ui-context.md")


def performer_touched_tracking():
    """Tracking files (and feature files) changed in the working tree or since the base commit."""
    import subprocess

    def git(*args):
        r = subprocess.run(["git", *args], capture_output=True, text=True)
        return [x for x in r.stdout.split("\n") if x] if r.returncode == 0 else []

    changed = set(git("diff", "--name-only", "--relative", "HEAD"))
    changed |= set(git("ls-files", "--others", "--exclude-standard"))
    base = os.environ.get("KIT_BASE_REF")          # set by the orchestrator / lead for worktrees
    if base:
        changed |= set(git("diff", "--name-only", "--relative", f"{base}...HEAD"))
    return sorted(f for f in changed if f in TRACKING or
                  (f.startswith("context/features/") and f.endswith(".md")))


def print_status(feats, bugs):
    """The full circle, per feature: decide → build → review → solve → done."""
    done = {nn for nn, f in feats.items() if f.get("derived") == "done"}
    print(f"{'Feature':<9}{'Status':<13}{'Boxes':<8}{'Bugs':<6}Next step")
    for nn, f in sorted(feats.items()):
        text = Path(f["file"]).read_text(encoding="utf-8")
        h = lambda key: (re.search(rf"^- {key}:\s*(.+?)\s*$", text, re.M) or [None, ""])[1]
        deps = [d for d in parse_deps(h("Depends on")) if d != nn and d in feats and d not in done]
        log = re.sub(r"<!--.*?-->", "", section(text, "Check log") or "", flags=re.S).strip()
        mine = [b for b in bugs if b["feat"] == nn]
        waiting = [b["id"] for b in mine if b["status"] == "needs-decision"]
        opened = [b["id"] for b in mine if b["status"] == "open"]
        proto, contract = h("Prototype"), h("Contract")
        if f.get("derived") == "done":
            nxt = "done"
        elif deps:
            nxt = "waits for " + ", ".join("FEAT-" + d for d in deps)
        elif proto.startswith("pending"):
            nxt = f"/prototype {nn}"
        elif proto.startswith("in review"):
            nxt = f"review the canvas, then /prototype {nn} lock"
        elif contract.startswith("pending"):
            nxt = f"/contract {nn}"
        elif contract.startswith("in review"):
            nxt = f"review the contract, then /contract {nn} lock"
        elif waiting:
            nxt = "answer the decision on " + ", ".join(waiting)
        elif opened:
            nxt = f"/solve {nn}"
        elif f.get("ticked", 0) and not log:
            nxt = f"/review {nn}"
        elif f.get("ticked", 0) < f.get("total", 0):
            nxt = f"build FEAT-{nn}"
        else:
            nxt = f"/review {nn}"
        print(f"FEAT-{nn:<4}{f.get('derived', '?'):<13}{str(f.get('ticked', 0)) + '/' + str(f.get('total', 0)):<8}{f.get('open', 0):<6}{nxt}")


def main():
    global ONLY
    ap = argparse.ArgumentParser(description="Kit consistency check")
    ap.add_argument("--feature", help="limit feature/tracker checks to one feature number, e.g. 02")
    ap.add_argument("--baseline", action="store_true",
                    help="record today's misplaced test files as known legacy (used by /adopt)")
    ap.add_argument("--status", action="store_true", help="show each feature's place on the path and its next step")
    ap.add_argument("--debt", action="store_true", help="list `shortcut:` comments (known limits)")
    ap.add_argument("--performer", action="store_true",
                    help="performer subagent check: fail if this work changed a tracking file")
    a = ap.parse_args()
    ONLY = a.feature.zfill(2) if a.feature else None
    if not CTX.is_dir():
        print("kit-check: no context/ folder here — run from the project root")
        return 1
    if a.performer:
        bad = performer_touched_tracking()
        for f in bad:
            print(f"{f}: error — a performer must not edit tracking files; report it in the handoff "
                  "(registry_updates / questions_for_developer) and revert this change")
        print(f"kit-check --performer: {len(bad)} tracking file(s) changed")
        return 1 if bad else 0
    bfile = CTX / ".kit-baseline.json"
    if a.baseline:
        check_tests()
        legacy = sorted(w for s, w, m in findings if s == "error" and "test file outside test/" in m)
        bfile.write_text(json.dumps({"legacy_tests": legacy}, indent=2) + "\n", encoding="utf-8")
        print(f"kit-check: baseline written — {len(legacy)} legacy test file(s) in {bfile}")
        return 0
    if bfile.exists():
        BASELINE.update(json.loads(bfile.read_text(encoding="utf-8")).get("legacy_tests", []))
    feats = parse_features(ONLY)
    bugs, _ = parse_bugs()
    check_features(feats, bugs)
    check_tracker(feats)
    check_tests()
    check_templates_filled()
    if a.status:
        print_status(feats, bugs)
    if a.debt:
        debt = list_shortcuts()
        for path, n, text in debt:
            print(f"{path}:{n}: shortcut — {text}")
        print(f"kit-check: {len(debt)} shortcut comment(s)")
    for sev, where, msg in findings:
        print(f"{where}: {sev} — {msg}")
    errors = sum(1 for f in findings if f[0] == "error")
    print(f"kit-check: {len(feats)} feature(s), {len(bugs)} bug(s), "
          f"{errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if errors else 0


ONLY = None
if __name__ == "__main__":
    sys.exit(main())
