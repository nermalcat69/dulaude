#!/bin/sh
# Runs the binary for this machine. exec keeps signals going straight to it.
dir=$(dirname "$(readlink -f "$0")")
case $(uname -m) in
	arm64 | aarch64) arch=arm64 ;;
	*) arch=amd64 ;;
esac
exec "$dir/bin/dulaude_$(uname -s | tr '[:upper:]' '[:lower:]')_$arch" "$@"
