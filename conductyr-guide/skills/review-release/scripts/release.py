#!/usr/bin/env python3
"""Show what a person needs to decide whether to merge a Conductyr release.

    python3 release.py                every release with an open release pull request
    python3 release.py payments-v2    one release

Reads the daemon's local page, the run folders and GitHub (through `gh`). It
only reads: nothing is started, merged or changed. Works with the Python that
ships with Apple's command line tools.

Exits 0 when nothing holds the release, 1 when something does, 2 when it can't
tell.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOME = os.environ.get("CONDUCTYR_HOME") or os.path.expanduser("~/Library/Application Support/Conductyr")
RANK = {"high": 0, "medium": 1, "low": 2}
# Sentences in which an agent admits it didn't try something.
UNTRIED = re.compile(r"\b(not (yet )?(been )?(checked|tested|run|tried|verified)|(did|could|was|were|have|has)(n't| not)\b.{0,60}"
                     r"\b(run|test|tested|check|checked|try|tried|verify|verified|create|open)|no (automated )?test|untested|"
                     r"still needs? |needs? a (look|person|manual)|by hand)", re.I)


def page():
    """The page's own data, or None when the daemon doesn't answer."""
    try:
        with open(os.path.join(HOME, "daemon-addr")) as f:
            address = f.read().strip()
        with urllib.request.urlopen("http://%s/api/issues" % address, timeout=20) as r:
            data = json.load(r)
        return data if isinstance(data.get("issues"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def gh(*args):
    """What `gh` printed as JSON, or None when it failed."""
    try:
        p = subprocess.run(("gh",) + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           stdin=subprocess.DEVNULL, timeout=60)
        return json.loads(p.stdout.decode("utf-8", "replace")) if p.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def review_runs(slug, repo, commit):
    """Folders of the runs that reviewed this commit of the whole release.

    A big release is split across several reviewers, so there can be more than one.
    """
    name = "release-review-%s-%s" % (repo.replace("/", "--"), (commit or "")[:12])
    found = []
    runs = os.path.join(HOME, "runs")
    for run in sorted(os.listdir(runs)) if os.path.isdir(runs) else []:
        folder = os.path.join(runs, run)
        process = read_json(os.path.join(folder, "process"))
        if process.get("release") == slug and str(process.get("issue", "")).startswith(name):
            result = read_json(os.path.join(folder, "result.json"))
            if isinstance(result.get("findings"), list):
                found.append((folder, result["findings"]))
    return found


def untried(url):
    """Sentences in an issue's pull request that say what wasn't checked."""
    pr = gh("pr", "view", url, "--json", "body")
    if pr is None:
        return None
    text = re.sub(r"<!--.*?-->", "", pr.get("body") or "", flags=re.S)
    parts = [s.strip(" -*\t") for line in text.splitlines() for s in re.split(r"(?<=[.!?])\s+", line)]
    return [s for s in parts if s and UNTRIED.search(s)]


def show_pull(p, review):
    """Print one release pull request; return what holds it."""
    held = []
    print("  %s" % p["url"])
    pr = gh("pr", "view", p["url"], "--json",
            "state,isDraft,mergeable,headRefOid,additions,deletions,changedFiles,statusCheckRollup")
    if pr is None:
        print("    GitHub couldn't be read. Check `gh auth status`.")
        return None
    print("    %s%s into %s, %s files, +%s -%s" % (
        pr["state"].lower(), ", draft" if pr["isDraft"] else "", p["base_branch"],
        pr["changedFiles"], pr["additions"], pr["deletions"]))
    if pr["state"] != "OPEN":
        return held
    if pr["isDraft"]:
        held.append("the pull request is a draft")
    if pr["mergeable"] == "CONFLICTING":
        held.append("it conflicts with %s" % p["base_branch"])
    checks = [(c.get("name") or c.get("context"), c.get("conclusion") or c.get("state") or "running")
              for c in pr["statusCheckRollup"] or []]
    bad = sorted(set("%s: %s" % (n, r.lower()) for n, r in checks if r not in ("SUCCESS", "NEUTRAL", "SKIPPED")))
    print("    checks: %s" % (", ".join(bad) if bad else "%d passed" % len(checks) if checks else "none ran"))
    if bad:
        held.append("checks aren't green")
    elif not checks:
        held.append("no checks ran")
    seen = (review or {}).get("commit")
    if seen and seen != pr["headRefOid"]:
        since = gh("api", "repos/%s/compare/%s...%s" % (p["repo"], seen, pr["headRefOid"])) or {}
        print("    %s commits since the whole-release review, so no review read them together with the rest"
              % since.get("ahead_by", "some"))
        for f in (since.get("files") or [])[:20]:
            print("      %s" % f["filename"])
    return held


def show_review(slug, v):
    """Print the whole-release review of one repo; return what holds it."""
    state = {"none": "not reviewed yet", "reviewing": "being reviewed", "reading": "findings being read a second time",
             "filing": "findings being filed", "reviewed": "reviewed"}.get(v.get("state"), v.get("state"))
    print("  whole-release review of %s: %s at %s" % (v["repo"], state, (v.get("commit") or "no commit")[:7]))
    if v.get("state") != "reviewed":
        return ["the whole-release review isn't finished"]
    print("    %s findings, %s serious, %s already noted by an issue's own review" % (
        v.get("raised"), v.get("serious"), v.get("repeats")))
    runs = review_runs(slug, v["repo"], v.get("commit"))
    if v.get("raised") and not runs:
        print("    Its run folder is gone, so read the findings in Linear (label review-follow-up)")
    for folder, findings in runs:
        print("    %s" % folder)
        for f in sorted(findings, key=lambda f: RANK.get(f.get("severity"), 3)):
            print("      %s, %s%s: %s (%s:%s)" % (
                f.get("severity"), f.get("lens"), ", seen before" if f.get("restates") else "",
                f.get("title") or "untitled", f.get("file"), f.get("line")))
            print("        %s" % " ".join(str(f.get("summary", "")).split()))
    held = v.get("held_by") or []
    names = [h if isinstance(h, str) else str(h.get("key") or h) for h in held]
    return ["serious findings are still being fixed: " + ", ".join(names)] if names else []


def show_release(r, issues):
    print("%s (%s)" % (r.get("name"), r["slug"]))
    spend, counts = r.get("spend") or {}, r.get("counts") or {}
    # An issue that merged and then asked something counts under needs_you and
    # again, on its own, under merged_asking.
    asking = counts.get("merged_asking", 0)
    merged = counts.get("merged", 0) + asking
    total = sum(v for k, v in counts.items() if isinstance(v, int) and k != "merged_asking")
    print("  %s of %s issues merged, $%.2f of $%.2f used" % (
        merged, total, spend.get("committed_usd", 0), spend.get("cap_usd", 0)))
    held, unknown = [], False
    review = r.get("review") or {}
    if merged < total:
        held.append("%d issues aren't merged" % (total - merged))
    if asking:
        print("  %d merged, but the step after the merge asked something. See the unblock-release script" % asking)
    later = r.get("left_for_later") or []
    if later:
        print("  left for later: filed while the release ran, not built, and not holding it")
        for i in later:
            print("    %s  %s" % (i.get("key"), i.get("title", "")))
    for u in review.get("unproven") or []:
        held.append("not proven merged: %s" % (u if isinstance(u, str) else " ".join(str(x) for x in u.values() if isinstance(x, str))))
    if not r.get("ships_by_pr"):
        print("  This release has no release branch: each issue merged into the base branch by itself.")
    by_repo = {v["repo"]: v for v in review.get("repos") or []}
    if r.get("ships_by_pr") and not r.get("pull_requests"):
        held.append("there's no release pull request yet")
    for p in r.get("pull_requests") or []:
        got = show_pull(p, by_repo.get(p["repo"]))
        unknown |= got is None
        held += got or []
    for v in by_repo.values():
        held += show_review(r["slug"], v)

    mine = sorted((i for i in issues if i["release"] == r["slug"]), key=lambda i: i["key"])
    with ThreadPoolExecutor(8) as pool:
        said = list(pool.map(lambda i: untried(i["pr_url"]) if i.get("pr_url") else [], mine))
    print("  issues, with what their pull requests say wasn't checked")
    for i, lines in zip(mine, said):
        print("    %s  %s (%s)" % (i["key"], i.get("title", ""), i["state"].replace("_", " ")))
        if i.get("pr_url"):
            print("      %s" % i["pr_url"])
        if lines is None:
            print("      couldn't read it on GitHub")
        for line in lines or []:
            print("      - %s" % line)
    pulls = r.get("pull_requests") or []
    shipped = bool(pulls) and all(p.get("state") == "merged" for p in pulls)
    print("  %s" % ("already merged" if shipped else
                    "holds it: " + "; ".join(held) if held else
                    "GitHub couldn't be read, so this isn't the whole picture" if unknown else
                    "Nothing in Conductyr or on GitHub holds it. The rest is a person's call."))
    print()
    return 0 if shipped else 2 if unknown and not held else 1 if held else 0


def main(args):
    if len(args) > 1 or any(a.startswith("-") for a in args):
        print(__doc__)
        return 2
    data = page()
    if data is None:
        print("The daemon isn't answering, so the release's state can't be read.")
        print("Look at the end of %s" % os.path.join(HOME, "daemon.log"))
        return 2
    releases = data.get("releases", [])
    if args:
        chosen = [r for r in releases if r["slug"] == args[0]]
        if not chosen:
            print("No release called %s. See `conductyr list`." % args[0])
            return 2
    else:
        chosen = [r for r in releases if any(p.get("state") == "open" for p in r.get("pull_requests") or [])]
        if not chosen:
            print("No release has an open release pull request.")
            return 0
    return max(show_release(r, data["issues"]) for r in chosen)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
