# Conductyr guide

Skills that help you get work ready for [Conductyr](https://conductyr.com), and get it moving again when it stops.

| Skill | What it does |
| --- | --- |
| `/conductyr-guide:set-up-release` | Walks you through your tools, repos and `release.toml`, and checks that the setup can finish a release. Start here. |
| `/conductyr-guide:write-issues` | Turns an idea into issues with one behavior each, a clear "Done when" and the right blockers. Also fixes issues that keep failing their plan check. |
| `/conductyr-guide:unblock-release` | Finds out why a release or an issue has stopped, explains it in plain words, and suggests the fix. |

They draft and check without asking. They ask before they change anything in Linear or your repos, register or restart a release, answer a question or let agents start.

The two scripts only read. You can run them yourself: `python3 skills/set-up-release/scripts/preflight.py release.toml` checks a setup, and `python3 skills/unblock-release/scripts/stuck.py` shows what's holding things up.

To create the issues for you, Claude Code needs a Linear connection with write access. Without one, you get text ready to paste.
