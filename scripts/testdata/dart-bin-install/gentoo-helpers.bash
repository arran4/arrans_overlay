# Small behavioural model of the EAPI helpers used by dart-bin; this does not
# stand in for native Portage testing.
die() { printf '%s\n' "$*" >&2; exit 1; }
insinto() {
	insdest="${ED}${1}"
	mkdir -p "${insdest}"
}
doins() {
	[[ "$1" == -r && $# == 2 ]] || die "unexpected doins arguments"
	cp -rP -- "$2" "${insdest}/"
	find "${insdest}/${2##*/}" -type f -exec chmod 0644 {} +
}
fperms() {
	[[ $# == 2 && "$2" == /* ]] || die "unexpected fperms arguments"
	chmod -- "$1" "${ED}${2}"
}
dosym() {
	[[ $# == 2 && "$2" == /* ]] || die "unexpected dosym arguments"
	mkdir -p "${ED}${2%/*}"
	ln -s -- "$1" "${ED}${2}"
}
