#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir -p .github/workflows generated
export GENERATED_DIR="$tmp/generated"
export GITHUB_STEP_SUMMARY="$tmp/summary"

# Exercise the workflow's actual comparison rather than a separate implementation.
awk '
  /^      - name: Check generated workflows$/ { step=1; next }
  step && /^        run: \|$/ { run=1; next }
  run && /^          / { print substr($0, 11); next }
  run && /^$/ { print ""; next }
  run { exit }
' "$root/.github/workflows/refresh-workflows.yml" > check.sh
test -s check.sh

header='# Generated using: https://github.com/arran4/arrans_overlay_workflow_builder'
printf '%s\n' "$header 0.1.50 old date" 'name: test' 'run: "hello  world"' > .github/workflows/sample.yaml
printf '%s\n' "$header 0.1.51 new date" 'name: test' 'run: "hello  world"' > generated/sample.yaml
printf '%s\n' 'name: manually maintained' > .github/workflows/manual.yaml

assert_drift() {
  local expected="$1" actual=false
  : > "$GITHUB_STEP_SUMMARY"
  if ! bash check.sh > output.log 2>&1; then
    actual=true
  fi
  if [[ "$actual" != "$expected" ]]; then
    echo "Expected drift=$expected; got $actual" >&2
    cat output.log >&2
    exit 1
  fi
}

assert_drift false
# Whitespace inside a quoted scalar must not be ignored.
printf '%s\n' "$header 0.1.51 new date" 'name: test' 'run: "hello world"' > generated/sample.yaml
assert_drift true
grep -Fq 'Changed generated workflow: sample.yaml' output.log

printf '%s\n' "$header 0.1.51 new date" 'name: test' 'run: "hello  world"' > generated/sample.yaml
printf '%s\n' "$header 0.1.51 new date" 'name: added' > generated/added.yaml
assert_drift true
grep -Fq 'Missing generated workflow: added.yaml' output.log
rm generated/added.yaml

printf '%s\n' "$header 0.1.50 old date" 'name: removed' > .github/workflows/removed.yaml
assert_drift true
grep -Fq 'Stale generated workflow: removed.yaml' output.log
rm .github/workflows/removed.yaml
assert_drift false

rm generated/sample.yaml
assert_drift true
grep -Fq 'The builder did not generate any workflows.' output.log
echo 'Refresh workflow drift check: PASS'
