# Flectar Mail Theme for Omarchy

[Flectar Mail](https://flectar.com) in the colors of your active Omarchy theme, updated on every
theme switch.

## How it works

Flectar Mail has a **Custom** palette (Settings > Appearance) built from five colors per mode. This
plugin fills it from the Omarchy theme and selects it:

| Flectar color   | Omarchy color          |
| --------------- | ---------------------- |
| Primary         | `accent`               |
| Page background | `dark_background`      |
| Surface         | `background`           |
| Text            | `foreground`           |
| Border          | `selection_background` |

The light and dark slots get the same colors, so Flectar shows the theme whatever its Light, Dark
or System choice. Flectar derives everything else (hover, selection, accents) from these five.

Flectar has no theme file and reads its colors only at startup, so the plugin writes them into
Flectar's settings database (`~/.local/share/flectar-mail/flectar-mail.db`, the `themePreset` and
`customTheme` keys only) and then:

- if a Flectar window is open, shows a notification with a **Restart now** button. Ignore it and the
  new colors load the next time Flectar starts. Restarting closes any message you are writing, so
  save a draft first.
- if Flectar runs only in the background (started at sign-in), restarts it there at once.

## Install

```bash
omarchy plugin add https://github.com/ydoro/omarchy-flectar-mail-theme --enable
```

Open Flectar Mail once before installing, so it has saved settings to change.

## Uninstall

```bash
omarchy plugin remove io.github.ydoro.flectar-mail-theme
```

Then pick a palette again in Flectar's Settings > Appearance: the plugin does not restore the one
you had.

## Notes

- `customTheme` is a synced preference: with Flectar's device sync on, your other devices get these
  colors too.
- Written against Flectar Mail 0.1.0-beta.1. A later Flectar that renames these settings would need
  an update here.

## Development

```bash
python3 -B -m unittest discover -s tests
omarchy plugin validate .
/usr/lib/qt6/bin/qmllint -I /usr/share/omarchy/shell Service.qml
```

## License

MIT
