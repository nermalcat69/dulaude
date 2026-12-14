![dulaude moving a session to the next account](docs/terminal.png)

# dulaude

Use more than one Claude account. When one hits its limit, your session continues on the next.

[Watch the demo](docs/demo.mp4)

## Install

macOS or Linux, with [Claude Code](https://code.claude.com) installed.

    curl -fsSL https://dulaude.arjunaditya.xyz | sh

or

    npm install -g dulaude

## Use

    dulaude add         # log in another account
    dulaude list        # accounts and emails, in failover order
    dulaude             # use instead of `claude`; flags pass through

Account 1 is your normal `claude` login. `dulaude add ~/.claude-work` registers a config directory you already have. Added accounts share your `~/.claude` settings, CLAUDE.md, rules, skills, agents, commands and plugins.

## How it works

Each account is a separate `CLAUDE_CONFIG_DIR`. A `StopFailure` hook reports a rate limit, then dulaude restarts `claude` on the next account, resumes the transcript and sends `continue`.

## Limits

- When every account is limited, dulaude waits and retries every 10 minutes.
- Any rate limit error triggers a switch, including a short-lived one.
- For sessions only: run `claude mcp`, `claude auth` and other subcommands directly.
- MCP logins are per account.

Not affiliated with Anthropic.
