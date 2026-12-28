---
name: orchestrator
description: "Launch worker sessions."
---

# Orchestrator

Use Codex with GPT-6.3 Astra, medium reasoning and standard service (Fast off). For a supervised
worker use Orca worker-start with the shared agent flags and process safeguards.
For a new standalone session the helper opens the registered worktree in Orca.
Check it with `orca agent list`. If the project is unregistered, report that
instead of silently changing providers. Never attach to a running tmux session.

## Legacy Claude Remote Control (only on explicit request)

The following instructions apply only when the owner explicitly requests Claude
Remote Control and supplies a Claude model. Pass that model as argument 3.

The orchestrator is a long-lived session in `~/projects` that does no project work
itself. It spawns **detached** Claude sessions for individual repos, keeps track of
them, and retires them cleanly. The workers are driven from the phone over Remote
Control; the orchestrator is the terminal that starts and stops them.

The one hard rule: **never `tmux attach`.** Attaching pulls the worker into this
terminal and the orchestrator stops being an orchestrator. Look at sessions with
`tmux capture-pane`, never by attaching.

## Becoming the orchestrator

After a reboot, start a session in `~/projects` and invoke this skill. Two steps:

1. Get a session named `orchestrator`, so workers and `/resume` can address it.
   First check whether this session is inside tmux: `echo "$TMUX_PANE"`.

   - **Empty (not in tmux) — the usual case.** Do **not** try to rename via
     `tmux send-keys`: with no pane of its own, `tmux display-message` falls
     through to whatever session the tmux server has, and the keystrokes land
     in a *worker* (this has renamed a live worker to `orchestrator`). Spawn
     a detached orchestrator instead, then hand it the skill:

     ```bash
     skills/orchestrator/scripts/spawn.sh orchestrator ~/projects
     tmux send-keys -t orchestrator:0.0 "/orchestrator you were spawned with --name orchestrator; skip the rename step and take inventory"
     # then, as a separate call:
     tmux send-keys -t orchestrator:0.0 Enter
     ```

     Give the user its remote link; this session is done and can be closed.

   - **Set (in tmux).** If `fleet.sh` already shows this session named
     `orchestrator` (e.g. it was spawned that way), skip this. Otherwise rename
     by typing into *this exact pane* — target `$TMUX_PANE`, never a name
     resolved by `display-message`:

     ```bash
     tmux send-keys -t "$TMUX_PANE" "/rename orchestrator"
     # then, as a separate call:
     tmux send-keys -t "$TMUX_PANE" Enter
     ```

     Then turn on Remote Control the same way, so the orchestrator itself can
     be driven from the phone. Skip it if `fleet.sh` already shows a `remote`
     link for `orchestrator`:

     ```bash
     tmux send-keys -t "$TMUX_PANE" "/remote-control orchestrator"
     # then, as a separate call:
     tmux send-keys -t "$TMUX_PANE" Enter
     ```

     Both commands are queued as input and run when the current turn ends.
     Check with `fleet.sh` on the next turn, and give the user the link.

2. Take inventory with `fleet.sh` and report what survived the reboot (usually
   nothing — tmux sessions do not persist across restarts). Give the user the
   orchestrator's own Remote Control link along with the workers'.

## Usage

```bash
skills/orchestrator/scripts/spawn.sh  <name> <repo> [model] [effort] [resume-id]
skills/orchestrator/scripts/fleet.sh  [name ...]
skills/orchestrator/scripts/retire.sh <name> [name ...]
```

- **spawn** — launch a worker. `model` is required for Claude, `effort` defaults to `medium`.
  The tmux session name, the addressable session name, and the Remote Control
  name are all `<name>`. Prints the `claude.ai/code/...` link to hand the user.
- **resume** — bring back a dead worker with its conversation: pass its
  session id as the 5th argument to `spawn.sh`. The id is the `.jsonl` filename
  under `~/.claude/projects/<cwd with / turned into ->/`; the old name is in
  that file's `custom-title` records. A resumed worker keeps its old Remote
  Control link.
- **fleet** — one block per session: liveness, registry name, model/effort, cwd,
  Remote Control link, and any **unsent draft**. Run this before answering "what
  is running?" — never answer from memory, sessions die on their own.
- **retire** — the safe kill. Saves the full scrollback to
  `~/.claude/retired/<timestamp>/<name>.txt`, prints the unsent draft and any
  uncommitted files in the worker's cwd, then kills. Report both to the user.

Equivalent spawn one-liner, if the script is unavailable:

```bash
tmux new-session -d -s <name> -c <abs-repo> \
  "claude --model <requested-model> --effort medium --name <name> --remote-control <name>"
```

## Notes

Things that are not guessable and cost real work to learn:

- **`--name` is required for an addressable session.** Without it the peer name is
  *derived* from the repo (`all-roads-lead-home-2d`) no matter what
  `--remote-control` is given. Verify with `fleet.sh`: it flags `derived` names.
- **Always pass `--effort`.** Omitted, a worker inherits the user's default (often
  `xhigh`), which is rarely what was asked for.
- **Capture before you kill.** A session almost always has a draft the human typed
  and never submitted; killing loses it silently. `retire.sh` surfaces it. In
  practice this has caught one on nearly every session retired.
- **The input caret is `❯` + U+00A0**, a NO-BREAK SPACE. `grep '^❯ '` with an ASCII
  space never matches. `draft.py` handles it; don't rewrite it as grep.
- **A new/untrusted directory blocks on a trust prompt** and never registers or
  starts work. Do not guess at the prompt — a wrong keystroke exits the session.
  Trust the directory once by running `claude` in it interactively, then spawn.
- **Workers die on their own** — auth expiry, updates, crashes. When one dies its
  tmux session and registry file both vanish, so there is no error to find: `tmux
  ls` is the liveness check. Its files on disk survive, so check `git status` in
  its cwd and rescue uncommitted work.
- **One repo, one worker.** Several sessions sharing a working tree do collide —
  two have raced on a version bump and pushed past each other. Give them
  non-overlapping scopes, or a `git worktree` each.
- The session registry is `~/.claude/sessions/<pid>.json`: `name`, `nameSource`,
  `status`, `cwd`, `tmux`, `bridgeSessionId`. Keyed by pid, so finding a session
  by name means scanning the directory — that is what the scripts do.
- macOS ships **bash 3.2**: no `mapfile`, no associative arrays.
