# Set up a release that runs the person's own workflow

From Conductyr 0.13.0, a release can run a workflow someone already has, such as a Claude Code plugin that claims an issue, makes its branch, builds, updates Linear and opens a pull request. Conductyr starts it for each ready issue, reviews the pull request itself and merges it when CI is green.

This replaces steps 4 to 7 of the main skill. Steps 1 to 3 still apply, and so does what needs a yes. The full guide is https://conductyr.com/docs/guides/run-your-own-workflow.

## 1. See if the workflow fits

Read the plugin or skill before you write any config. For each line, find where the workflow does it:

- It takes the issue key as an argument.
- It can start in a clean checkout of the release branch with no branch checked out.
- It opens **one** pull request into the branch named in `$CONDUCTYR_BASE_BRANCH`, with the issue key in the title or the branch name. Without the key, Conductyr can't find it.
- It marks the pull request ready. A draft doesn't count.
- It ends with exit code 0 and **doesn't merge**. An agent that tries to merge stops the whole release. Many workflows end by merging, so look for an option that stops before that.
- It doesn't stop to ask someone. Nobody is there, and Conductyr can't pass an answer back.
- When the issue already has a pull request, it reads the comments. That's how it gets Conductyr's findings.

Name what doesn't fit, and suggest the smallest change. An option in the command is better than an edit to the plugin. If the workflow should keep only its build step and leave the branch, plan check and fixes to Conductyr, it needs the other route: https://conductyr.com/docs/guides/use-your-own-build-loop.

## 2. Find what the config needs

Get these from the workflow's own files and scripts, not from memory:

- **Every branch it pushes**, claim branches included. `push` lists them, and `*` also matches `/`. Keep the patterns narrow. One that matches the main or release branch is refused.
- **Every tool it uses.** `--allowedTools` has to cover them all. A plugin's own MCP tools are named `mcp__plugin_<plugin>_<server>`.
- **What it does after a merge**, such as closing the issue. That can go in `after_merge`, which runs once for each merged issue. It may delete that issue's own finished branches and push nothing else.
- **Issues it keeps only to track progress.** Put their label in `tracking_labels`, or the release waits for them.

Then start from `${CLAUDE_SKILL_DIR}/assets/own-workflow.toml`. If Codex isn't installed, copy `review_command` from the example config that ships with Conductyr, because Conductyr's review needs someone to run it:

```sh
sed -n '/^review_command = \[/,/^\]/p' "$(brew --prefix)/share/conductyr/examples/release.toml" >> ~/conductyr/payments-v2.toml
```

`[workers]` has to be last in the file for that to work. `check_command`, `verify_command`, `[gates] required` and model routing aren't used here: the command picks the model.

## 3. Check it

Tell the person first that this check starts Claude Code with their plugin's servers and start hooks, in a throwaway copy that can't push. It doesn't run the workflow, and normally stops before any model is called.

```sh
/usr/bin/python3 "${CLAUDE_SKILL_DIR}/scripts/preflight.py" ~/conductyr/payments-v2.toml
```

It can take a minute or more for each repo. Common results:

- **A server needs a sign-in.** The person runs the command it prints in their own terminal, types `/mcp`, chooses the server and signs in. Once is enough, on the Mac that runs Conductyr. Conductyr needs its own Linear read key too, but no write key.
- **A server failed to start.** The reason is below it. If it works here and fails in a run, the daemon has a different `PATH`, so give the program's full path.
- **Claude Code doesn't know the command.** Check the plugin's folder and the command's name.
- **Claude Code isn't signed in.** `conductyr check` doesn't notice this; the script does.

## 4. Try one issue

Pick a small issue with a clear "Done when". Say what will happen: adding the release creates its branch on GitHub, and the run may spend up to the run cap, plus a review. After a yes, with `autostart` still off:

```sh
conductyr add ~/conductyr/payments-v2.toml
conductyr run PAY-12
```

The issue has to be in a startable status. With `autostart` off, that starts the workflow and nothing after it. Once its pull request is ready, `conductyr review PAY-12` starts Conductyr's review, and that costs money too, so include it in what you ask.

To see the whole loop, with the review, a second start after findings, and `after_merge`, `autostart` has to be on. The safe way is to leave only that one issue in a startable status, then set `autostart = true` and run `conductyr add` again. Idle agents may then visit the lounge, unless that's turned off.

When it's done, check the pull request, what the review said, and the run's log for refused commands. Three things to look for:

- a push refused because the agent wrote `git checkout -b x && git push` on one line. The push has to be a command of its own;
- a tool that installs git hooks during the run, such as `git lfs install`, which fails;
- a cost far from what they expected. Set the run cap from this.

Then offer to start the rest, as in step 8 of the main skill.

## Tell the person

- **Who checks what.** Conductyr reviews the whole pull request once. If it finds a problem, it comments and starts the workflow one more time. If that doesn't settle it, it asks them. With `check = false`, green CI is all it takes.
- **Branch protection stays on.** Conductyr checks the agent's pushes and ordinary pushes from the workflow's scripts. It can't see one that skips git's hooks or goes through GitHub's API.
- **New issues wait.** Issues the workflow files during the release are listed under "Left for later". Moving one to a startable status adds it.
- **Conductyr writes nothing to Linear.** That includes what the review of the whole release finds, so they have to read it on the page.
- **The release pull request is still theirs to merge.**
