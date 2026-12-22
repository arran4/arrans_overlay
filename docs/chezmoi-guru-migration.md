# Opt-in Chezmoi migration to GURU

The overlay still retains `app-admin/chezmoi-bin` as a fallback. GURU provides
`app-admin/chezmoi` from source, in SLOT 0. Prefer the GURU package on a supported
machine after checking these differences:

| | Overlay binary | GURU source |
| --- | --- | --- |
| Version at this review | 2.71.1 (2.75.0 candidate) | 2.74.1 |
| Architectures | amd64, arm, arm64, ppc64, riscv, s390, x86 | amd64, arm64, x86 |
| Options | android, glibc, le, loong64 alternatives | no corresponding USE flags |
| Executable | /opt/bin/chezmoi | /usr/bin/chezmoi |
| Build | prebuilt upstream archive | Go >=1.27.3 and Git |

GURU also installs shell completions and documentation. There is no automatic
package move: the atoms and executable paths differ and can coexist. A binary
variant required by an unsupported architecture should not be removed. The
source release is newer than the currently merged overlay package, but older
than the proposed binary update. Check any required newer features before
switching.

## Migration

1. Sync GURU and check dependencies: `sudo emaint sync -r guru`, then
   `emerge --ask --pretend --verbose app-admin/chezmoi::guru`.
2. Install the source package using `sudo emerge --ask app-admin/chezmoi::guru`.
3. Check `/usr/bin/chezmoi --version` and use that explicit executable path to
   review status and changes against your existing dotfiles. Review
   `type -a chezmoi` and paths in scripts before switching. Do not remove the
   old package until satisfied with the new one.
4. If no other package requires the binary, use
   `sudo emerge --deselect app-admin/chezmoi-bin`, then preview
   `sudo emerge --ask --pretend --depclean`. Review the complete removal list
   before performing any actual cleanup.

The migration smoke test builds GURU from source in an isolated amd64 Gentoo
container, validates its upstream ebuild with pkgcheck, installs both atoms,
and checks that the new executable can restore an ordinary synthetic dotfile
captured by the old executable. This does not validate your personal dotfiles,
all Chezmoi features, or arm64/x86 runtime behavior.
