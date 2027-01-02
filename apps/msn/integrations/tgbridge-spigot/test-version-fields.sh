#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
: "${JAVA_HOME:?Java 25 path required}" "${VERSION_TEST_DIR:?fresh test-output directory required}"
[[ "$("$JAVA_HOME/bin/javac" -version 2>&1)" == javac\ 25* ]]
[[ ! -e "$VERSION_TEST_DIR" ]]
mkdir "$VERSION_TEST_DIR"
"$JAVA_HOME/bin/javac" --release 25 -encoding UTF-8 -g:none -Xlint:all -Werror -d "$VERSION_TEST_DIR" \
  "$root/src/dev/skyski/tgbridge/spigot/VersionFields.java" "$root/tests/dev/skyski/tgbridge/spigot/VersionFieldsTest.java"
"$JAVA_HOME/bin/java" -cp "$VERSION_TEST_DIR" dev.skyski.tgbridge.spigot.VersionFieldsTest
