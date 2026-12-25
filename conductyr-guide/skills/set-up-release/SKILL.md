---
name: set-up-release
description: Walk someone through setting up Conductyr for a repo or a release, and check that the setup will work. Covers the tools and sign-ins, whether each repo is ready, writing or fixing release.toml, the build and review commands, budgets, registering the release and turning on autostart. Use whenever someone is getting started with Conductyr, wants to add a repo, wants to write, check, validate or change a release config, sees an error or warning from `conductyr check`, or asks why Conductyr starts nothing or merges nothing after setup. Writes the config freely; asks before it registers a release or turns on building.
---

# Set up a release for Conductyr

Setup is the hardest part of using Conductyr, because a config can be valid and still not finish a release: no CI, no one to verify a fix, a key without write access. Your job is to get the person to a release they can watch, then to one that builds, finding those gaps before an agent does.

Do it in that order. A release that only watches costs nothing and shows the plan. Building spends money or usage, so it comes second, once the plan looks right.

## What needs a yes

Look around, run the checks below, and write or edit the config file freely. Ask before each of these, naming what will happen:

- `conductyr add`: registers the release. With `branch_flow = "release"` it also creates a branch on GitHub in each repo. With `autostart` on, agents begin within a minute or so.
- `conductyr install-agent`: runs the daemon in the background at every login.
- Changing a repo, such as adding a CI workflow, or changing Linear labels or statuses.
- Installing anything.

One yes covers what you named, not the steps after it.

Keys are for the person to enter. `conductyr auth linear` asks for a key, so have them run it in their own terminal, never paste one into this chat, and tell you when it's done.

## 1. See what's already there

Run the preflight script that comes with this skill. It only reads, and it checks the tools, sign-ins, Linear key and daemon together:

```sh
/usr/bin/python3 "${CLAUDE_SKILL_DIR}/scripts/preflight.py"
```

Also run `conductyr list` for releases they already have. If one has a config that works, offer to start from it, since the repos and commands will mostly carry over.

If tools are missing, sort those out first. Give one step at a time with the exact command, and rerun the script after. The install steps are at https://conductyr.com/docs/getting-started/install.

## 2. Look at each repo

Find out what you can yourself, from the clone:

- its GitHub name and main branch;
- how it's built and tested, and which commands CI runs. Agents need permission for those commands later;
- whether CI runs on pull requests. Conductyr merges only when CI is green, so **a repo with no CI never merges anything**. If there's none, offer to write a small workflow that runs the existing tests;
- whether a new teammate could build it from the README, `CLAUDE.md` or `AGENTS.md`. An agent starts from the same place. If the setup or test commands aren't written down, offer to add them;
- commands an agent should never run, such as a deploy. These go in `[guard] deny`.

## 3. Ask what's left

Ask only what you couldn't find, in one message, with a suggestion for each:

1. Which Linear project holds the issues? Use its exact name.
2. Which label marks each repo's issues? Every issue needs exactly one.
3. What's the most this release may spend, and the most for one run?
4. Should finished work collect on a release branch for a final review (the default, and the safest), or go straight to main?

For a first release, suggest two or three small issues, one agent at a time and a low cap. The site suggests a release cap of about the run cap × the number of issues × 1.5.

If you have a Linear tool, check that the project and labels exist and that its issues carry them.

## 4. Write a config that only watches

Start from `${CLAUDE_SKILL_DIR}/assets/release.toml` and fill in their answers. Save it outside the product repo, because it names paths on this Mac. `~/conductyr/<slug>.toml` is a good place unless they have one.

Two things that catch people out:

- `slug`, `name` and `branch_flow` go above the first `[section]`. Below one, they belong to that section and the file won't load.
- Unknown keys are errors. Look a key up in https://conductyr.com/docs/reference/release-config instead of guessing.

## 5. Check it

```sh
/usr/bin/python3 "${CLAUDE_SKILL_DIR}/scripts/preflight.py" ~/conductyr/payments-v2.toml
```

This runs `conductyr check`, then looks at things that command doesn't cover: that each clone matches its repo, that you can push, that CI exists in every branch flow, that the build command's plugin and permissions are right (board access included), what lounge visits may spend, that someone can verify fixes, and that the write key works.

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

   Keep the last two. `conductyr board` and `conductyr notes` are how agents leave handoffs, ideas and lessons for each other and for the person. Without them the work still gets done, but that is lost.

   Use this command rather than the one in the example config that ships with Conductyr, which leaves out `--plugin-dir` and the permissions. To let Conductyr repair a red main branch, add a `fix_command`: the same list with `/conductyr:fix {issue}`. The example's `/fix` is a placeholder.
4. **The reviewers.** Whoever verifies a fix can't have found the problem or written the fix, so `verify_command` is needed even with Codex. It's long, and has to be exact, so copy it from the example instead of retyping it. This adds it to the end of the file, which is why `[workers]` goes last:

   ```sh
   sed -n '/^verify_command = \[/,/^\]/p' "$(brew --prefix)/share/conductyr/examples/release.toml" >> ~/conductyr/payments-v2.toml
   ```

   With Codex installed and signed in, that's all. Without Codex, do the same for `check_command` and `review_command`. Fresh Claude sessions then do the reviews, and the page marks them as not independent.
5. **Guard.** Add `[guard] deny` above `[workers]` with the commands you found in step 2, such as `deny = ["fly deploy", "kubectl"]`.
6. **Lounge visits.** Tell them about this one, because it's on by default and spends a little with no issue behind it. When a release that Claude builds has `autostart` on and nothing ready to start, an agent may drop into the lounge, a chat channel on the board. A visit is capped at about $0.10, and a project's visits at about $1 in 24 hours. It counts toward the release's cap, and visits give way to real work. They need Claude Code 2.1.295 or later.

   Ask whether to keep them. To turn them off, add this above `[workers]`:

   ```toml
   [lounge]
   daily_usd = 0
   ```

Leave `autostart = false`, and run the check from step 5 again. The `check`, `review` and `verify` lines should each name a reviewer.

## 8. Start

Before the last step, tell the person in a few lines what will happen: which issues would start first (from `conductyr status`), how many at once, the most it can spend, whether lounge visits are on and their daily limit, where the work lands, and how to stop it with `conductyr stop <slug>`.

After a yes, set `autostart = true`, run the check once more, and run `conductyr add <file>`. Then watch the first issue start with `conductyr status`.

For a gentler start, set `ready_label` and put that label on one issue. Only that one runs.

Slack is optional and can come later: https://conductyr.com/docs/guides/connect-slack.

## Fixing a setup that already exists

Run the check from step 5 on its config first. `conductyr list` shows where the file is. Then:

- **Nothing starts:** `conductyr status` gives a reason for each issue. If they all say they would start, `autostart` is off.
- **Nothing merges:** usually no CI on pull requests, no reviewer, or `[merge] by = "person"`.
- **Works in a terminal, but not from the daemon:** the daemon keeps the `PATH` from when `install-agent` last ran. Offer to run it again from a terminal where `claude`, `codex` and `gh` all work.
- **Set up before 0.4.0:** the build and fix commands probably lack `Bash(conductyr board:*)` and `Bash(conductyr notes:*)`, and lounge visits are now on. Add the first, and ask about the second (step 7).

A change to the file takes effect when `conductyr add` runs again. If agents are working, say so before you change anything they rely on.

More causes are at https://conductyr.com/docs/guides/troubleshooting.
