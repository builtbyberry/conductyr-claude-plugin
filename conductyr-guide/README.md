# Conductyr guide

Skills that help you get work ready for [Conductyr](https://conductyr.com).

| Skill | What it does |
| --- | --- |
| `/conductyr-guide:set-up-release` | Walks you through your tools, repos and `release.toml`, and checks that the setup can finish a release. Start here. |
| `/conductyr-guide:write-issues` | Turns an idea into issues with one behavior each, a clear "Done when" and the right blockers. Also fixes issues that keep failing their plan check. |

They draft and check without asking. They ask before they change anything in Linear or your repos, register a release or let agents start.

The setup check only reads. You can run it yourself: `python3 skills/set-up-release/scripts/preflight.py release.toml`.

To create the issues for you, Claude Code needs a Linear connection with write access. Without one, you get text ready to paste.
