# Arran's systemd-resolved configuration

Install this optional package on a Gentoo system already using
systemd-resolved. It installs a vendor drop-in under
`/usr/lib/systemd/resolved.conf.d/`, leaving `/etc` and the running
services untouched. It requires systemd built with DNS-over-TLS support.

The drop-in configures Cloudflare and Google public resolvers over IPv4
and IPv6, with authenticated DNS-over-TLS and DNSSEC validation. Both
providers belong to the normal resolver pool: the order is not a
guaranteed priority or primary/secondary arrangement. Built-in fallback
servers are disabled. Link-specific DNS servers and routing/search
domains remain under the network manager's control.

Strict validation can make DNS unavailable on captive portals, networks
which block DNS-over-TLS, or networks using incompatible private DNS
servers. Test carefully on roaming computers and retain an independent
access path for remote systems.

## Install and migrate

1. Run `sudo emerge --ask app-admin/arrans-resolved-config::arrans-overlay`.
2. If you previously modified `/etc/systemd/resolved.conf`, back it up
   outside the active configuration directories and use your normal
   configuration update tool to accept systemd's distributed default.
   Preserve any unrelated local settings in a local drop-in.
3. Review the effective configuration with
   `systemd-analyze cat-config systemd/resolved.conf`.
4. Once ready, run `sudo systemctl restart systemd-resolved.service`.
   Check `resolvectl status` and `resolvectl query example.org`, and
   verify that any local hostnames you rely on still resolve.

To override these defaults, put your values in
`/etc/systemd/resolved.conf.d/90-local.conf`. Start a replacement DNS
list with an empty `DNS=` entry. To disable this vendor profile entirely,
unmerge the package or mask its drop-in with a same-named local symlink
to `/dev/null`. Review the configuration and restart resolved manually
after changing it.

See [resolved.conf(5)](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html)
for the complete configuration and DNS routing semantics.
