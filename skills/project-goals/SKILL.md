---
name: project-goals
description: "Define, update or check how a project measures success, overall and for each part. Use when planning or prioritizing project work, or when asked whether a project is working."
---

# Project Goals

Goals say what success looks like and how to tell. They belong to the project, so
keep them in the project.

## Find them

Use the project's existing goals, wherever they live. Create `docs/goals.md` only
if there are none and the owner asked for them.

## Write them

Start with the outcome the owner wants, in their words. Then list only the parts
of the project that can succeed or fail on their own.

```markdown
# Goal: <what is different for whom>
Measure: <number or observable result, and the command or place to read it>
Now: <measured value and date, or "not measured">
Target: <the owner's target, or "not set">
Must not get worse: <what we refuse to trade away>

## <Part>
Helps the goal by: <one line>
Measure / Now / Target: <as above>
```

- Read each measure once before saving it. If you can't, write "not measured" and
  what's missing. Never estimate a baseline and present it as measured.
- Targets and deadlines come from the owner. Suggest one if useful, marked as
  proposed.
- Ask how each number could improve while the project gets worse. Put that under
  "Must not get worse".
- Measure the result. Counts of commits, drafts or tasks only show activity.

## Use them

- Before starting work, name the goal it moves and how you'll see that. If it
  moves none, say so and still do what the owner asked.
- Between options, prefer the one that moves the measure furthest from its target.
- When asked how it's going, take fresh readings and compare them with the last
  ones. Say which are old or missing.
- If a part hits its target and the overall goal doesn't move, question the link.
