#!/bin/sh
# SessionStart hook: settings for every shell command Claude Code runs in this session.
[ -n "$CLAUDE_ENV_FILE" ] || exit 0
bin="$(cd "$(dirname "$0")/../bin" && pwd)"
cat >> "$CLAUDE_ENV_FILE" <<EOF
# Like bash: a pattern that matches nothing is passed on as typed. By default zsh aborts the command, so
# \`grep --include=*.ts\` searches nothing and the gap is easy to miss.
[ -n "\$ZSH_VERSION" ] && setopt no_nomatch
# macOS has no \`timeout\`. A real one, if installed, still comes first.
case ":\$PATH:" in *":$bin:"*) ;; *) export PATH="\$PATH:$bin" ;; esac
EOF
