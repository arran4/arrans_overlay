#!/usr/bin/env bash
# Print the verified package scope from the trusted receiver configuration.
set -euo pipefail
awk '
  /^-- .* --$/ {
    scope = ($0 == "-- gentoo-packages.txt --")
    if (scope) {
      if (found++) exit 1
    }
    next
  }
  scope && /^[[:space:]]*($|#)/ { next }
  scope {
    if (NF != 2 || $1 !~ /^[a-z0-9-]+\/[a-z0-9-]+$/ ||
        $2 !~ /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/ || seen[$1]++) {
      bad=1
      exit 1
    }
    print $1
    count++
  }
  END { if (bad || !found || !count) exit 1 }
' "${1:?receiver configuration required}"
