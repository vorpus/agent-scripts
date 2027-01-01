# Agent Instructions

Shared hard rules for Codex/Claude-style agents. Add rules below over time.

## Scope and review

- Interpret shorthand such as “final” or “ready” using the last request, the work under review and the problem the user is trying to solve. Name the exact deliverable and stage when replying or delegating. Keep the change local unless the user clearly extends it. Preserve existing approvals and holds. Ask only if materially different interpretations still fit.
- For review, finish the requested text or excerpt and give it a stable, versioned copy. Keep subsequent edits separate. A request for a final draft does not authorize downstream production, publication or deployment. Pass this scope and the pending decision to workers, including nested workers, without giving blind reviewers editorial hints.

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

## Agent defaults

Codex is out of quota until it resets on 2027-01-04 at 6:33 PM ET. Until then, use Claude Opus 5.6 with medium effort for every agent and nested worker (`--agent claude --model claude-opus-5-6 --effort medium`) and start nothing on Codex. After the reset, the Codex rule below applies again.

Use Codex with GPT-6.3 Astra, medium reasoning and standard service (Fast off) for every agent,
including directors and nested workers. This supersedes older project rules
that select Fable or vary the model by task. Preserve dedicated media models.
For Orca workers use `--agent codex --model gpt-6.3-astra --effort medium`
and leave the priority tier unset. Verify medium reasoning and Fast off at launch.
Pass the host's process safety rules to every worker.

## Working for the owner

- **Finish:** when a requested change works, commit your own files and push to the default branch without asking, unless the
  owner or the project says otherwise. Push over HTTPS with the `gh` token, as above; SSH fails for every repo.
- **Report plainly,** for someone who hasn't seen the code or your notes. Say what happened and what it means before any numbers.
  Don't use internal names (run ids, model versions, file names, metrics, experiment names) unless you say in the same sentence
  what they are, and leave out those that change nothing for the owner.
- **Learn from feedback:** if the owner has to correct, question or repeat something, treat it as a miss. Fix it, find the step that
  let it through, and put the smallest rule or check there. Fix or remove the instruction behind it before adding one, apply it to other work
  under way, and tell the owner what changed. A flat approval isn't feedback. If the owner is mistaken, show them the evidence
  and correct them instead of adding a rule.
- **Check before you claim:** look at records before saying how long something takes, that it can't be done, or why it failed.
  Say what you measured and what you're guessing. With no evidence, say you don't know yet.
- **Commands for the owner** must work from any folder: use absolute paths. Run the exact line from another folder first.
- **Don't add limits** they didn't ask for, such as stop times or caps. Check a long job's scripts for built-in ones, turn those
  off, and say so.
- **Before saying something isn't deployed, set up or stored,** look beyond the repo: list the projects in the hosting
  command-line tools on this Mac (they are logged in) and check the external drive. Name any place you couldn't check.

## This Mac

- Run heavy work (voices, speech recognition, video generation, rendering, large encodes, local models) on the Linux machine, not
  on this Mac, which the owner is using. If that machine is off or busy, wait and say so; don't fall back to the Mac.
- The internal disk is nearly full, and `/tmp` is on it. Put anything large, temporary or not, under `/Volumes/offload`.
- The system `python3` has no packages. Use `uv run --with numpy --with pillow python …`, naming what the script imports.
