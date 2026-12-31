---
name: write-issues
description: Turn an idea, spec, bug or rough list into issues that Conductyr's agents can plan, build and merge without stopping, and fix existing issues that are too big or too vague. Use whenever someone who uses Conductyr wants to write, split, scope, review or tidy up issues or tickets, plan what goes in a release, or asks why an issue keeps failing its plan check or was called too big, even if they don't say "skill" or name Conductyr's rules. Drafts freely; asks before it creates or changes anything in Linear.
---

# Write issues for Conductyr

Conductyr gives each issue to an agent that works alone. Before any code is written, a second agent checks the plan against the issue, and later reviews hold the change to the issue's "Done when" list. So the issue is both the instructions and the bar. Most stalls start there: an issue that does several things, or a "Done when" line that promises more than anyone meant.

Your job is to turn what the person has into a short list of issues that each pass on their own.

## What you may do without asking

Read the code, read the release's settings, and draft as much as you like.

Ask first, every time, before you create or change anything in the tracker. In a release that starts work by itself, an issue in a startable status starts an agent within a minute or so, and that spends the person's money or usage.

Don't run `conductyr add`, `run`, `resume`, `clear` or `answer`, and don't edit a release config. Those start work or change a release, and this skill only writes issues. When one is the next step, tell the person which.

## 1. Learn the setup

Look before you ask. Skip whatever isn't there; none of it is needed to write a good draft.

- **The code.** Find the parts the idea touches, how they're tested, and what the repo's README, `CLAUDE.md` or `AGENTS.md` asks for.
- **The release.** `conductyr list`, run as a command of its own, shows each registered release and the path of its config. If several could fit, ask which. From the config, read:
  - each `[[repos]]` `label`: an issue needs exactly one of these, or it never starts;
  - `[mapping]`: `startable_statuses` (default `Todo`), `ready_label` (default none) and `skip_labels` (default `blocked`, `needs-spec`);
  - `[gates] skip_plan_check_labels` (default `docs`, `dependencies`);
  - `[reviews] small_label` (default none) and `[mapping] tracking_labels` (default none);
  - `[workflow] owner`. If it's `external`, the person's own workflow builds the issues. There's no plan check, and that workflow may want its own labels or headings, so read its instructions too. The rest of this skill still holds, because Conductyr reviews the result against "Done when" unless the config says `check = false`;
  - `[schedule] autostart` (default off).
- **The issues already there**, if you have a Linear tool: what's open in the project, so you don't write a duplicate and can link to work this depends on.

If the `conductyr` command isn't installed or no release exists yet, use the defaults above, say so in one line, and carry on. Installing is covered at https://conductyr.com/docs/getting-started/install.

## 2. Settle what only the person can decide

An agent that meets a real product choice stops and asks, and the issue waits until someone answers. Every choice you settle now is a stop you save.

Look for choices with more than one reasonable answer that would change what gets built: what a user sees, what happens to existing data, a new dependency, a breaking change, anything that can't be undone. Ask about those together, at most three or four, each with the answer you'd recommend. Work out the rest from the code, and list it as an assumption.

Put the answers in the issue descriptions. The agent is given the title and description, so a decision left in a comment or in this chat may never reach it.

## 3. Split into one behavior each

An issue should do one thing that someone could see, or a test could check, on its own. Try to say it in one sentence. If the sentence needs an "and" between two results, it's probably two issues.

Split when:

- parts could merge separately and each still make sense;
- the "Done when" list covers different features, screens or commands;
- it needs changes in two repos (one issue builds in one repo);
- it mixes groundwork, such as a migration or a refactor, with the feature that uses it;
- you'd estimate it at 5 points or more, or it reaches into more than three areas of the code;
- its plan wouldn't fit in about a page. Conductyr limits plan length and asks a person to split what doesn't fit.

Don't split so far that a piece can't be tested or leaves the app broken when it merges. Each one lands by itself, with green CI. A change and its tests belong together.

Keep to what the person asked for. If you find something else worth doing, list it at the end as a separate idea. Extra work inside an issue makes it slower to plan and harder to pass.

## 4. Write each issue

Use this shape. The `## Done when` heading followed by a list matters, because that's how Conductyr finds the lines its reviews hold the change to.

```markdown
Title: Refund a single order line from the order page

<What changes and why, in a sentence or two.>

## Done when

- <A result a reviewer can confirm by looking or by running a test.>
- <Another.>

## Where

- <Files, modules or screens, if you know them.>

## Decided

- <Choices already made, so the agent doesn't have to ask.>

## Out of scope

- <What a keen agent might add, and shouldn't.>
```

Leave out "Where" or "Decided" when there's nothing to put in them, but always say what changes and why.

The agent sees only this page, so write it to stand alone. State a decision as a fact, without "answer to question 2" or "as discussed". Refer to another issue by its title in a draft, and by its key once it has one.

### Done when

Write two to five lines. Each is a result, not a task: "A refund over the amount paid is refused with a message", not "Add validation".

Then read each line the way a strict checker will, because the plan is rejected if it misses one:

- **Words like "every", "all", "any" and "never" are taken literally.** If you mean two screens, name the two screens. If you do mean every one, find them in the code first and list them.
- **Is there another way in?** The same thing can often be done from a page, an API, a command and a background job. Say which ones the issue covers, and put the others out of scope.
- **What about the awkward cases?** Empty, failed, repeated, already done, over the limit. Name the one or two that matter and what should happen. Leave out unlikely ones, since every line you add has to be planned, built and reviewed.
- **Can it be confirmed from this repo?** "Checkout feels faster" can't. "The order page makes at most three queries" can. An agent can't check anything that needs a person, production or a key it doesn't have.

### Where

Check that every path you name exists, or say that it's new. Conductyr also reads the paths, labels and estimate to pick a model, so a path mentioned only in passing can move an issue to a stronger, more expensive one. Name the files the change is about.

### Labels

- Exactly one repo label from the config.
- The `ready_label`, if the release has one, only on issues the person has said may start.
- `docs` or `dependencies` only when that's all the issue does. By default those skip the plan check.
- The `small_label`, if the release has one, only when the person agrees. The issue then gets one review and at most one round of fixes, and nobody rereads the whole change afterwards. It suits a change of well under 200 lines where a miss would be cheap.
- Never a tracking label on real work. Conductyr leaves those issues out of the release.
- Never a skip label, unless the person wants the issue held.

## 5. Put them in order

For each pair of issues, ask whether the second needs the first's code, or changes the same lines. If so, mark the second as **blocked by** the first in Linear. It then waits until the first is done, and starts from code that includes it.

Conflict groups in the release config are lighter: they only stop two issues from running at the same moment. They suit things like a shared test database. When two issues edit the same code, use a blocker.

Don't chain issues that have nothing to do with each other, since that only makes the release slower. Check that there are no loops.

If this is a whole release, offer one last issue that says how you'll know the release works, blocked by all the others. When a person has to run that check, keep it out of the startable statuses so no agent picks it up.

## 6. Check your own draft

Read each issue as the agent that gets only that page:

1. Could you plan it without asking anyone anything?
2. Is it one behavior?
3. Could someone who wasn't here say yes or no to each "Done when" line?
4. Does it depend on code that isn't merged, without a blocker?

Fix what fails before you show it.

## 7. Show it, then ask

Start with the list, so the person can judge the split before reading any detail:

| # | Issue | Repo label | Blocked by |
| --- | --- | --- | --- |
| 1 | Record refunds against an order line | api | |
| 2 | Refund a single order line from the order page | web | 1 |

Then give the issues in full, each in its own code block so it's clear where one ends and the next begins, followed by your assumptions, any questions still open, and the ideas you left out.

End with one question that names what would happen: how many issues, in which project, and in which status. Create them in a status that isn't in `startable_statuses`, normally **Backlog**, and set it explicitly, since a team's default status may be a startable one. If the person has already seen the full list and said to create it, that's the yes; don't ask again.

After a yes:

1. Create the issues with the project, label, status and estimate you showed.
2. Add the blockers, and put real keys where a description names another issue. Do this before anything becomes startable, so nothing starts ahead of its blocker.
3. Read them back, and report the links and anything that didn't save.

Moving issues to a startable status is a separate decision, because it can start paid work. Say whether `autostart` is on, and let the person move them or tell you to.

If the release runs the person's own workflow and has already started, new issues left in Backlog are "left for later": the release can finish without them. Moving one to a startable status makes it part of the release for good.

With no Linear tool, the blocks are ready to paste. Put the title, labels and blockers above each one, and offer to save them all to a file.

## Fixing issues that already exist

When an issue keeps failing its plan check or was called too big, read its description and the reasons it was rejected, on the Conductyr page or in the issue's comments.

- **Different complaints each round** usually mean it's too big. Split it: keep the first piece in the original issue so its history stays with it, and move the rest to new issues.
- **The same complaint each round** usually means a line is unclear, or asks for more than was meant. Rewrite that line.

Edit the description itself instead of adding a comment. When new work comes up on an issue that's already under way, write a new issue; adding to one in progress moves the bar after the plan was made.

Show the old and new text, and ask before you change it. If an agent is working on the issue now (`conductyr status` shows this), say so, because a run may not see the edit until its next start.

## An example

**The idea:** "Let support refund part of an order."

**Too big:** one issue, "Partial refunds", done when "support can refund any part of an order, customers are emailed, and reports are right". That's three results, "any part" could mean lines, quantities or amounts, and "right" can't be checked.

**Better:** ask whether a refund is by line or by amount (suggest by line), then write:

1. **Record refunds against an order line** (`api`)
   - `POST /orders/{id}/refunds` with a line and quantity records a refund and returns it.
   - A quantity above what's left to refund is refused with a 422, and nothing is recorded.
   - Sending the same request twice with one idempotency key records one refund.
   - Out of scope: emails, reports, refunding by amount.
2. **Refund a single order line from the order page** (`web`, blocked by 1)
   - A support user can pick a line and quantity, confirm, and see the line marked refunded.
   - If the refund is refused, the page shows the reason and the line is unchanged.
   - Out of scope: refunding several lines at once.
3. **Email the customer when a line is refunded** (`api`, blocked by 1)
   - One email is sent per recorded refund, naming the item and the amount.
   - Out of scope: changing other order emails.

Reports go back to the person as a question: which report, and what's wrong in it today?
