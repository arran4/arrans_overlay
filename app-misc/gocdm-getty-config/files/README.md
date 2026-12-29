# GoCDM systemd login configuration

This package is independently selectable on a systemd host. It depends on the
GoCDM binary package but never starts or stops services, changes service
enablement, modifies PAM, or sets the boot target during emerge.

The `getty` USE flag is **off by default** and requires the `systemd` USE flag.
Systemd profiles normally enable `systemd` globally. With `getty` enabled, Portage installs
one vendor drop-in for each of tty1–5. tty6 and serial gettys are untouched.
Changing back to `-getty` and re-emerging removes those package-owned drop-ins;
no administrator-created systemd drop-ins are deleted. Existing local
overrides may take precedence: inspect `systemctl cat getty@ttyN.service`
and resolve conflicts deliberately.

Direct GoCDM login is experimental upstream. Test on a spare VT with an
independent administrator session before activating this configuration.
See https://arran4.github.io/gocdm/docs/login-manager/ and
https://arran4.github.io/gocdm/docs/desktops/.

## Stage and test

Accept the package's testing keyword and GoCDM's testing keyword if needed
using the host's existing Portage configuration. Install with `-getty`:

```sh
sudo emerge --ask app-misc/gocdm-getty-config
```

Follow the upstream spare-VT test, using `/usr/bin/gocdm` from
`gocdm-bin`. Verify console and the intended graphical session, logout and
repeat login. Keep a working ordinary getty throughout the test.

Record the original state (including any local getty overrides):

```sh
systemctl get-default
systemctl is-enabled sddm.service
systemctl is-enabled getty@tty{1..6}.service
systemctl cat getty@tty6.service
```

Ensure tty6 has a conventional login, then enable and test it before replacing
tty1:

```sh
sudo systemctl enable --now getty@tty6.service
```

## Activate

Add the following to the host's existing package.use configuration:

```
app-misc/gocdm-getty-config getty systemd
```

```sh
sudo emerge --ask app-misc/gocdm-getty-config
```

The vendor drop-ins are now present and will affect subsequent getty starts
after daemon reload or reboot. Remove any redundant spare-VT test override
only if you created it for that test, preserving unrelated local settings.
Inspect the effective units, then schedule the switching operations for the
next boot:

```sh
sudo systemctl enable getty@tty{1..6}.service
sudo systemctl disable sddm.service
sudo systemctl set-default multi-user.target
sudo systemctl daemon-reload
```

Do not use `--now` to disable SDDM or restart an occupied VT. Reboot when
ready. Test tty1–5 and the normal tty6 recovery login. For login troubleshooting,
see https://arran4.github.io/gocdm/docs/recovery/.

## Switch back

From a known-good recovery session, change the package.use line to
`app-misc/gocdm-getty-config -getty`, then re-emerge the package.
This removes only its vendor drop-ins. Restore any saved local test overrides
and the original getty enablement, then restore the prior display-manager
enablement and boot target (for a typical SDDM host):

```sh
sudo emerge --ask app-misc/gocdm-getty-config
sudo systemctl enable sddm.service
sudo systemctl set-default graphical.target
sudo systemctl daemon-reload
```

Reboot when ready. Verify the original login before uninstalling GoCDM.

The package can be installed or included in a host metapackage without changing
login configuration until that host explicitly selects `getty`.
