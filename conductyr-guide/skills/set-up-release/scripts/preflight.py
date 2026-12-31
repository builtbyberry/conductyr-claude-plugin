#!/usr/bin/env python3
"""Check that this Mac, and optionally one release config, is ready for Conductyr.

    python3 preflight.py                  check the tools, sign-ins and daemon
    python3 preflight.py release.toml     also check the config and its repos

Runs `conductyr check`, then looks at what it doesn't cover. Nothing is
registered, written or changed, no issue is started, and no key is printed. For
a release that runs your own workflow ([workflow] owner = "external"),
`conductyr check` also starts Claude Code, with that plugin's servers and start
hooks, in a throwaway copy that can't push. Works with the Python that ships
with Apple's command line tools.

Exits 0 when nothing would stop a release, 1 when something would, 2 on misuse.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MARK = {"ok": "ok   ", "fix": "FIX  ", "warn": "warn ", "ask": "?    "}


def run(*cmd, timeout=40):
    """(exit code, output). Never raises: a missing tool is 127, a hang 124."""
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8", "replace").strip()
    except FileNotFoundError:
        return 127, "not found"
    except subprocess.TimeoutExpired:
        return 124, "timed out"


# --- TOML ---------------------------------------------------------------------

TOKEN = re.compile(r'''
    (?P<skip>[ \t\r]+|\#[^\n]*)
  | (?P<ml>"""(?:\\.|[^\\])*?"""|\'\'\'.*?\'\'\')
  | (?P<str>"(?:\\.|[^"\\\n])*"|'[^'\n]*')
  | (?P<punct>[\[\]{}=,.\n])
  | (?P<bare>[A-Za-z0-9_+:-]+(?:\.[0-9][A-Za-z0-9_+:-]*)?)
''', re.X | re.S)


def _tokens(text):
    out, i = [], 0
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m:
            raise ValueError("can't read the config near %r" % text[i:i + 30])
        i = m.end()
        if m.lastgroup != "skip":
            out.append((m.lastgroup, m.group()))
    return out


def _text(kind, raw):
    if kind == "bare":
        return raw
    body, basic = (raw[3:-3], raw[0] == '"') if kind == "ml" else (raw[1:-1], raw[0] == '"')
    if kind == "ml" and body.startswith("\n"):
        body = body[1:]
    if not basic:
        return body
    if kind == "ml":
        body = re.sub(r"\\[ \t]*\n\s*", "", body)
    esc = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", '"': '"', "\\": "\\"}

    def one(m):
        s = m.group(1)
        return chr(int(s[1:], 16)) if s[0] in "uU" else esc.get(s, s)
    return re.sub(r"\\(u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)", one, body, flags=re.S)


def read_toml(path):
    """The config as a dict. Python before 3.11 has no TOML reader, so this
    covers the parts of TOML a release config uses."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        import tomllib
        return tomllib.loads(data.decode())
    except ImportError:
        return parse_toml(data.decode())


def parse_toml(text):
    toks, pos = _tokens(text) + [("punct", "\n")], 0
    root = {}
    here = root

    def newlines():
        nonlocal pos
        while pos < len(toks) and toks[pos] == ("punct", "\n"):
            pos += 1

    def key():
        nonlocal pos
        parts = []
        while True:
            kind, raw = toks[pos]
            if kind == "punct":
                raise ValueError("expected a key")
            # A bare token may hold a dot when a part starts with a digit.
            parts += raw.split(".") if kind == "bare" else [_text(kind, raw)]
            pos += 1
            if toks[pos] != ("punct", "."):
                return parts
            pos += 1

    def value():
        nonlocal pos
        kind, raw = toks[pos]
        pos += 1
        if (kind, raw) == ("punct", "["):
            out = []
            while True:
                newlines()
                if toks[pos] == ("punct", "]"):
                    pos += 1
                    return out
                out.append(value())
                newlines()
                if toks[pos] == ("punct", ","):
                    pos += 1
        if (kind, raw) == ("punct", "{"):
            out = {}
            while toks[pos] != ("punct", "}"):
                pair(out)
                if toks[pos] == ("punct", ","):
                    pos += 1
            pos += 1
            return out
        if kind in ("str", "ml"):
            return _text(kind, raw)
        if raw in ("true", "false"):
            return raw == "true"
        number = raw.replace("_", "")
        for cast in (int, float):
            try:
                return cast(number)
            except ValueError:
                pass
        return raw  # a date

    def down(table, parts):
        for p in parts:
            table = table.setdefault(p, {})
            if isinstance(table, list):
                table = table[-1]
        return table

    def pair(table):
        nonlocal pos
        parts = key()
        if toks[pos] != ("punct", "="):
            raise ValueError("expected = after %s" % ".".join(parts))
        pos += 1
        down(table, parts[:-1])[parts[-1]] = value()

    while True:
        newlines()
        if pos >= len(toks):
            return root
        if toks[pos] == ("punct", "["):
            many = toks[pos + 1] == ("punct", "[")
            pos += 2 if many else 1
            parts = key()
            pos += 2 if many else 1
            if many:
                rows = down(root, parts[:-1]).setdefault(parts[-1], [])
                rows.append({})
                here = rows[-1]
            else:
                here = down(root, parts)
        else:
            pair(here)


def version_of(text):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(n) for n in m.groups()) if m else (0, 0, 0)


# --- The Mac ------------------------------------------------------------------

def update_notice():
    """What Conductyr itself says about a newer version, or a daemon still on an old one."""
    try:
        update = json.loads(run("conductyr", "status", "--json")[1]).get("update")
    except (ValueError, AttributeError):
        return []
    if not update:
        return []
    return [("warn", update.get("message", "A newer Conductyr is out"),
             "when no agents are working: " + ", then ".join(update.get("commands", [])))]


def check_tools():
    def conductyr():
        code, out = run("conductyr", "--version")
        if code:
            return [("fix", "Conductyr isn't installed", "brew install builtbyberry/tap/conductyr")]
        if version_of(out) < (0, 13, 0):
            return [("warn", out + " is older than this check expects",
                     "when no agents are working: brew upgrade conductyr, then conductyr install-agent")]
        return [("ok", out, "")] + update_notice()

    def git():
        return [("ok", "git is installed", "")] if run("git", "--version")[0] == 0 else \
            [("fix", "git isn't installed", "xcode-select --install")]

    def gh():
        code, _ = run("gh", "auth", "status")
        if code == 127:
            return [("fix", "GitHub CLI isn't installed", "brew install gh, then gh auth login")]
        if code:
            return [("fix", "GitHub CLI has a sign-in problem", "gh auth status, then gh auth login")]
        return [("ok", "GitHub CLI is signed in", "")]

    def claude():
        code, out = run("claude", "--version")
        if code:
            return [("fix", "Claude Code isn't on this PATH", "install it, then run claude once to sign in")]
        rows = [("ok", "Claude Code " + out.split(" ")[0], "")]
        # `conductyr check` doesn't notice a login that has ended. The answer
        # also holds an email address, so only this one field is used.
        try:
            signed_in = json.loads(run("claude", "auth", "status")[1]).get("loggedIn")
        except (ValueError, AttributeError):
            signed_in = None
        if signed_in is False:
            rows.append(("fix", "Claude Code isn't signed in, or its login has ended",
                         "run in your own terminal: claude auth login"))
        elif signed_in is None:
            rows.append(("ask", "Couldn't tell if Claude Code is signed in", "claude auth status"))
        else:
            rows.append(("ok", "Claude Code is signed in", ""))
        return rows

    def linear():
        if not shutil.which("conductyr"):
            return []
        code, _ = run("conductyr", "auth", "linear", "--check")
        if code:
            return [("fix", "No working Linear key", "run in your own terminal: conductyr auth linear")]
        return [("ok", "Linear key works", "")]

    def daemon():
        try:
            with urllib.request.urlopen("http://127.0.0.1:7317/", timeout=3):
                return [("ok", "The daemon is running (http://127.0.0.1:7317)", "")]
        except Exception:
            return [("warn", "No daemon on 127.0.0.1:7317, so nothing is watched or started",
                     "conductyr install-agent (ignore this if you use another port)")]

    jobs = [conductyr, git, gh, claude, linear, daemon]
    with ThreadPoolExecutor(len(jobs)) as pool:
        return [r for rows in pool.map(lambda j: j(), jobs) for r in rows]


def codex_ready(cfg):
    """True, False, or None when Codex is there but its sign-in is unclear."""
    program = cfg.get("agents", {}).get("codex", {}).get("program", "codex")
    if run(os.path.expanduser(program), "--version")[0]:
        return False
    return True if run(os.path.expanduser(program), "login", "status")[0] == 0 else None


# --- One repo -----------------------------------------------------------------

def slug_of(url):
    m = re.search(r"github\.com[:/]+([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url)
    return m.group(1).lower() if m else None


def check_repo(repo, flow, builds):
    name, base = repo.get("github", "?"), repo.get("base_branch", "main")
    out = []

    code, text = run("gh", "api", "repos/%s" % name)
    try:
        info = json.loads(text) if code == 0 else {}
    except ValueError:
        info = {}
    push = info.get("permissions", {}).get("push")
    if push is False:
        out.append(("fix", "%s: your GitHub sign-in can't push" % name,
                    "agents push branches and open pull requests; ask for write access"))
    elif push is None:
        out.append(("ask", "%s: couldn't read your access" % name, "gh api repos/%s" % name))
    else:
        out.append(("ok", "%s: you can push" % name, ""))
    if info.get("archived"):
        out.append(("fix", "%s is archived, so it can't take changes" % name, "unarchive it"))

    checkout = repo.get("checkout")
    if not checkout:
        out.append(("fix" if builds else "warn", "%s: no checkout set" % name,
                    "add checkout = \"~/path/to/clone\"; a run can't start without it"))
    else:
        path = os.path.expanduser(checkout)
        code, url = run("git", "-C", path, "remote", "get-url", "origin")
        if not os.path.isdir(path):
            out.append(("fix", "%s: %s doesn't exist" % (name, checkout), "gh repo clone %s %s" % (name, checkout)))
        elif code:
            out.append(("fix", "%s: %s isn't a git clone with an origin" % (name, checkout), "clone the repo there"))
        elif slug_of(url) is None:
            out.append(("ask", "%s: can't tell which repo %s is a clone of" % (name, checkout),
                        "git -C %s remote -v" % checkout))
        elif slug_of(url) != name.lower():
            out.append(("fix", "%s: %s is a clone of %s" % (name, checkout, slug_of(url)),
                        "fix github or checkout so they match"))
        else:
            out.append(("ok", "%s: %s is a clone of it" % (name, checkout), ""))

    # `conductyr check` looks at CI itself when branch_flow is "release".
    if flow != "release":
        # While it only watches, the branch flow may still change.
        out += check_ci(name, repo.get("integration_branch") if flow == "integration" else base, not builds)
    return out


def pr_filter(body):
    """What a workflow says about pull requests: None if it doesn't run on them,
    [] if it runs on all, a list of branch patterns, or "?" if this can't tell."""
    body = re.sub(r"(^|\s)#.*", "", body, flags=re.M)
    lines = [l.rstrip() for l in body.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        m = re.match(r"(\s+)pull_request\s*:(.*)$", line)
        if not m:
            continue
        if m.group(2).strip():
            return "?"
        block = []
        for l in lines[i + 1:]:
            if len(l) - len(l.lstrip()) <= len(m.group(1)):
                break
            block.append(l)
        text = "\n".join(block)
        if re.search(r"branches-ignore|^\s*(paths|paths-ignore|types)\s*:", text, re.M):
            return "?"
        found = re.search(r"^\s*branches\s*:\s*(\[[^\]]*\]|(?:\n\s*-[^\n]*)+)", text, re.M)
        if not found:
            return "?" if "branches" in text else []
        names = [n.strip(" '\"") for n in re.split(r"[,\n]", re.sub(r"\n\s*-", "\n", found.group(1).strip("[]")))]
        names = [n for n in names if n]
        return "?" if any(re.search(r"[!?+\[\]]", n) for n in names) else names
    if re.search(r"^['\"]?on['\"]?\s*:[^\n]*\bpull_request\b", body, re.M) or \
            re.search(r"^\s*-\s*pull_request\s*$", body, re.M):
        return []
    return "?" if re.search(r"\bpull_request\b", body) else None


def runs_on(patterns, branch):
    """GitHub's rule for these: * stops at a slash and ** doesn't."""
    def matches(p):
        parts = re.split(r"(\*\*|\*)", p)
        return re.fullmatch("".join({"**": ".*", "*": "[^/]*"}.get(x, re.escape(x)) for x in parts), branch)
    return not patterns or any(matches(p) for p in patterns)


def check_ci(name, branch, may_use_release=False):
    code, text = run("gh", "api", "repos/%s/contents/.github/workflows?ref=%s" % (name, branch))
    if code and "404" not in text:
        return [("ask", "%s: couldn't read its workflows" % name, "check that CI runs on pull requests")]
    files = [] if code else [f["path"] for f in json.loads(text)
                             if f["path"].endswith((".yml", ".yaml"))]
    found = []
    for path in files:
        code, body = run("gh", "api", "-H", "Accept: application/vnd.github.raw",
                         "repos/%s/contents/%s?ref=%s" % (name, path, branch))
        rule = "?" if code else pr_filter(body)
        if rule is not None:
            found.append((os.path.basename(path), rule))
    if not found:
        return [("warn", "%s: found no GitHub workflow that runs on pull requests" % name,
                 "nothing merges without green CI; add one, unless CI runs somewhere else")]

    def into(target):
        sure = [f for f, rule in found if rule != "?" and runs_on(rule, target)]
        return sure, [f for f, rule in found if rule == "?"]

    out = []
    sure, unsure = into(branch)
    if sure:
        out.append(("ok", "%s: CI runs on pull requests into %s (%s)" % (name, branch, ", ".join(sure)), ""))
    elif unsure:
        out.append(("ask", "%s: can't tell if %s runs on every pull request into %s" % (name, ", ".join(unsure), branch),
                    "read its pull_request filters"))
    else:
        out.append(("fix", "%s: no workflow runs on pull requests into %s" % (name, branch),
                    "nothing merges without green CI; add %s to the branches under pull_request" % branch))
    if may_use_release and not any(into("release/x")):
        out.append(("warn", "%s: no workflow runs on pull requests into a release branch" % name,
                    "to build on one, first add 'release/**' to the branches under pull_request and push"))
    return out


# --- The config ---------------------------------------------------------------

TOOLCHAINS = [
    ("pnpm-lock.yaml", ["pnpm"]), ("yarn.lock", ["yarn"]), ("bun.lock", ["bun"]), ("bun.lockb", ["bun"]),
    ("package-lock.json", ["npm"]), ("Cargo.toml", ["cargo"]), ("composer.json", ["composer", "php"]),
    ("uv.lock", ["uv"]), ("pyproject.toml", ["uv", "python", "python3", "pytest", "poetry"]),
    ("go.mod", ["go"]), ("Gemfile", ["bundle", "bin/rails", "rake"]), ("Package.swift", ["swift"]),
]


def allowed_tools(command):
    for flag in ("--allowedTools", "--allowed-tools"):
        if flag in command:
            rest = []
            for arg in command[command.index(flag) + 1:]:
                if arg.startswith("--"):
                    break
                rest.append(arg)
            return " ".join(rest)
        for arg in command:
            if arg.startswith(flag + "="):
                return arg[len(flag) + 1:]
    return None


def may_run(allowed, program):
    return bool(re.search(r"\bBash(?!\()|Bash\(\s*(\*|%s[\s:*)])" % re.escape(program), allowed))


def board_gaps(allowed):
    """The board commands an agent would be refused."""
    if re.search(r"Bash\(\s*conductyr(:\*|\s*\*|\s*\))", allowed):
        return []
    return [c for c in ("conductyr board", "conductyr notes") if not may_run(allowed, c)]


def external(cfg):
    """True when the release runs the person's own workflow."""
    return cfg.get("workflow", {}).get("owner") == "external"


def check_workflow(cfg, checked=""):
    """The person's own workflow. It needs a reviewer, but no plan check, no
    verifier, no fix rounds and no Linear write key."""
    workers, flow = cfg.get("workers", {}), cfg.get("workflow", {})
    if not workers.get("command"):
        return [("fix", "owner is \"external\", but workers.command is missing", "add the command that runs your workflow")]
    out = []
    for name, cmd in (("workers.command", workers["command"]), ("workflow.after_merge", flow.get("after_merge") or [])):
        if not cmd or os.path.basename(cmd[0]) != "claude":
            continue
        for i, arg in enumerate(cmd):
            if arg == "--plugin-dir" and i + 1 < len(cmd) and not os.path.isdir(os.path.expanduser(cmd[i + 1])):
                out.append(("fix", "%s: %s isn't a folder" % (name, cmd[i + 1]), "name the plugin's folder, not a .zip"))
        text = " ".join(cmd)
        if not re.search(r"--output-format[ =]stream-json", text) or "--verbose" not in cmd:
            out.append(("fix", "%s lacks --output-format stream-json --verbose" % name,
                        "without them Conductyr can't see the cost or a missing sign-in"))
        if allowed_tools(cmd) is None and not re.search(r"--(permission-mode|dangerously)", text):
            out.append(("warn", "%s has no --allowedTools" % name,
                        "nobody is there to approve a tool, so the agent is refused any that asks"))
    if "{issue}" not in " ".join(workers["command"]):
        out.append(("warn", "workers.command doesn't mention {issue}",
                    "make sure your workflow learns the issue key some other way, such as $CONDUCTYR_ISSUE"))
    if flow.get("check", True) is False:
        out.append(("warn", "check = false: nobody but your workflow reviews a change", "it merges on green CI alone"))
    # The review of the whole release needs a reviewer too.
    if flow.get("check", True) is not False or cfg.get("branch_flow", "release") == "release":
        reviewer, codex = cfg.get("agents", {}).get("reviewer", "auto"), codex_ready(cfg)
        if reviewer != "claude" and codex is None:
            out.append(("fix", "Codex is installed but not signed in", "codex login"))
        elif reviewer == "codex" and codex is False:
            out.append(("fix", "Codex should review, but it isn't installed", "install it, or remove reviewer = \"codex\""))
        elif (reviewer == "claude" or codex is False) and not workers.get("review_command"):
            out.append(("fix", "Claude would review, but workers has no review_command",
                        "copy it from the example config, or install Codex; without it nothing merges"))
        elif re.search(r"^\s*review: no reviewer", checked, re.M):
            out.append(("fix", "The review has no reviewer (see the line from conductyr check)",
                        "nothing merges without one"))
        else:
            out.append(("ok", "Conductyr has a reviewer", ""))
    if "no verifier is left" in checked or re.search(r"^\s*(check|verify): no reviewer", checked, re.M):
        out.append(("ok", "Ignore what conductyr check says above about check, verify or a verifier",
                    "a release with your own workflow uses neither"))
    out.append(("ok", "Your workflow updates Linear with its own sign-in; Conductyr needs only its read key", ""))
    return out


def check_builds(cfg, checked=""):
    """`checked` is what `conductyr check` printed."""
    if external(cfg):
        return check_workflow(cfg, checked)
    workers = cfg.get("workers", {})
    command = workers.get("command")
    if not command:
        return [("ok", "No build command, so this release only watches", "")]
    out = []
    for key in ("command", "fix_command"):
        cmd = workers.get(key) or []
        for i, arg in enumerate(cmd):
            if arg == "--plugin-dir" and i + 1 < len(cmd):
                path = os.path.expanduser(cmd[i + 1])
                if not os.path.isdir(path):
                    out.append(("fix", "workers.%s: %s doesn't exist" % (key, cmd[i + 1]),
                                "ls \"$(brew --prefix)/share/conductyr/plugins\""))
        text = " ".join(cmd)
        if "/conductyr:" in text and "--plugin-dir" not in cmd:
            out.append(("fix", "workers.%s uses /conductyr: but has no --plugin-dir" % key,
                        "a run doesn't load your own plugins; add the one Homebrew installs"))
        if re.search(r"(^| )/(build|fix) ", text):
            out.append(("warn", "workers.%s calls the example's placeholder command" % key,
                        "use /conductyr:build and /conductyr:fix, unless your repos have their own"))
        gaps = board_gaps(allowed_tools(cmd) or "") if allowed_tools(cmd) is not None else []
        if gaps:
            out.append(("warn", "workers.%s doesn't allow %s" % (key, " or ".join(gaps)),
                        "agents can't leave handoffs or ideas, or keep notes up to date; add %s to --allowedTools"
                        % " ".join("Bash(%s:*)" % g for g in gaps)))
    allowed = allowed_tools(command)
    if allowed is not None:
        for need in ("git", "gh"):
            if not may_run(allowed, need):
                out.append(("fix", "workers.command doesn't allow %s" % need, "add Bash(%s:*) to --allowedTools" % need))
        for repo in cfg.get("repos", []):
            root = os.path.expanduser(repo.get("checkout") or "")
            if not root:
                continue
            for marker, tools in TOOLCHAINS:
                if os.path.exists(os.path.join(root, marker)) and not any(may_run(allowed, t) for t in tools):
                    out.append(("warn", "%s has %s, but workers.command allows none of: %s"
                                % (repo.get("github"), marker, ", ".join(tools)),
                                "agents can't run its checks; add the ones CI uses"))
    elif os.path.basename(command[0]) == "claude" and not re.search(r"--(permission-mode|dangerously)", " ".join(command)):
        out.append(("warn", "workers.command has no --allowedTools",
                    "nobody is there to approve a tool, so the agent is refused any that asks"))
    if not workers.get("fix_command"):
        out.append(("warn", "No fix_command", "optional: a red base branch then waits for a person"))

    before = len(out)
    codex = codex_ready(cfg)
    reviewer = cfg.get("agents", {}).get("reviewer", "auto")
    if reviewer != "claude" and codex is None:
        out.append(("fix", "Codex is installed but not signed in", "codex login"))
    if reviewer == "claude" or codex is False:
        missing = [k for k in ("check_command", "review_command", "verify_command") if not workers.get(k)]
        if missing:
            out.append(("fix", "Claude would review, but workers has no %s" % ", ".join(missing),
                        "copy them from the example config, or install Codex; without them nothing merges"))
    elif not workers.get("verify_command"):
        out.append(("fix", "No verify_command",
                    "the first review that finds a problem would stop, with no one left to verify the fix; "
                    "copy it from the example config"))
    if any(level == "fix" and "_command" in what for level, what, _ in out[before:]):
        pass  # said already
    elif re.search(r"^\s*(check|review|verify): no reviewer", checked, re.M):
        out.append(("fix", "A gate has no reviewer (see the lines from conductyr check)",
                    "nothing merges without one; copy the missing command from the example config"))
    elif "no verifier is left" in checked:
        out.append(("fix", "No one is left to verify a fix (see the warning from conductyr check)",
                    "give verify_command a model that neither the build command nor the reviewer uses"))
    if cfg.get("tracker", {}).get("write", True):
        if run("conductyr", "auth", "linear", "--write", "--check")[0]:
            out.append(("fix", "No working Linear key with write access",
                        "run in your own terminal: conductyr auth linear --write"))
        else:
            out.append(("ok", "Linear write key works", ""))
    elif cfg.get("branch_flow", "release") == "release":
        out.append(("fix", "tracker.write is false, but this release ends with a review of the whole release",
                    "what it finds can't be filed, so the release pull request could stay a draft; "
                    "remove write = false"))
    else:
        out.append(("warn", "tracker.write is false", "issues won't move or show their pull requests in Linear"))
    return out


def check_lounge(cfg):
    """Idle visits: on by default, and only for a release that Claude builds."""
    command = cfg.get("workers", {}).get("command")
    autostart = cfg.get("schedule", {}).get("autostart")
    if not command and not autostart:
        return []  # only watching
    builder = cfg.get("agents", {}).get("builder") or os.path.basename((command or ["claude"])[0])
    if builder != "claude":
        return []
    lounge = cfg.get("lounge", {})
    visit, day = lounge.get("visit_usd", 0.10), lounge.get("daily_usd", 1.0)
    if visit <= 0 or day <= 0:
        return [("ok", "Lounge visits are off", "")]
    when = "now that autostart is on" if autostart else "once autostart is turned on"
    return [("warn", "Lounge visits are on: idle agents may chat %s" % when,
             "up to about $%.2f a visit and $%.2f per project each calendar day, within the release's cap; "
             "[lounge] daily_usd = 0 turns them off" % (visit, day))]


def check_settings(cfg):
    out = []
    budget, schedule = cfg.get("budget", {}), cfg.get("schedule", {})
    cap, one = budget.get("cap_usd", 200), budget.get("issue_cap_usd", 25)
    workers = schedule.get("max_workers", 2)
    if one * workers > cap:
        out.append(("warn", "%s runs at $%g each could need more than the $%g cap" % (workers, one, cap),
                    "some will wait on budget; raise cap_usd or lower max_workers"))
    if schedule.get("autostart"):
        statuses = cfg.get("mapping", {}).get("startable_statuses", ["Todo"])
        label = cfg.get("mapping", {}).get("ready_label")
        out.append(("warn", "autostart is on: once added, issues in %s%s start by themselves"
                    % (" or ".join(statuses), " with the %s label" % label if label else ""),
                    "each run may spend up to $%g, the release up to $%g" % (one, cap)))
    else:
        out.append(("ok", "autostart is off, so adding this release starts nothing", ""))
    out += check_lounge(cfg)
    if cfg.get("branch_flow", "release") == "release":
        if external(cfg):
            out.append(("warn", "Once every issue is merged, each repo's whole release gets a review",
                        "for up to $%g each; Conductyr files nothing in Linear for this release, so read what it finds yourself"
                        % one))
        elif cfg.get("workers", {}).get("command"):
            out.append(("warn", "Once every issue is merged, each repo's whole release gets a review",
                        "%s, for up to $%g each; a serious problem becomes a new issue%s, so leave room in the cap"
                        % ("it starts by itself" if schedule.get("autostart") else "with autostart on it starts by itself",
                           one, " that agents build" if schedule.get("autostart") else "")))
        out.append(("warn", "Adding it creates the branch release/%s on GitHub, if it isn't there" % cfg.get("slug"),
                    "in each repo; use branch_flow = \"trunk\" to try things without one"))
    return out


# --- Report -------------------------------------------------------------------

def show(title, rows):
    print("\n" + title)
    for level, text, fix in rows:
        print("  %s%s%s" % (MARK[level], text, "\n         -> " + fix if fix else ""))
    return rows


def main(argv):
    if len(argv) > 1 or any(a.startswith("-") for a in argv):
        print(__doc__)
        return 0 if argv in (["-h"], ["--help"]) else 2
    rows = show("This Mac", check_tools())
    if argv:
        path = argv[0]
        if not os.path.isfile(path):
            print("\nno such file: %s" % path)
            return 2
        try:
            early = read_toml(path)
        except Exception:
            early = {}  # said below
        # With your own workflow, each command is tried in each repo, for up to a minute.
        tries = 2 * len(early.get("repos", [])) if external(early) else 0
        code, text = run("conductyr", "check", path, timeout=60 + 65 * tries)
        print("\nconductyr check\n" + "\n".join("  " + line for line in text.splitlines()))
        rows += show("Config", [("ok", "conductyr check passed; read its warnings above", "")] if code == 0
                     else [("fix", "conductyr check failed", "fix what it says above first")])
        loads = "is valid" in text or not shutil.which("conductyr")
        try:
            if not loads:
                raise ValueError("the file has to load first")
            cfg = read_toml(path)
        except Exception as e:
            rows += show("Not checked", [("ask", "The rest of the config: %s" % e, "")])
            cfg = None
        if cfg is not None:
            builds = bool(cfg.get("workers", {}).get("command"))
            flow = cfg.get("branch_flow", "release")
            repos = cfg.get("repos", [])
            with ThreadPoolExecutor(8) as pool:
                per_repo = list(pool.map(lambda r: check_repo(r, flow, builds), repos))
            rows += show("Repos", [r for one in per_repo for r in one])
            rows += show("Agents", check_builds(cfg, text))
            rows += show("What adding it does", check_settings(cfg))
    fixes = sum(r[0] == "fix" for r in rows)
    unsure = sum(r[0] == "ask" for r in rows)
    print("\n%s%s" % ("%d to fix" % fixes if fixes else "Nothing to fix",
                      ", %d couldn't be checked" % unsure if unsure else ""))
    return 1 if fixes else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
