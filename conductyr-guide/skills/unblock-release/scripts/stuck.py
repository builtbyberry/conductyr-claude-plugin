#!/usr/bin/env python3
"""Show what is holding up Conductyr's releases, and what clears it.

    python3 stuck.py                every release that isn't finished
    python3 stuck.py payments-v2    one release
    python3 stuck.py PAY-41         one issue, with its runs and open findings

Reads the daemon's local page, or `conductyr status` when that's down. It only
reads: nothing is started, answered, cleared or changed. Works with the Python
that ships with Apple's command line tools.

Exits 0 when nothing needs a person, 1 when something does, 2 when it can't tell.
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

HOME = os.environ.get("CONDUCTYR_HOME") or os.path.expanduser("~/Library/Application Support/Conductyr")


def page():
    """The page's own data, or None when the daemon doesn't answer."""
    try:
        with open(os.path.join(HOME, "daemon-addr")) as f:
            address = f.read().strip()
    except OSError:
        return None
    try:
        with urllib.request.urlopen("http://%s/api/issues" % address, timeout=20) as r:
            data = json.load(r)
        return data if isinstance(data.get("issues"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def status():
    try:
        p = subprocess.run(["conductyr", "status", "--json"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=60)
        return json.loads(p.stdout.decode("utf-8", "replace"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def ago(when):
    try:
        then = datetime.strptime(when[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return ""
    minutes = int((datetime.now(timezone.utc) - then).total_seconds() // 60)
    if minutes < 90:
        return "%d min ago" % max(minutes, 0)
    return "%d h ago" % (minutes // 60) if minutes < 2880 else "%d days ago" % (minutes // 1440)


def say(indent, label, text):
    lines = [l for l in str(text or "").strip().splitlines() if l.strip()]
    for n, line in enumerate(lines):
        print("%s%s%s" % (" " * indent, "%-10s" % (label if n == 0 else ""), line))


def show_attention(a):
    print("    %s" % str(a.get("reason") or a.get("kind") or "?").replace("_", " "))
    say(6, "why", a.get("detail"))
    d = a.get("decision") or {}
    if d.get("question") and d["question"] not in str(a.get("detail")):
        say(6, "question", d["question"])
    if d.get("detail"):
        say(6, "context", d["detail"])
    for o in d.get("options") or []:
        text = o if isinstance(o, str) else " ".join(str(v) for k, v in o.items() if isinstance(v, str))
        say(6, "option", text)
    say(6, "suggests", a.get("recommendation"))
    say(6, "next", a.get("next"))
    if a.get("act") and a["act"] not in str(a.get("next")):
        say(6, "command", a["act"])


def show_issue(i, reasons, full):
    print("  %s  %s" % (i["key"], i.get("title", "")))
    since = ago(i.get("state_since"))
    cost = "$%.2f" % i.get("cost_usd", 0)
    if i.get("estimated_cost_usd"):
        cost += " + $%.2f estimated" % i["estimated_cost_usd"]
    print("    %s%s, %s runs, %s" % (i["state"].replace("_", " "), " (%s)" % since if since else "",
                                    i.get("run_count", 0), cost))
    if i.get("pr_url"):
        print("    " + i["pr_url"])
    for a in i.get("attention") or []:
        show_attention(a)
    if not i.get("attention"):
        say(4, "now", i.get("action"))
        if i["state"] != "merged" and reasons.get(i["key"]) not in (None, i.get("action")):
            say(4, "plan", reasons[i["key"]])
    runs = i.get("runs") or []
    if not (full or i.get("attention")) or not runs:
        return
    print("    runs, newest first")
    for r in runs if full else runs[:6]:
        gate = r.get("gate") or {}
        end = r.get("result") or ("running" if not r.get("ended_at") else "ended without a result")
        extra = ", %s findings" % gate["findings"] if gate.get("findings") else ""
        print("      %-11s %-16s %s%s" % (r.get("kind"), end, ago(r.get("launched_at")), extra))
        folder = os.path.join(HOME, "runs", str(r.get("run_id")))
        if os.path.isdir(folder):
            print("        %s" % folder)
    still = [f for f in i.get("findings") or [] if f.get("status") not in ("fixed", "noted", "out_of_scope")]
    if still and i["state"] != "merged":
        print("    findings not fixed")
        for f in still:
            print("      %s %s: %s (%s:%s) %s" % (f.get("id"), f.get("severity"), f.get("title"),
                                                f.get("file"), f.get("line"), f.get("status")))


def main(args):
    if len(args) > 1 or any(a.startswith("-") for a in args):
        print(__doc__)
        return 2
    want = args[0] if args else None
    text = status()
    reasons = {q["issue"]: q.get("reason")
               for r in text.get("releases", []) for q in r.get("queue", [])}
    data = page()
    if data is None:
        print("The daemon isn't answering, so nothing starts, checks or merges.")
        print("Look at the end of %s" % os.path.join(HOME, "daemon.log"))
        for n in text.get("needs_you", []):
            print("  %s  %s" % (n.get("subject"), str(n.get("kind")).replace("_", " ")))
            say(6, "why", n.get("detail"))
            say(6, "command", n.get("act"))
        return 1 if text else 2

    issues = data["issues"]
    one = [i for i in issues if want and i["key"].lower() == want.lower()]
    releases = [r for r in data.get("releases", [])
                if (r["slug"] == want if want and not one else
                    r["slug"] == one[0]["release"] if one else not r.get("is_finished"))]
    if want and not releases:
        for r in data.get("releases", []):
            if any(str(i.get("key")).lower() == want.lower() for i in r.get("left_for_later") or []):
                print("%s was filed while %s ran, so it's left for later. Moving it to a startable status adds it to the release."
                      % (want.upper(), r["slug"]))
                return 0
        print("No release or issue called %s. See `conductyr list`." % want)
        return 2
    waiting = 0
    if not releases:
        print("Every release is finished.")
    for r in releases:
        slots, spend = r.get("slots") or {}, r.get("spend") or {}
        print("%s (%s)" % (r.get("name"), r["slug"]))
        print("  %d of %d agents busy, autostart %s, $%.2f of $%.2f used" % (
            slots.get("used", 0), slots.get("max", 0), "on" if slots.get("autostart") else "OFF: it starts nothing by itself",
            spend.get("committed_usd", 0), spend.get("cap_usd", 0)))
        if r.get("freeze_at"):
            print("  freeze: %s" % r["freeze_at"])
        for b in r.get("ci") or []:
            print("  CI on %s in %s: %s" % (b.get("branch"), b.get("repo"), b.get("state")))
        say(2, "held", (r.get("up_next") or {}).get("hold"))
        mine = [i for i in issues if i["release"] == r["slug"] and i["state"] != "merged"]
        for a in r.get("attention") or []:
            waiting += 1
            show_attention(a)
        order = {"needs_you": 0, "working": 1, "blocked": 2, "queued": 3}
        for i in one or sorted(mine, key=lambda i: order.get(i["state"], 4)):
            waiting += i["state"] == "needs_you"
            show_issue(i, reasons, bool(one))
        if r.get("left_for_later") and not one:
            print("  left for later: not built until moved to a startable status, and not holding the release")
            for i in r["left_for_later"]:
                print("    %s  %s" % (i.get("key"), i.get("title", "")))
        print()
    print("%d waiting on a person" % waiting if waiting else "Nothing here needs a person")
    return 1 if waiting else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
