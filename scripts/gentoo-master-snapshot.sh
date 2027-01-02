#!/usr/bin/env bash
# One trusted same-run archive; no stale cache or partial-repository fallback.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $# -ge 3 ]] || { echo "Usage: $0 create ARCHIVE CHECKOUT_DIR [GURU_SHA HYPRO_SHA] | extract ARCHIVE CHECKOUT_DIR SHA256" >&2; exit 2; }
mode=$1 archive=$2 checkout=$3
shift 3
case "$mode" in
    create)
        [[ $# == 0 || $# == 2 ]] || exit 2
        [[ ! -e $archive && ! -L $archive && ! -e $checkout && ! -L $checkout ]]
        mkdir -p -- "$(dirname -- "$archive")" "$(dirname -- "$checkout")"
        scratch=$(mktemp -d "$(dirname -- "$checkout")/.masters.XXXXXXXX")
        trap 'rm -rf -- "$scratch"' EXIT
        python3 "$root/scripts/pkgcheck_repos.py" --native-to "$scratch" \
            --guru-sha "${1:-}" --hypro-sha "${2:-}"
        {
            printf 'fetched_utc\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
            for name in guru hyproverlay; do
                printf '%s\t%s\t%s\t%s\n' "$name" \
                    "$(git -C "$scratch/$name" config --get remote.origin.url)" \
                    "$(git -C "$scratch/$name" rev-parse HEAD)" \
                    "$(git -C "$scratch/$name" rev-parse HEAD^{tree})"
            done
        } >"$scratch/provenance.tsv"
        # Retain .git and symlink/mode metadata. The file digest is transported
        # separately as a job output, not trusted from inside the archive.
        tar -C "$scratch" -czf "$scratch/master-overlays.tar.gz" guru hyproverlay provenance.tsv
        mv -T -- "$scratch/master-overlays.tar.gz" "$archive"
        mv -T -- "$scratch" "$checkout"
        trap - EXIT
        cat "$checkout/provenance.tsv"
        ;;
    extract)
        [[ $# == 1 && $1 =~ ^[0-9a-f]{64}$ ]]
        [[ -f $archive && ! -L $archive && ! -e $checkout && ! -L $checkout ]]
        actual=$(sha256sum -- "$archive")
        [[ ${actual%% *} == "$1" ]] || { echo 'Master snapshot digest mismatch; stop before validation' >&2; exit 1; }
        mkdir -p -- "$(dirname -- "$checkout")"
        scratch=$(mktemp -d "$(dirname -- "$checkout")/.masters.XXXXXXXX")
        trap 'rm -rf -- "$scratch"' EXIT
        tar -C "$scratch" --no-same-owner --no-same-permissions -xzf "$archive"
        [[ -f "$scratch/provenance.tsv" && $(wc -l <"$scratch/provenance.tsv") == 3 ]]
        for name in guru hyproverlay; do
            expected=$(grep -F "$name"$'\t' "$scratch/provenance.tsv")
            actual=$(printf '%s\t%s\t%s\t%s' "$name" \
                "$(git -C "$scratch/$name" config --get remote.origin.url)" \
                "$(git -C "$scratch/$name" rev-parse HEAD)" \
                "$(git -C "$scratch/$name" rev-parse HEAD^{tree})")
            [[ -f "$scratch/$name/metadata/layout.conf" && $actual == "$expected" && -z $(git -C "$scratch/$name" status --porcelain --untracked-files=all) ]] ||
                { echo "Master snapshot provenance mismatch for $name" >&2; exit 1; }
        done
        mv -T -- "$scratch" "$checkout"
        trap - EXIT
        cat "$checkout/provenance.tsv"
        ;;
    *) exit 2 ;;
esac
