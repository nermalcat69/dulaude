package main

import (
	"slices"
	"testing"
)

func TestResumeArgs(t *testing.T) {
	got := resumeArgs([]string{"--model", "opus", "fix the bug", "-c", "--resume", "abc",
		"--add-dir", "a", "b", "--dangerously-skip-permissions"}, "/t.jsonl")
	want := []string{"continue", "--model", "opus", "--add-dir", "a", "b",
		"--dangerously-skip-permissions", "--resume", "/t.jsonl"}
	if !slices.Equal(got, want) {
		t.Fatalf("got %q\nwant %q", got, want)
	}
	if !slices.Contains(resumeArgs([]string{"-p", "hi"}, "x"), "--allow-account-switch") {
		t.Fatal("print mode needs --allow-account-switch")
	}
}
