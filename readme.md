# [Arran's overlay](https://github.com/arran4/arrans_overlay)

[![GitHub repo size in bytes](https://img.shields.io/github/repo-size/arran4/arrans-overlay.svg)](https://img.shields.io/github/repo-size/arran4/arrans-overlay.svg)
[![gentoo overlay](https://img.shields.io/badge/gentoo-overlay-yellow)](https://github.com/gentoo-mirror/arrans-overlay)

For more info on this checkout: https://wiki.gentoo.org/wiki/User:Arran4

Please leave a star to show that you're using this repo. If you possible let me know what you're using in case something
breaks: https://github.com/arran4/arrans_overlay/wiki/I'm-using-register

Issues will be read and considered.

Note: Half of the ebuilds are generated using workflows, and half of those workflows are generated using: https://github.com/arran4/arrans_overlay_workflow_builder I have tried to annotate it where.

## Regenerating package workflows

Use the released workflow builder (v0.1.53 or newer) with the same invocation as the monthly refresh check:

```sh
overlay_workflow_builder_generator generate workflows -input-file current.config -output-dir output --upstream-only
```

Review the generated changes before copying them into `.github/workflows`. The option selects direct upstream downloads for builder-managed recipes. To retain normal Gentoo mirror behavior for a package, set `Feature Upstream Only => false` in `current.config`; explicit mirror sources and selective URI exceptions remain supported. Hand-maintained recipes and Pull Packager producer-owned recipes use their own source policies.

## How to use this overlay

For automatic install, you must have [`app-eselect/eselect-repository`](https://packages.gentoo.org/packages/app-eselect/eselect-repository)
or [`app-portage/layman`](https://packages.gentoo.org/packages/app-portage/layman) installed on your system for this to work.

### `eselect-repository`
```console
eselect repository enable arrans-overlay
```

### `layman`
```console
layman -fa arrans-overlay
```

For manual install, through [local overlay](https://wiki.gentoo.org/wiki/Creating_an_ebuild_repository), you should add this in `/etc/portage/repos.conf/arrans-overlay.conf`:

```console
[arrans-overlay]
location = /var/db/repos/arrans-overlay
sync-type = git
sync-uri = https://github.com/gentoo-mirror/arrans-overlay.git
```

Alternatively, you can create the file using `tee`:

```console
$ sudo tee /etc/portage/repos.conf/arrans-overlay.conf << EOF
[arrans-overlay]
location = /var/db/repos/arrans-overlay
sync-type = git
sync-uri = https://github.com/gentoo-mirror/arrans-overlay.git
EOF
```

Afterwards, simply run `emerge --sync`, and Portage should seamlessly make all our ebuilds available.

## Links

* [Merge status](https://gitweb.gentoo.org/report/repos.git/tree/arrans-overlay.txt)
* [Browse](https://gpo.zugaina.org/Overlays/arrans-overlay)
* [Upstream](https://github.com/gentoo-mirror/arrans-overlay)
