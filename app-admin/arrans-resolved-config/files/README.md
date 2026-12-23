# Arran's systemd-resolved configuration

Install this optional package on a Gentoo system already using
systemd-resolved. It installs a vendor drop-in under
`/usr/lib/systemd/resolved.conf.d/`, leaving `/etc` and the running
services untouched. On Gentoo systemd profiles, the standard `systemd`
USE flag ensures DNS-over-TLS support is installed; certificate
authorities are also required.
Without this flag, the package only stages the configuration; it does
not switch init systems or install systemd.

The drop-in configures [Quad9's threat-blocking public DNS service](https://docs.quad9.net/services/)
over IPv4 and IPv6, with authenticated DNS-over-TLS and DNSSEC validation.
Quad9 describes its service as privacy-first and blocks known malicious
domains; consult its [privacy policy](https://quad9.net/privacy/policy/).
The servers belong to the normal resolver pool, not a guaranteed
priority or primary/secondary arrangement. Built-in fallback servers and
LLMNR are disabled; multicast DNS (mDNS) is not changed.

Link-specific DNS servers and routing/search domains remain under the
network manager's control. Suitable per-link DNS can still receive
queries, and applications can use their own DNS resolver. This profile
alone does not guarantee all DNS traffic uses Quad9.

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
   verify that any local hostnames you rely on still resolve. Compare
   per-link DNS servers with the previous status. Quad9 also documents
   [ways to confirm use of its service](https://docs.quad9.net/).
   Test on one computer before applying the profile elsewhere.

To override these defaults, put your values in
`/etc/systemd/resolved.conf.d/90-local.conf`. Start a replacement DNS
list with an empty `DNS=` entry. If desired, choose another authenticated
provider such as Cloudflare using `DNS=1.1.1.1#one.one.one.one 1.0.0.1#one.one.one.one`
after that reset. Using multiple providers changes the privacy and
threat-blocking guarantees of the pool. To disable this vendor profile entirely,
unmerge the package or mask its drop-in with a same-named local symlink
to `/dev/null`. Review the configuration and restart resolved manually
after changing it.

See [resolved.conf(5)](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html)
for the complete configuration and DNS routing semantics.
