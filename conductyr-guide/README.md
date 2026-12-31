# Conductyr guide

Skills that help you decide what a release is for, get work ready for [Conductyr](https://conductyr.com), get it moving again when it stops, and decide when it's ready to merge.

```
/plugin install conductyr-guide --marketplace builtbyberry/conductyr-claude-plugin
```

| Skill | What it does |
| --- | --- |
| `/conductyr-guide:set-up-release` | Walks you through your tools, repos and `release.toml`, and checks that the setup can finish a release, with Conductyr's build loop or a workflow you already have. Start here. |
| `/conductyr-guide:release-brief` | Writes down who a release is for, why, and what must be true at the end, then checks that every issue serves a goal and every goal has an issue. |
| `/conductyr-guide:write-issues` | Turns an idea into issues with one behavior each, a clear "Done when" and the right blockers. Also fixes issues that keep failing their plan check. |
| `/conductyr-guide:unblock-release` | Finds out why a release or an issue has stopped, explains it in plain words, and suggests the fix. |
| `/conductyr-guide:review-release` | Weighs what the release review found, tries what no agent could, and tells you whether to merge. |

They draft and check without asking. They ask before they change anything in Linear or your repos, register or restart a release, answer a question, let agents start or merge anything.

The scripts change nothing. For a release that runs your own workflow, the setup check also starts Claude Code with your plugin's servers, in a throwaway copy that can't push. You can run them yourself: `python3 skills/set-up-release/scripts/preflight.py release.toml` checks a setup, `python3 skills/unblock-release/scripts/stuck.py` shows what's holding things up, and `python3 skills/review-release/scripts/release.py` shows what's left before you merge a release.

To create the issues for you, Claude Code needs a Linear connection with write access. Without one, you get text ready to paste.
