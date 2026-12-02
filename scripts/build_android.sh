#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
case "$(pwd -P)" in
  /mnt/*) echo 'Copy the project to your WSL Linux filesystem before building.' >&2; exit 2 ;;
esac

if ! command -v buildozer >/dev/null 2>&1; then
  echo 'Activate the Linux build environment described in README.md.' >&2
  exit 2
fi

buildozer -v android debug
if ! compgen -G 'bin/*.apk' >/dev/null; then
  echo 'Buildozer returned without creating an APK.' >&2
  exit 1
fi
printf '%s\n' "$(pwd -P)"/bin/*.apk
