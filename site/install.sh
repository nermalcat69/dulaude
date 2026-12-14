#!/bin/sh
# Installs the latest dulaude: curl -fsSL https://dulaude.arjunaditya.xyz | sh
# Set DULAUDE_DIR to change where it goes (default ~/.local/bin).
set -eu

main() {
	os=$(uname -s | tr '[:upper:]' '[:lower:]')
	case $os in darwin | linux) ;; *) echo "dulaude: macOS and Linux only" >&2; exit 1 ;; esac
	case $(uname -m) in
		arm64 | aarch64) arch=arm64 ;;
		x86_64 | amd64) arch=amd64 ;;
		*) echo "dulaude: unsupported CPU $(uname -m)" >&2; exit 1 ;;
	esac
	file=dulaude_${os}_$arch.tar.gz
	url=https://github.com/nermalcat69/dulaude/releases/latest/download
	dir=${DULAUDE_DIR:-$HOME/.local/bin}
	tmp=$(mktemp -d)
	trap 'rm -rf "$tmp"' EXIT

	curl -fsSL "$url/$file" -o "$tmp/$file"
	curl -fsSL "$url/checksums.txt" -o "$tmp/checksums.txt"
	if command -v sha256sum >/dev/null; then sum="sha256sum"; else sum="shasum -a 256"; fi
	(cd "$tmp" && grep " $file\$" checksums.txt | $sum -c - >/dev/null)

	tar -xzf "$tmp/$file" -C "$tmp" dulaude
	mkdir -p "$dir"
	mv "$tmp/dulaude" "$dir/dulaude"
	echo "dulaude installed to $dir/dulaude"
	case ":$PATH:" in *":$dir:"*) ;; *) echo "Add $dir to your PATH." ;; esac
	command -v claude >/dev/null || echo "Claude Code is also needed: https://code.claude.com"
}

main # everything runs from here, so a cut-off download does nothing
