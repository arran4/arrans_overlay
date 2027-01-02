#!/usr/bin/env bash
# Narrow, atomic prepared-delta publisher until G2 supports multiple atoms.
set -euo pipefail
BRANCH=update-caelestia-stack
REF="refs/heads/$BRANCH"
remote_head() {
  local listing
  listing=$(git ls-remote --heads origin "$REF") || return
  if [[ -n "$listing" ]]; then
    [[ "$listing" =~ ^([0-9a-f]{40})[[:space:]]refs/heads/update-caelestia-stack$ ]] || return 1
    printf '%s\n' "${BASH_REMATCH[1]}"
  fi
}
open_pr() {
  gh pr list --state open --head "$BRANCH" --base main --json number,isDraft,headRefOid |
    jq -ec 'if length > 1 then error("multiple open candidates") else .[0] // {} end'
}
prepare() {
  local remote pr number skip=false
  remote=$(remote_head)
  pr=$(open_pr)
  number=$(jq -r '.number // empty' <<< "$pr")
  if [[ -n "$remote" ]]; then
    git fetch origin "$REF:refs/remotes/origin/$BRANCH"
    [[ $(git rev-parse "origin/$BRANCH") == "$remote" ]]
    git switch --create "$BRANCH" "origin/$BRANCH"
    if [[ -n "$number" ]]; then
      [[ $(jq -r .headRefOid <<< "$pr") == "$remote" ]]
      if [[ $(jq -r .isDraft <<< "$pr") == true || "${RESUME_HEAD:-}" != "$remote" ]]; then
        echo "::notice::Existing PR #$number is held or under review; discovery only."
        skip=true
      fi
    elif git merge-base --is-ancestor HEAD origin/main; then
      git merge --ff-only origin/main
    else
      echo "::warning::Unmerged branch without an open PR; discovery only."
      skip=true
    fi
  else
    [[ -z "$number" ]] || return 1
    git switch --create "$BRANCH"
  fi
  if [[ -n "${RESUME_HEAD:-}" && ( -z "$number" || "$RESUME_HEAD" != "$remote" ) ]]; then
    echo "::error::Resume head does not identify the open candidate."
    return 1
  fi
  printf 'skip=%s\npr=%s\nremote=%s\nlocal=%s\n' "$skip" "$number" "$remote" "$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
}
allowed_path() {
  local path=$1 atom pn
  for atom in gui-apps/caelestia-shell gui-apps/caelestia-cli dev-qt/m3shapes; do
    pn=${atom##*/}
    case "$path" in
      "$atom/Manifest") [[ -f "$path" && ! -L "$path" ]]; return ;;
      "$atom/$pn-"*.ebuild)
        [[ "$path" != "$atom/$pn-"*/* && -f "$path" && ! -L "$path" ]]
        return ;;
      "metadata/md5-cache/$atom-"*)
        [[ "$path" != "metadata/md5-cache/$atom-"*/* && -f "$path" && ! -L "$path" && -f "$atom/${path##*/}.ebuild" ]]
        return ;;
    esac
  done
  return 1
}
publish() {
  local pr number path planned parent head tree body
  local -a paths=()
  [[ $(git rev-parse HEAD) == "$EXPECTED_LOCAL" && $(git branch --show-current) == "$BRANCH" ]]
  [[ $(remote_head) == "$EXPECTED_REMOTE" ]]
  pr=$(open_pr)
  number=$(jq -r '.number // empty' <<< "$pr")
  if [[ "$number" != "$EXPECTED_PR" || $(jq -r '.isDraft // false' <<< "$pr") == true ]]; then
    echo '::warning::PR state changed; no candidate was published.'
    return 0
  fi
  [[ -z "$number" || $(jq -r .headRefOid <<< "$pr") == "$EXPECTED_REMOTE" ]]
  [[ -z "$EXPECTED_REMOTE" ]] || git merge-base --is-ancestor "$EXPECTED_REMOTE" HEAD
  git diff --cached --quiet
  planned=$(mktemp)
  git diff --name-only -z HEAD > "$planned"
  git ls-files --others --exclude-standard -z >> "$planned"
  while IFS= read -r -d '' path; do
    if ! allowed_path "$path"; then
      echo "::error::Unexpected or deleted prepared path: $path"
      rm -f "$planned"
      return 1
    fi
    paths+=("$path")
  done < "$planned"
  rm -f "$planned"
  if (( ${#paths[@]} == 0 )); then
    echo '::notice::No generated changes to commit.'
    return 0
  fi
  git --literal-pathspecs add -- "${paths[@]}"
  tree=$(git write-tree)
  parent=$(git rev-parse HEAD)
  git config user.name 'github-actions[bot]'
  git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
  git commit -m "Update Caelestia stack (Shell $SHELL_VER, CLI $CLI_VER)"
  head=$(git rev-parse HEAD)
  [[ $(git rev-parse HEAD^{tree}) == "$tree" && $(git rev-list --parents -n1 HEAD) == "$head $parent" ]]
  [[ -z "$EXPECTED_REMOTE" ]] || git merge-base --is-ancestor "$EXPECTED_REMOTE" "$head"
  body="$RUNNER_TEMP/caelestia-pr-body.md"
  printf 'Generated candidate: `%s`\n\n- Shell: `v%s`\n- CLI: `v%s`\n- M3Shapes pin: `%s`\n- QuickShell pin: `%s`\n\nPackage compatibility remains subject to native PR checks.\n' \
    "$head" "$SHELL_VER" "$CLI_VER" "$M3_PIN" "$QS_PIN" > "$body"
  gh auth setup-git
  pr=$(open_pr)
  [[ $(jq -r '.number // empty' <<< "$pr") == "$EXPECTED_PR" && $(jq -r '.isDraft // false' <<< "$pr") != true ]]
  [[ -z "$EXPECTED_PR" || $(jq -r .headRefOid <<< "$pr") == "$EXPECTED_REMOTE" ]]
  # Explicit empty lease only when the branch was verified absent; for all
  # existing refs this is CAS on the nonzero expected ref, with ancestry proof.
  git push --force-with-lease="$REF:$EXPECTED_REMOTE" origin "$head:$REF"
  if [[ -n "$EXPECTED_PR" ]]; then
    gh pr comment "$EXPECTED_PR" --body-file "$body"
  else
    gh pr create --head "$BRANCH" --base main --title 'Update Caelestia stack' --body-file "$body" --label 'automated pr'
  fi
}
case "${1:-}" in
  prepare) prepare ;;
  publish) publish ;;
  *) exit 2 ;;
esac
