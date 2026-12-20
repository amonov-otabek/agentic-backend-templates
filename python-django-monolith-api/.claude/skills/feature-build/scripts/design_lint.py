#!/usr/bin/env python3
"""design-lint: the free design gate for UI code. Zero LLM tokens.

Finds the patterns that make a UI look AI-generated or bypass the design tokens.
Python 3.8+ standard library only.

Usage (from the project root):
  python3 design_lint.py                  # UI files changed vs HEAD + untracked (default)
  python3 design_lint.py --base main      # UI files changed vs a branch/commit
  python3 design_lint.py path/a.tsx dir/  # explicit files or folders
  python3 design_lint.py --all            # every UI file in the repo (slow on big apps)

Exit code 1 when any `error` is found; `warn` never fails.
Suppress one line with a reason:  // design-lint-ignore: <reason>
Token/theme files (where raw values belong) are skipped for value rules; extend the list
with `.design-lint.json` → {"token_files": ["src/styles/brand.css"], "allow_fonts": ["Inter"]}.
Fonts named on the `- Fonts:` line of context/design.md are allowed automatically.
"""
import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

WEB = {".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte", ".html", ".css", ".scss", ".sass", ".less", ".rs"}
DART = {".dart"}
KIND = {".dart": "dart", ".kt": "kotlin", ".swift": "swift", ".py": "py"}  # anything else: "web"
UI_EXT = WEB | set(KIND) | {".qss"}
SKIP_DIRS = {"node_modules", "target", ".git", "dist", "build", "out", ".next", ".nuxt", ".dart_tool",
             "coverage", "prototype", ".expo", "test", "tests", "integration_test", "androidTest", "e2e"}
ROOT_SKIP = {"ios", "android"}  # generated platform folders (Flutter / React Native) — only at the project root
SKIP_FILE = re.compile(r"(\.spec\.|\.test\.|_spec\.|_test\.|\.stories\.|\.d\.ts$|\.min\.|\.g\.dart$|\.freezed\.dart$|(?:Spec|Tests?)\.(?:kt|swift)$)")
TOKEN_FILES = ["**/globals.css", "**/global.css", "**/styles.css", "**/tokens.*", "**/*tokens*",
               "**/theme.*", "**/*theme*", "**/tailwind.config.*", "**/app_colors.dart",
               "**/colors.*", "**/palette.*", "**/ui/theme/*", "**/Theme/*", "**/theme/*", "**/*Theme*", "**/*Tokens*", "**/components/ui/*", "**/shared/components/ui/*"]
BANNED_FONTS = ["Inter", "Roboto", "Arial", "Helvetica", "Open Sans", "Poppins", "Montserrat"]
TW_PALETTE = ("slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|"
              "cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose")
TW_PREFIX = r"(?:bg|text|border|from|via|to|ring|fill|stroke|shadow|outline|decoration|divide|placeholder|caret|accent)"
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]")

NAMED = "red|orange|yellow|green|mint|teal|cyan|blue|indigo|purple|pink|brown|gray|black|white|magenta"

# (rule id, severity, regex, message, applies to: "all" or kinds joined with "|" — web, dart, kotlin, swift, py; value rule?)
RULES = [
    ("hex-color", "error", re.compile(r"(?:(?<=[:\"'`\[(,=])|(?<=[:,=(]\s))#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b(?![\w-]|\s*[=(])"),
     "raw hex colour — use a token", "web|kotlin|swift|py", True),
    ("raw-color-fn", "error", re.compile(r"\b(?:rgba?|hsla?|oklch)\((?![^)]*var\()"),
     "raw colour function — use a token", "web", True),
    ("tw-palette", "error", re.compile(rf"\b{TW_PREFIX}-(?:{TW_PALETTE})-\d{{2,3}}\b"),
     "default Tailwind palette colour — use a semantic token (bg-primary, text-muted-foreground…)", "web", False),
    ("tw-arbitrary-color", "error", re.compile(rf"\b{TW_PREFIX}-\[(?:#|rgb|hsl|oklch)"),
     "arbitrary colour value — add a token instead", "web", False),
    ("tw-arbitrary-size", "warn", re.compile(r"\b(?:[pm][trblxy]?|gap|space-[xy]|w|h|min-w|max-w|min-h|max-h|top|left|right|bottom|inset|rounded|text|leading|tracking)-\[\d+(?:\.\d+)?(?:px|rem|em)\]"),
     "arbitrary size off the scale — use the spacing/type scale", "web", False),
    ("gradient", "warn", re.compile(r"(?:\bbg-(?:gradient|linear|radial|conic)-|\blinear-gradient\(|\bradial-gradient\(|\bLinearGradient\b)"),
     "gradient — allowed only if design.md → Design direction asks for it", "all", True),
    ("gradient-text", "error", re.compile(r"\bbg-clip-text\b|background-clip:\s*text"),
     "gradient text is a banned AI pattern (design.md → Banned patterns)", "web", False),
    ("glass", "warn", re.compile(r"\bbackdrop-blur\b|backdrop-filter:|\bBackdropFilter\b"),
     "glassmorphism — allowed only if design.md → Design direction asks for it", "all", False),
    ("inline-style", "warn", re.compile(r"\bstyle=\{\{|\bstyle=\"(?!\s*\")|:style=\"|\bstyle:\s*\"(?!\s*\")"),
     "inline style — use classes/tokens", "web", False),
    ("important", "warn", re.compile(r"!important\b"),
     "!important — fix specificity instead", "web", False),
    ("z-index", "warn", re.compile(r"\bz-\[?\d{3,}\]?|z-index:\s*\d{3,}"),
     "huge z-index — use the z-index scale", "web", False),
    ("emoji-icon", "warn", EMOJI,
     "emoji in UI — use the icon set from design.md", "all", False),
    ("dart-raw-color", "error", re.compile(r"\bColor\(0x[0-9A-Fa-f]{6,8}\)|\bColor\.fromARGB\(|\bColor\.fromRGBO\("),
     "raw Color — use the theme (Theme.of(context).colorScheme / app tokens)", "dart", True),
    ("kotlin-raw-color", "error", re.compile(r"\bColor\(\s*(?:0x[0-9A-Fa-f]{6,8}|red\s*=|\d)|\bColor\.(?!Transparent\b|Unspecified\b)[A-Z]\w*\b(?!\s*\()|\bparseColor\("),
     "raw Color — use MaterialTheme.colorScheme / the app tokens", "kotlin", True),
    ("kotlin-raw-size", "warn", re.compile(r"\b\d+(?:\.\d+)?\.sp\b|RoundedCornerShape\(\s*\d"),
     "raw font size / radius — use MaterialTheme.typography / shapes", "kotlin", True),
    ("swift-raw-color", "error", re.compile(rf"\b(?:UI|NS)?Color\(\s*(?:red|hue|white|hex|displayP3Red|\.sRGB)\b|\bColor\.(?:{NAMED})\b|\((?:\.({NAMED}))\)|\bUIColor\.system\w+"),
     "raw colour — use the asset-catalog / theme tokens (Color.appPrimary…)", "swift", True),
    ("swift-raw-size", "warn", re.compile(r"\.system\(size:\s*\d|\bcornerRadius(?:\(|:)\s*\d"),
     "raw font size / radius — use the type and radius tokens", "swift", True),
    ("qt-raw-color", "error", re.compile(r"\bQColor\(\s*(?:[\"']|\d)|\bQt\.(?:GlobalColor\.)?(?:red|green|blue|cyan|magenta|yellow|gray|darkGray|lightGray|black|white)\b"),
     "raw QColor — read the colour from the theme tokens", "py", True),
    ("qt-inline-style", "warn", re.compile(r"\.setStyleSheet\(\s*[f\"']"),
     "inline stylesheet — put the rule in the theme .qss and set an objectName / property", "py", True),
    ("qt-raw-size", "warn", re.compile(r"\bsetPointSize(?:F)?\(\s*\d|\bsetPixelSize\(\s*\d|\bQFont\(\s*[\"']"),
     "raw font — use the theme typography", "py", True),
    ("dart-material-color", "error", re.compile(r"\bColors\.(?!transparent\b)[a-z]\w*"),
     "Material default colour — use the theme colour scheme", "dart", True),
    ("dart-raw-fontsize", "warn", re.compile(r"\bfontSize:\s*\d"),
     "raw fontSize — use Theme.of(context).textTheme", "dart", True),
    ("dart-raw-radius", "warn", re.compile(r"BorderRadius\.circular\(\s*\d"),
     "raw radius — use the radius tokens", "dart", True),
]
ANCHOR_RE = re.compile(r"""\b(?:href|to|id|for|xlink:href|aria-[\w-]+|data-[\w-]+)\s*=\s*\{?["'`]#[\w-]*["'`]\}?""")
QUOTED_HEX = re.compile(r"['\"`]#[0-9a-fA-F]{3,8}\b")
FONT_RE = re.compile(r"(?:font-family\s*:|fontFamily\s*:|font-\[|next/font/google|fonts\.googleapis\.com|GoogleFonts\.)([^\n;]*)", re.I)


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.split("\n")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []


def changed_files(base):
    # --relative: paths relative to the current folder, so a project inside a monorepo works
    files = run(["git", "diff", "--name-only", "--relative", "--diff-filter=ACMR", base])
    files += run(["git", "ls-files", "--others", "--exclude-standard"])
    return [f for f in dict.fromkeys(files) if f]


def expand(paths):
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            out += [str(f) for f in p.rglob("*") if f.is_file()]
        elif p.is_file():
            out.append(str(p))
    return out


def is_ui(path):
    p = Path(path)
    return (p.suffix in UI_EXT and not SKIP_FILE.search(p.name)
            and not any(part in SKIP_DIRS for part in p.parts[:-1])
            and not (len(p.parts) > 1 and p.parts[0] in ROOT_SKIP))


def allowed_fonts(cfg):
    fonts = set(cfg.get("allow_fonts", []))
    design = Path("context/design.md")
    if design.exists():
        m = re.search(r"^- Fonts:\s*(.+)$", design.read_text(encoding="utf-8"), re.M)
        if m and "TBD" not in m.group(1):
            fonts |= {f.strip(" `*") for f in re.split(r"[,/+]| and ", m.group(1)) if f.strip()}
    return fonts


def lint(path, token_globs, fonts_ok):
    findings = []
    ext = Path(path).suffix
    kind = KIND.get(ext, "web")
    token_file = any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch("/" + path, g) for g in token_globs)
    try:
        lines = Path(path).read_text(encoding="utf-8").split("\n")
    except (UnicodeDecodeError, OSError):
        return findings
    for n, line in enumerate(lines, 1):
        if ("design-lint-ignore:" in line or re.match(r"\s*(//|/\*|\*\s|<!--)", line)
                or (ext == ".py" and re.match(r"\s*#", line))):
            continue
        for rid, sev, rx, msg, scope, value_rule in RULES:
            if (scope != "all" and kind not in scope.split("|")) or (value_rule and token_file):
                continue
            if rid == "hex-color" and ext in (".ts", ".js", ".rs", ".kt", ".swift", ".py") and not QUOTED_HEX.search(line):
                continue  # plain .ts/.js: only quoted hex strings, not `#private` fields
            probe = ANCHOR_RE.sub("", line) if rid == "hex-color" else line
            if rx.search(probe):
                findings.append((path, n, sev, rid, msg))
        fm = FONT_RE.search(line)
        if fm:
            for font in BANNED_FONTS:
                if re.search(rf"\b{re.escape(font)}\b", fm.group(1) + line) and font not in fonts_ok:
                    findings.append((path, n, "error", "default-font",
                                     f"'{font}' is a default AI font — pick fonts in design.md → Design direction (- Fonts:)"))
                    break
    return findings


def main():
    ap = argparse.ArgumentParser(description="Design lint (free design gate for UI code)")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--base", default="HEAD")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    cfg_path = Path(".design-lint.json")
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    token_globs = TOKEN_FILES + cfg.get("token_files", [])
    fonts_ok = allowed_fonts(cfg)

    if a.paths:
        files = expand(a.paths)
    elif a.all:
        files = run(["git", "ls-files"]) or expand(["."])
    else:
        files = changed_files(a.base)
    files = [f for f in files if f and is_ui(f) and Path(f).exists()]
    if not files:
        if not a.paths and not run(["git", "rev-parse", "--is-inside-work-tree"]):
            print("design-lint: not a git repository — pass the UI paths to check, or use --all")
            return 1
        print("design-lint: no UI files to check")
        return 0

    findings = [x for f in files for x in lint(f, token_globs, fonts_ok)]
    for path, n, sev, rid, msg in findings:
        print(f"{path}:{n}: {sev} [{rid}] {msg}")
    errors = sum(1 for f in findings if f[2] == "error")
    warns = len(findings) - errors
    print(f"design-lint: {len(files)} file(s), {errors} error(s), {warns} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
