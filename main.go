// dulaude runs Claude Code and moves the session to your next account when one hits its limit.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
	"time"
)

const signalEnv = "DULAUDE_SIGNAL"

// Claude doesn't tell the hook when a limit resets, so a limited account is
// simply tried again after this long.
const retryAfter = 10 * time.Minute

// limit is the part of the StopFailure hook input we need.
type limit struct {
	Transcript string `json:"transcript_path"`
	Cwd        string `json:"cwd"`
}

func main() {
	args := os.Args[1:]
	var err error
	switch {
	case len(args) > 0 && args[0] == "__hook":
		err = hook(os.Stdin, os.Getenv(signalEnv))
	case len(args) > 0 && args[0] == "add":
		err = add(args[1:])
	case len(args) > 0 && args[0] == "list":
		var dirs []string
		if dirs, err = accounts(); err == nil {
			for i, d := range dirs {
				fmt.Println(i+1, email(d), name(d))
			}
		}
	default:
		err = run(args)
	}
	if err != nil {
		var exit *exec.ExitError
		if errors.As(err, &exit) {
			os.Exit(exit.ExitCode())
		}
		fmt.Fprintln(os.Stderr, "dulaude:", err)
		os.Exit(1)
	}
}

func home(parts ...string) string {
	h, err := os.UserHomeDir()
	if err != nil {
		panic(err)
	}
	return filepath.Join(append([]string{h}, parts...)...)
}

// accounts returns config dirs in failover order. "" is your normal claude login.
func accounts() ([]string, error) {
	b, err := os.ReadFile(home(".dulaude", "accounts"))
	if errors.Is(err, os.ErrNotExist) {
		return []string{""}, nil
	}
	dirs := []string{""}
	for line := range strings.Lines(string(b)) {
		if line = strings.TrimSpace(line); line != "" {
			dirs = append(dirs, line)
		}
	}
	return dirs, err
}

func name(dir string) string {
	if dir == "" {
		return "default"
	}
	return dir
}

// email asks claude who is logged in to dir.
func email(dir string) string {
	cmd := claude(context.Background(), dir, "auth", "status")
	cmd.Stdin, cmd.Stdout, cmd.Stderr = nil, nil, nil
	out, _ := cmd.Output() // exits non-zero when logged out, still prints JSON
	var s struct {
		Email string `json:"email"`
	}
	if json.Unmarshal(out, &s) != nil || s.Email == "" {
		return "(not logged in)"
	}
	return s.Email
}

func claude(ctx context.Context, dir string, args ...string) *exec.Cmd {
	cmd := exec.CommandContext(ctx, "claude", args...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	cmd.Env = os.Environ()
	if dir != "" {
		cmd.Env = append(cmd.Env, "CLAUDE_CONFIG_DIR="+dir)
	}
	return cmd
}

// add registers another account, shares your setup with it and logs it in.
func add(args []string) error {
	dirs, err := accounts()
	if err != nil {
		return err
	}
	dir := home(".dulaude", fmt.Sprintf("account-%d", len(dirs)+1))
	if len(args) > 0 {
		if dir, err = filepath.Abs(args[0]); err != nil {
			return err
		}
	}
	if slices.Contains(dirs, dir) || dir == home(".claude") {
		return fmt.Errorf("%s is already an account", dir)
	}
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return err
	}
	for _, f := range []string{"settings.json", "CLAUDE.md", "rules", "skills", "agents", "commands", "plugins"} {
		src, dst := home(".claude", f), filepath.Join(dir, f)
		if _, err := os.Stat(src); err != nil {
			continue
		}
		// Symlink fails if dst exists, so an account's own files are never replaced.
		if err := os.Symlink(src, dst); err != nil && !errors.Is(err, os.ErrExist) {
			return err
		}
	}
	fmt.Println("Log in with the OTHER account (use a private browser window if needed).")
	if err := claude(context.Background(), dir, "auth", "login").Run(); err != nil {
		return err
	}
	if err := os.MkdirAll(home(".dulaude"), 0o700); err != nil {
		return err
	}
	f, err := os.OpenFile(home(".dulaude", "accounts"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	_, err = fmt.Fprintln(f, dir)
	return errors.Join(err, f.Close())
}

// hook is called by Claude Code when a turn dies on a rate limit.
func hook(in io.Reader, path string) error {
	b, err := io.ReadAll(in)
	if err != nil || path == "" {
		return err
	}
	if err := os.WriteFile(path+".tmp", b, 0o600); err != nil {
		return err
	}
	return os.Rename(path+".tmp", path) // the watcher never sees a half-written file
}

func hookSettings(self string) string {
	quoted := "'" + strings.ReplaceAll(self, "'", `'\''`) + "'"
	b, _ := json.Marshal(map[string]any{"hooks": map[string]any{"StopFailure": []any{map[string]any{
		"matcher": "rate_limit",
		"hooks":   []any{map[string]any{"type": "command", "command": quoted + " __hook"}},
	}}}})
	return string(b)
}

// resumeArgs keeps the user's flags, drops their prompt and session choice,
// and continues the given transcript.
func resumeArgs(args []string, transcript string) []string {
	one := []string{"--model", "--permission-mode", "--effort", "--settings", "--setting-sources",
		"--system-prompt", "--append-system-prompt", "--agent", "--agents", "--fallback-model",
		"--output-format", "--input-format", "--json-schema", "--max-budget-usd", "-n", "--name",
		"--plugin-dir", "--plugin-url", "--debug-file", "--autocompact", "--permission-prompts"}
	many := []string{"--add-dir", "--allowedTools", "--allowed-tools", "--disallowedTools",
		"--disallowed-tools", "--tools", "--mcp-config", "--betas", "--file"}
	drop := []string{"-c", "--continue", "-r", "--resume", "--session-id", "--fork-session",
		"--from-pr", "-w", "--worktree"}

	out := []string{"continue"} // first, so a multi-value flag can't swallow it
	take := 0                   // how many following values belong to the last kept flag
	for _, a := range args {
		if a == "--" {
			break
		}
		if !strings.HasPrefix(a, "-") {
			if take > 0 {
				out = append(out, a)
				take--
			}
			continue
		}
		take = 0
		if flag, _, _ := strings.Cut(a, "="); slices.Contains(drop, flag) {
			continue
		}
		out = append(out, a)
		if slices.Contains(one, a) {
			take = 1
		} else if slices.Contains(many, a) {
			take = len(args)
		}
	}
	if slices.Contains(out, "-p") || slices.Contains(out, "--print") {
		out = append(out, "--allow-account-switch")
	}
	return append(out, "--resume", transcript)
}

func run(args []string) error {
	dirs, err := accounts()
	if err != nil {
		return err
	}
	if len(dirs) == 1 {
		fmt.Fprintln(os.Stderr, "dulaude: only one account, run `dulaude add` to add a second")
	}
	self, err := os.Executable()
	if err != nil {
		return err
	}
	tmp, err := os.MkdirTemp("", "dulaude")
	if err != nil {
		return err
	}
	defer os.RemoveAll(tmp)

	// Ctrl-C belongs to claude; dulaude must outlive it.
	interrupt := make(chan os.Signal, 1)
	signal.Notify(interrupt, os.Interrupt)

	cur, cwd := args, ""
	path := filepath.Join(tmp, "hit")
	hitAt := make([]time.Time, len(dirs))
	for i := 0; ; {
		dir := dirs[i]
		full := cur
		if len(dirs) > 1 {
			full = append([]string{"--settings", hookSettings(self)}, cur...)
		}
		_ = os.Remove(path) // left over from the previous account

		ctx, cancel := context.WithCancel(context.Background())
		cmd := claude(ctx, dir, full...)
		cmd.Dir = cwd
		cmd.Env = append(cmd.Env, signalEnv+"="+path)
		cmd.Cancel = func() error { return cmd.Process.Signal(syscall.SIGTERM) }
		cmd.WaitDelay = 5 * time.Second
		if err := cmd.Start(); err != nil {
			cancel()
			return err
		}
		go func() {
			for ctx.Err() == nil {
				if _, err := os.Stat(path); err == nil {
					cancel()
				}
				time.Sleep(200 * time.Millisecond)
			}
		}()
		err := cmd.Wait()
		cancel()

		b, readErr := os.ReadFile(path)
		if readErr != nil {
			return err // no limit hit: claude's exit is our exit
		}
		var hit limit
		if err := json.Unmarshal(b, &hit); err != nil || hit.Transcript == "" {
			return fmt.Errorf("unreadable hook input: %s", b)
		}
		stty := exec.Command("stty", "sane") // in case claude left the terminal raw
		stty.Stdin = os.Stdin
		_ = stty.Run() // fails harmlessly without a terminal
		cur, cwd = resumeArgs(args, hit.Transcript), hit.Cwd

		hitAt[i] = time.Now()
		i = (i + 1) % len(dirs)
		fmt.Fprintf(os.Stderr, "\ndulaude: %s hit its limit, next is %s\n", name(dir), name(dirs[i]))
		if wait := time.Until(hitAt[i].Add(retryAfter)); wait > 0 {
			fmt.Fprintf(os.Stderr, "dulaude: every account is limited, retrying at %s (Ctrl-C to quit)\n",
				time.Now().Add(wait).Format("15:04"))
			select { // forget a Ctrl-C that was meant for claude
			case <-interrupt:
			default:
			}
			select {
			case <-time.After(wait):
			case <-interrupt:
				return nil
			}
		}
	}
}
