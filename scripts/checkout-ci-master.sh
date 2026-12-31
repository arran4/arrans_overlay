#!/usr/bin/env bash
# Clone a configured public master once, retrying only transient transport errors.
set -euo pipefail
[[ $# == 3 || $# == 4 ]] || { echo "Usage: $0 name https-url destination [commit]" >&2; exit 2; }
name=$1 url=$2 dest=$3 commit=${4:-}
[[ $name =~ ^[a-z0-9][a-z0-9_-]*$ && $url == https://* && $url != *'@'* ]] || exit 2
[[ -z $commit || $commit =~ ^[0-9a-f]{40}$ ]] || exit 2
[[ ! -e $dest && ! -L $dest ]] || { echo "Master destination already exists: $dest" >&2; exit 2; }
mkdir -p -- "$(dirname -- "$dest")"
scratch=$(mktemp -d "$(dirname -- "$dest")/.master-checkout.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
log=$scratch/checkout.log
for attempt in 1 2 3; do
    echo "Checkout required Gentoo master $name ($url, ${commit:-upstream HEAD}), attempt $attempt/3"
    if [[ -z $commit ]]; then
        cmd=(git clone --depth 1 --no-tags -- "$url" "$scratch/repo")
    else
        cmd=(bash -euc '
            git init -q "$1"
            git -C "$1" remote add origin "$2"
            git -C "$1" fetch --depth 1 --no-tags origin "$3"
            git -C "$1" checkout --detach "$3"
        ' -- "$scratch/repo" "$url" "$commit")
    fi
    rc=0
    GIT_TERMINAL_PROMPT=0 timeout 180 "${cmd[@]}" >"$log" 2>&1 || rc=$?
    cat "$log"
    if (( rc == 0 )); then
        resolved=$(git -C "$scratch/repo" rev-parse HEAD)
        [[ $resolved =~ ^[0-9a-f]{40}$ && ( -z $commit || $resolved == "$commit" ) ]]
        [[ -f "$scratch/repo/metadata/layout.conf" ]] ||
            { echo "Required master $name has no metadata/layout.conf" >&2; exit 1; }
        git -C "$scratch/repo" fsck --no-dangling --no-reflogs
        [[ -z $(git -C "$scratch/repo" status --porcelain --untracked-files=all) ]]
        mv -T -- "$scratch/repo" "$dest"
        echo "Master $name checked out at $resolved"
        exit 0
    fi
    # Block/rate-limit responses must not trigger a retry storm. Authentication,
    # invalid refs, missing repositories and unknown failures also fail closed.
    if grep -Eiq '(^|[^0-9])(403|429)([^0-9]|$)|rate.?limit|too many requests|access denied|IP.*block|forbidden' "$log"; then
        reason='access blocked or rate limited; no further attempts'
        break
    elif (( rc == 124 )) || grep -Eiq '(^|[^0-9])(500|502|503|504)([^0-9]|$)|early EOF|expected flush after ref listing|connection (reset|timed out)|could not resolve host|remote end hung up|HTTP/2 stream|SSL connection timeout|operation timed out|connection refused' "$log"; then
        reason='transient transport failure; retry budget exhausted'
        if (( attempt < 3 )); then
            rm -rf -- "$scratch/repo"
            delay=$((attempt * 5 + RANDOM % 5))
            printf 'Transient master checkout failure; retrying in %s seconds\n' "$delay"
            sleep "$delay"
            continue
        fi
    else
        reason='unclassified/non-transient checkout failure; no retry'
    fi
    break
done
printf '::error title=Gentoo master infrastructure failure::Required master %s (%s, %s): %s. Native package validation cannot run.\n' "$name" "$url" "${commit:-upstream HEAD}" "$reason" >&2
exit 1
