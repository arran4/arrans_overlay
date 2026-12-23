# Arran's systemd-resolved configuration

Install this optional package on a Gentoo system already using
systemd-resolved. It installs a base vendor drop-in at
`/usr/lib/systemd/resolved.conf.d/60-arrans-resolved.conf` and a separate
numbered drop-in for each enabled provider, leaving
`/etc` and running services untouched. On Gentoo systemd profiles, the
standard `systemd` USE flag requires DNS-over-TLS support; certificate
authorities are also required. Without that flag, the package only
stages the configuration; it does not switch init systems.

## Choose DNS providers

At least one provider USE flag must be enabled. The flags are independent:
enable any combination of Cloudflare, Google and Quad9. All three use authenticated
DNS-over-TLS with the provider's certificate hostname, DNSSEC validation,
and their standard IPv4 and IPv6 addresses.

- `cloudflare` (default): [standard 1.1.1.1 service](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-tls/), without the optional malware or family filters. Cloudflare's [privacy policy](https://developers.cloudflare.com/1.1.1.1/privacy/public-dns-resolver/) describes truncated client IPs and ordinary resolver logs deleted within 25 hours, limited sampled log data for aggregation, and an exception for randomly sampled network packets used for troubleshooting and denial-of-service mitigation (up to 0.05% of infrastructure traffic).
- `google`: [Google Public DNS](https://developers.google.com/speed/public-dns/docs/using/), authenticated as [dns.google](https://developers.google.com/speed/public-dns/docs/dns-over-tls/). Google's [privacy policy](https://developers.google.com/speed/public-dns/privacy) describes temporary logs linking full client IP addresses with queries, normally removed within 24–48 hours, with longer retention for abuse/security investigations; permanent sampled logs replace the IP with approximate location.
- `quad9`: [Quad9's secure, threat-blocking service](https://docs.quad9.net/services/). Its [privacy policy](https://quad9.net/privacy/policy/) states that under normal conditions client IP addresses are used in volatile memory for processing queries and are not stored persistently. It has a separate policy for anomalous conditions.

To choose providers, add a line such as one of these alternatives to your
Portage `package.use` configuration:

```
app-admin/arrans-resolved-config cloudflare -google -quad9
app-admin/arrans-resolved-config -cloudflare google -quad9
app-admin/arrans-resolved-config -cloudflare -google quad9
app-admin/arrans-resolved-config cloudflare -google quad9
app-admin/arrans-resolved-config cloudflare google quad9
```

Choose the line for your desired combination. Then run
`sudo emerge --ask --changed-use app-admin/arrans-resolved-config::arrans-overlay`.
If you are upgrading the original 1.0 package and want to retain its
Quad9-only configuration, select `-cloudflare -google quad9` before upgrading.

The base drop-in resets the global DNS and fallback lists once, then the
enabled provider drop-ins append their addresses in filename order. The
servers are members of the same resolver pool,
not a fixed primary/secondary sequence. A resolver pool containing Quad9
and a non-filtering provider does not guarantee threat filtering; queries
may go to different providers. In systemd-resolved,
`FallbackDNS` is used only when no other DNS server information exists;
it is not normal failover. This package leaves both LLMNR and multicast
DNS (mDNS) under system and local configuration, rather than setting them.

Link-specific DNS and routing/search domains remain controlled by the
network manager. Per-link servers and applications with their own
resolvers can still receive queries. The profile does not guarantee all
DNS traffic goes through the selected providers.

Strict validation can make DNS unavailable on captive portals, networks
blocking DNS-over-TLS, or incompatible private DNS servers. Test on
one computer first and retain independent access for remote systems.

## Install and migrate

1. Run `sudo emerge --ask app-admin/arrans-resolved-config::arrans-overlay`.
2. If you previously modified `/etc/systemd/resolved.conf`, back it up
   outside the active configuration directories and use your normal
   configuration update tool to accept systemd's distributed default.
   Preserve unrelated settings in a local drop-in.
3. Review the effective configuration with
   `systemd-analyze cat-config systemd/resolved.conf`.
4. Once ready, run `sudo systemctl restart systemd-resolved.service`.
   Check `resolvectl status` and `resolvectl query example.org`, including
   any local hostnames you rely on. Compare per-link settings with the
   previous status.

To override the vendor settings, use a later local drop-in such as
`/etc/systemd/resolved.conf.d/90-local.conf`. Start a replacement server
list with an empty `DNS=` line. To disable the vendor profile entirely,
unmerge the package or mask the base and every installed provider drop-in
with same-named local symlinks to `/dev/null`. Masking only the base does
not disable the provider fragments. Review the configuration and restart resolved manually
after making changes.

See [resolved.conf(5)](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html)
for the complete settings and routing semantics.
