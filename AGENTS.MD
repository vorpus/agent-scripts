# Agent Instructions

Shared hard rules for Codex/Claude-style agents. Add rules below over time.

## Skills

New skills belong in `~/projects/agent-scripts/skills/<name>/SKILL.md`, committed to
that repo. Never write skills to `~/.claude/skills` or `~/.agents/skills` as loose
files — `~/.claude/skills` is a symlink into the repo, so anything written there
lands in git untracked or clobbers real work.

Front matter is required; keep `description` short, quoted, and generic (it is
routing text, not documentation):

```yaml
---
name: skill-name
description: "Short generic trigger phrase."
---
```

Third-party installers that offer to "install a skill" are writing into that
symlinked repo. Check where they write before running them, especially if they
`rmtree` a target directory on reinstall.

Commit and push skill changes in the same session you make them — don't leave
them staged or local. The repo is the canonical copy and is **public**, so check
for credentials before pushing.

## Dashboard changes

Changes to the beemo-dashboard (anything under `~/homelab/beemo-dashboard`)
should always be committed and pushed up to `main` in the same session — don't
leave them local or on a branch. SSH pushes fail in this environment; push over
HTTPS using the `gh` token (`git -c credential.helper='!gh auth git-credential'
push …`) or land the branch with `gh pr merge`.

## Compute and waiting

Every turn sends the whole conversation again, and all agents share one machine.

- **Wait once.** Start anything that takes longer than about a minute in the
  background and end the turn or do other work; its end wakes you. Where nothing
  wakes you, use one blocking command (`until <done>; do sleep 5; done; tail -5 <log>`),
  never a row of short `sleep`, `tail` or `pgrep` turns. Make it stop on failure
  too, not only on success.
- **Ask for things together.** Put reads, searches and checks that don't depend on
  each other into one turn.
- **One memory-hungry job at a time on the machine**: training, a local speech,
  music or language model, a simulator, a large build. Check free memory and swap
  first (macOS: `sysctl vm.swapusage`). Prefer a GPU machine if there is one. If
  the job starts to swap, stop it instead of letting it slow everybody down.
- **Test what you touched while working**, and run the full suite once before
  merging. If a test fails only on its time limit, look at the load
  before running everything again.
- **Browser checks of 3D or canvas pages draw on the GPU**: never pass
  `--use-angle=swiftshader` or `--disable-gpu` on a machine that has one. Wait for
  a ready signal, not a fixed time, and close the browser in a `finally`.
- **Give a new parcel of work to a fresh helper** rather than to one with a long
  history, and run at most two helpers that build or test at the same time.
