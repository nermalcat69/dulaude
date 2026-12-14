#!/bin/sh
# Builds the release tarballs (dist/) and the npm package contents (npm/).
set -eu
cd "$(dirname "$0")"
go test ./...
rm -rf dist npm/bin
mkdir -p dist npm/bin
for target in darwin_arm64 darwin_amd64 linux_arm64 linux_amd64; do
	CGO_ENABLED=0 GOOS=${target%_*} GOARCH=${target#*_} go build -trimpath -ldflags="-s -w" -o "npm/bin/dulaude_$target" .
	mkdir "dist/$target"
	cp "npm/bin/dulaude_$target" "dist/$target/dulaude"
	cp LICENSE "dist/$target/"
	tar -czf "dist/dulaude_$target.tar.gz" -C "dist/$target" dulaude LICENSE
	rm -rf "dist/$target"
done
(cd dist && shasum -a 256 *.tar.gz > checksums.txt)
cp README.md LICENSE npm/
