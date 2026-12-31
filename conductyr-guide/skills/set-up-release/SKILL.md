---
name: set-up-release
description: Walk someone through setting up Conductyr for a repo or a release, and check that the setup will work. Covers the tools and sign-ins, whether each repo is ready, writing or fixing release.toml, the build and review commands, running a workflow or plugin they already have, budgets, registering the release and turning on autostart. Use whenever someone is getting started with Conductyr, wants to add a repo, wants Conductyr to run their own workflow, plugin or skill, wants to write, check, validate or change a release config, sees an error or warning from `conductyr check`, or asks why Conductyr starts nothing or merges nothing after setup. Writes the config freely; asks before it registers a release or turns on building.
---

# Set up a release for Conductyr

Setup is the hardest part of using Conductyr, because a config can be valid and still not finish a release: no CI, no one to verify a fix, a key without write access. Your job is to get the person to a release they can watch, then to one that builds, finding those gaps before an agent does.

Do it in that order. A release that only watches costs nothing and shows the plan. Building spends money or usage, so it comes second, once the plan looks right.

## What needs a yes

Look around, run the checks below, and write or edit the config file freely. Ask before each of these, naming what will happen:

- `conductyr add`: registers the release. With `branch_flow = "release"` it also creates a branch on GitHub in each repo. With `autostart` on, agents begin within a minute or so.
- `conductyr install-agent`: runs the daemon in the background at every login. Run again, it restarts the daemon.
- Changing a repo, such as adding a CI workflow, or changing Linear labels or statuses.
- Installing anything.
- For a release that runs the person's own workflow, the check in step 5, because it starts Claude Code with their plugin's servers.

One yes covers what you named, not the steps after it.

Keys are for the person to enter. `conductyr auth linear` asks for a key, so have them run it in their own terminal, never paste one into this chat, and tell you when it's done.

## 1. See what's already there

Run the preflight script that comes with this skill. It checks the tools, sign-ins, Linear key and daemon together, and changes nothing:

```sh
/usr/bin/python3 "${CLAUDE_SKILL_DIR}/scripts/preflight.py"
```

Also run `conductyr list` for releases they already have. If one has a config that works, offer to start from it, since the repos and commands will mostly carry over.

If tools are missing, sort those out first. Give one step at a time with the exact command, and rerun the script after. The install steps are at https://conductyr.com/docs/getting-started/install.

## 2. Look at each repo

Find out what you can yourself, from the clone:

- its GitHub name and main branch;
- how it's built and tested, and which commands CI runs. Agents need permission for those commands later;
- whether CI runs on pull requests. Conductyr merges only when CI is green, so **a repo with no CI never merges anything**. If there's none, offer to write a small workflow that runs the existing tests. If the workflow lists branches, a release branch needs `release/**` in that list too, or its pull requests get no CI;
- whether a new teammate could build it from the README, `CLAUDE.md` or `AGENTS.md`. An agent starts from the same place. If the setup or test commands aren't written down, offer to add them, and try them in a fresh worktree first. Watch for a setup command that would touch a database the person uses, such as one that runs migrations;
- whether a merge to main deploys anything. If it does, or you can't tell, say so, and suggest a release branch;
- commands an agent should never run, such as a deploy. These go in `[guard] deny`.

## 3. Ask what's left

Ask only what you couldn't find, in one message, with a suggestion for each:

1. Which Linear project holds the issues? One project is one release, so it needs a project of its own that can be finished. If there isn't one, suggest a name for this batch of work, such as "Payments: Refunds", not one for the whole product.
2. Which label marks each repo's issues? Every issue needs exactly one.
3. What's the most this release may spend, and the most for one run?
4. Should finished work collect on a release branch for a final review (the default, and the safest), or go straight to main?
5. Do they already have a workflow, such as a Claude Code plugin, that takes an issue to a pull request by itself? If they want to keep it, read `${CLAUDE_SKILL_DIR}/references/own-workflow.md` and follow that in place of steps 4 to 7. It needs Conductyr 0.13.0. If they don't, use the build loop that comes with Conductyr, as below.

For a first release, suggest two or three small issues, one agent at a time and a low cap. The site suggests a release cap of about the run cap × the number of issues × 1.5. With a release branch, add at least one more run per repo for the review of the whole release (step 7).

If you have a Linear tool, check that the project and labels exist and that its issues carry them. When something has to be created, settle these in the same message, because they're awkward to change later:

- **The team.** Conductyr files follow-up work in the Backlog of the issue's team. A product with steady work is better off with its own team; a one-off can share one. Moving issues to another team later changes their numbers.
- **The `needs-decision` label.** Conductyr puts it on an issue that waits for an answer, and can't if the team doesn't have it.
- **The "Ready to merge" status.** Without it, that one status change is skipped. Everything else works.

## 4. Write a config that only watches

Start from `${CLAUDE_SKILL_DIR}/assets/release.toml` and fill in their answers. Save it outside the product repo, because it names paths on this Mac. `~/conductyr/<slug>.toml` is a good place unless they have one.

Three things that catch people out:

- `slug`, `name` and `branch_flow` go above the first `[section]`. Below one, they belong to that section and the file won't load.
- `project` takes the project's exact name or its ID. With the ID, renaming the project in Linear doesn't break the release.
- There are two `project` keys. The one under `[tracker]` is the Linear project. An optional one at the top of the file groups releases on the page; without it, that's the first repo's name.
- Unknown keys are errors. Look a key up in https://conductyr.com/docs/reference/release-config instead of guessing. The example config that ships with Conductyr, `$(brew --prefix)/share/conductyr/examples/release.toml`, always matches the installed version.

## 5. Check it

```sh
/usr/bin/python3 "${CLAUDE_SKILL_DIR}/scripts/preflight.py" ~/conductyr/payments-v2.toml
```

This runs `conductyr check`, then looks at things that command doesn't cover: that each clone matches its repo, that you can push, that CI runs on pull requests into the branch in use, and into a release branch, that the build command's plugin and permissions are right (board access included), what lounge visits may spend, that someone can verify fixes, what the review of the whole release may spend, and that the write key works.

- **FIX** would stop the release. Fix the config yourself; for the rest, tell the person what to do.
- **warn** may be fine. Say in a sentence what it means for them.
- **?** couldn't be checked. Say so, and don't count it as passed.

Rerun it until nothing is left to fix. While a release only watches, "no reviewer" lines from `conductyr check` are expected.

## 6. Register it and look at the plan

After a yes, run `conductyr add <file>`. If the daemon isn't running, offer `conductyr install-agent`.

Then open http://127.0.0.1:7317 or run `conductyr status`, and go through the plan together. Each issue says whether it would start, or why it's waiting. The usual reasons are a missing repo label, a status that isn't startable, or a blocker. This is the moment to fix issues that are too big or too vague.

Many people stop here for a day, and that's a good place to stop.

## 7. Turn on building

When they want agents to start, make these changes to the same file:

1. **Write access.** They run `conductyr auth linear --write` in their own terminal. Remove `write = false`.
2. **Branch flow.** Set the one they chose in step 3. For a release branch, remove the `branch_flow` line.
3. **The build command.** Homebrew installs a build loop with Conductyr. Find it with `ls "$(brew --prefix)/share/conductyr/plugins"`, and write the full path. Put `[workers]` **last in the file**, for the reason in the next step:

   ```toml
   [workers]
   log_dirs = ["~/agent-logs/payments-v2"]
   command = [
     "claude", "-p", "/conductyr:build {issue}",
     "--plugin-dir", "/opt/homebrew/share/conductyr/plugins/conductyr",
     "--model", "sonnet",
     "--max-budget-usd", "{budget_usd}",
     "--add-dir", "{run_dir}",
     "--allowedTools", "Read Edit Write Glob Grep Bash(git:*) Bash(gh:*) Bash(npm:*) Bash(printenv:*) Bash(ls:*) Bash(sleep:*) Bash(conductyr board:*) Bash(conductyr notes:*)",
     "--output-format", "stream-json", "--verbose",
   ]
   ```

   Replace `Bash(npm:*)` with the commands this repo's checks need. Runs don't load the person's own settings, plugins or MCP servers, so anything not allowed here is refused.

   Copying `.env.example` to `.env` can be refused even when `cp` is on the list, and then the tests fail for want of settings. If a fresh worktree needs steps like that, offer to put them in one script in the repo, such as `bin/setup-worktree`, allow it with `Bash(bin/setup-worktree)`, and name it in `CLAUDE.md`.

   Keep the last two. `conductyr board` and `conductyr notes` are how agents leave handoffs, ideas and lessons for each other and for the person. A note about a file is shown to the next Claude agent that builds or fixes something in it, and an agent retires a note once it's no longer true. Without the two permissions the work still gets done, but agents write none of this down. `conductyr notes list` shows the notes, and the person can bring one back with `conductyr notes undo <id>`.

   Use this command rather than the one in the example config that ships with Conductyr, which leaves out `--plugin-dir` and the permissions. To let Conductyr repair a red main branch, add a `fix_command`: the same list with `/conductyr:fix {issue}`. The example's `/fix` is a placeholder.
4. **The reviewers.** The first check of a fix can't be run by the agent that found the problem or the one that wrote the fix, so `verify_command` is needed even with Codex. An agent that wrote a fix never checks one, in any round. It's long, and has to be exact, so copy it from the example instead of retyping it. This adds it to the end of the file, which is why `[workers]` goes last:

   ```sh
   sed -n '/^verify_command = \[/,/^\]/p' "$(brew --prefix)/share/conductyr/examples/release.toml" >> ~/conductyr/payments-v2.toml
   ```

   With Codex installed and signed in, that's all. Without Codex, do the same for `check_command` and `review_command`. Fresh Claude sessions then do the reviews, and the page marks them as not independent. Two Claude sessions on the same model count as one agent, so keep the models the example uses: Haiku reviews, Opus verifies, and Sonnet builds. If all of them ran on two models, no one could be left to check a fix.

   Tell them what holds a merge, since it isn't every finding. In an issue's first review, any high or medium finding in scope does. From the second review on, another agent reads each blocking finding, and it holds only if it would do serious harm (lost data, a security hole, a wrong action that's hard to undo, or something broken for everyone) or breaks a "Done when" line in ordinary use. The rest are filed in the Backlog. Nothing needs setting up for this. It uses Codex or the `verify_command` above.

   If many issues are small, offer `[reviews] small_label = "small"`, above `[workers]`. An issue with that label gets one review and at most one round of fixes, and nobody rereads the whole change after the fix. It's cheaper and less careful, so it's their choice, and off unless they name a label.
5. **Guard.** Trying a denied command stops the whole release until a person resumes it, so list only what must never run. For anything else, leaving it out of `--allowedTools` is enough. Add `[guard] deny` above `[workers]` with the commands you found in step 2, such as `deny = ["fly deploy", "kubectl"]`. Some things are refused without being listed, such as merging, or opening a pull request against any branch but the release's own. A few slips, such as a mistyped branch name or a shortened flag like `--al`, refuse only that command.
6. **Lounge visits.** Tell them about this one, because it's on by default and spends a little with no issue behind it. When a release that Claude builds has `autostart` on and nothing ready to start, an agent may drop into the lounge, a chat channel on the board. A visit is capped at about $0.10, and a project's visits at about $1 per calendar day, half of it open from midnight and the rest released through the day. Several agents can visit at once if there are free slots. It counts toward the release's cap, and visits give way to real work. They need Claude Code 2.1.295 or later.

   Ask whether to keep them. To turn them off, add this above `[workers]`:

   ```toml
   [lounge]
   daily_usd = 0
   ```
7. **The review of the whole release.** With a release branch, this comes at the end, and there's nothing to add. Once every issue is merged and `autostart` is on, a reviewer reads the release branch against main, once per repo. Three things to tell them:

   - It costs up to one run per repo, plus a short second read of what it found. It won't start if less than one run's cap is left in the budget.
   - A serious problem becomes a new issue in the first startable status, so agents build it. Anything else goes to the Backlog. Filing needs Linear write access, so `write = false` can't stay.
   - The release pull request stays a draft until the review is settled and those issues are merged. Merging it is always the person's call.

   The `trunk` and `integration` flows don't have this review.

Leave `autostart = false`, and run the check from step 5 again. The `check`, `review` and `verify` lines should each name a reviewer.

## 8. Start

Before the last step, tell the person in a few lines what will happen: which issues would start first (from `conductyr status`), how many at once, the most it can spend, whether lounge visits are on and their daily limit, where the work lands, with a release branch that a review of the whole release comes last, and how to stop it with `conductyr stop <slug> --reason "<why>"` (it needs a reason) and start it again with `conductyr resume <slug>`.

After a yes, set `autostart = true`, run the check once more, and run `conductyr add <file>`. Then watch the first issue start with `conductyr status`.

For a gentler start, move only one issue to a startable status. Or set `ready_label` and put that label on one issue. Only that one runs.

When the first issue lands, look through its log in `log_dirs` for refused commands before you start the rest. An agent often works around a missing permission, for instance by leaving the tests to CI, so a merged issue doesn't prove the setup is right.

Slack is optional and can come later: https://conductyr.com/docs/guides/connect-slack.

## Fixing a setup that already exists

Run the check from step 5 on its config first. `conductyr list` shows where the file is. Then:

- **Nothing starts:** `conductyr status` gives a reason for each issue. If they all say they would start, `autostart` is off.
- **Nothing merges:** usually no CI on pull requests, no reviewer, or `[merge] by = "person"`.
- **The release pull request stays a draft:** the Now page says why. Usually an issue isn't proven merged, or the whole-release review found something serious that's still being built. For finished work that never had a pull request, the person can run `conductyr release-review <slug> --no-merge <issue>`. To ask for another review, `conductyr release-review <slug>`, which costs another run, so ask first.
- **Needs you says a run could not start:** Conductyr tried three times and failed for the same reason, which is on the card. Fix that; it tries again by itself.
- **An agent's pull request is refused for its base branch:** from 0.8.0, a run by Claude has to name the release's own branch. Conductyr's build and fix commands do. If the repo has its own, they need `gh pr create --base` with the value of `CONDUCTYR_BASE_BRANCH`. Only that command is refused, so the release carries on.
- **It was fine, and now every run fails at once:** the Claude Code login may have ended, which `conductyr check` doesn't notice. The script in step 1 does.
- **Works in a terminal, but not from the daemon:** the daemon keeps the `PATH` from when `install-agent` last ran. Offer to run it again from a terminal where `claude`, `codex` and `gh` all work.
- **The release needs another name:** do it before anything is built, since `slug` also names the release branch. Change `slug` and `name`, then, after a yes, run `conductyr remove <old slug>` and `conductyr add <file>`. The old one stays in `conductyr list` as removed.
- **Set up before 0.4.0:** the build and fix commands probably lack `Bash(conductyr board:*)` and `Bash(conductyr notes:*)`, and lounge visits are now on. Add the first, and ask about the second (step 7).
- **Set up before 0.5.0:** the config still works. What's new is the review of the whole release and its cost (step 7), so check that the cap has room for it, and that `write = false` is gone.
- **Set up before 0.7.0 or 0.8.0:** nothing in the config has to change, as long as the build and fix commands allow `Bash(conductyr notes:*)`.
- **Set up before 0.13.0:** nothing in the config has to change. The rules for `git push` are stricter, so if the repo has its own build command or scripts, look for shortened flags and `--branches`.
- **Upgrading:** newer versions record things that older ones can't read, so a backup is the only way back. The steps, backup included, are at https://conductyr.com/docs/getting-started/upgrade. `brew upgrade conductyr` doesn't restart the daemon. Run `conductyr install-agent` after it, when no agents are working. From 0.6.0, `conductyr status` and the page say when a new version is out. That is one anonymous lookup on GitHub a day, and `check_for_updates = false` in `~/Library/Application Support/Conductyr/settings.toml` turns it off.

A change to the file takes effect when `conductyr add` runs again. If agents are working, say so before you change anything they rely on.

More causes are at https://conductyr.com/docs/guides/troubleshooting.
