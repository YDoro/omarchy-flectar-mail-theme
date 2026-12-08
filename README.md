# Flectar Mail Theme for Omarchy

[Flectar Mail](https://flectar.com) in the colors of your active Omarchy theme, updated every time
you switch themes.

## Why this exists

Omarchy themes most of your desktop from a theme's `colors.toml`: terminals, editors, the bar, the
browser. Flectar Mail is left out, because it has no theme file Omarchy could write. Its colors live
in its own settings database, and it reads them only when it starts.

Flectar does have a **Custom** palette (Settings > Appearance) built from five colors. This plugin
fills that palette with your Omarchy theme's colors, selects it, and keeps it in step with every
theme switch.

## How it looks

Flectar Mail (left) next to a terminal and a file manager, with a dark Omarchy theme:

![Flectar Mail with a dark Omarchy theme, matching the terminal and file manager beside it](preview.png)

And with a light Omarchy theme:

![Flectar Mail with a light Omarchy theme, matching the terminal and file manager beside it](theme-light.png)

## How it works

1. When the shell starts and after every `omarchy theme set`, the plugin reads the active theme's
   colors with `omarchy-theme-color`, which also resolves the shades Omarchy derives, such as
   `dark_background`.
2. It writes them into Flectar's Custom palette and selects that palette.
3. It gets Flectar to load them: see [Applying the new colors](#applying-the-new-colors).

If the colors in Flectar already match the theme, the plugin changes nothing and stays quiet.

### Color mapping

| Flectar color   | Omarchy color          | Where you see it                                  |
| --------------- | ---------------------- | ------------------------------------------------- |
| Primary         | `accent`               | Main buttons, accent badges, focus rings          |
| Page background | `dark_background`      | Behind the panes, and the sidebar tint            |
| Surface         | `background`           | The mail list, reading pane and dialogs           |
| Text            | `foreground`           | Titles and body text                              |
| Border          | `selection_background` | Pane dividers and control edges                   |

Flectar derives everything else from these five: hover and pressed states, selected rows, badges,
input borders and so on. The mapping works for light and dark Omarchy themes alike.

Flectar keeps a separate Custom palette for light mode and for dark mode. The plugin writes the
theme's colors into both, so Flectar shows your theme whether its own Theme setting is Light, Dark
or System.

### Applying the new colors

Flectar reads its colors only at startup, so a running Flectar has to restart to show new ones. The
plugin picks the least disruptive way:

- **A Flectar window is open:** you get a notification, **Flectar Mail theme updated**, with a
  **Restart now** button. Click it and Flectar closes and opens again with the new colors. Ignore it
  and they load the next time Flectar starts. Each new theme switch replaces the previous
  notification instead of stacking another one.
- **Flectar runs only in the background** (started at sign-in, with no window open): the plugin
  restarts it at once, again in the background. There is nothing on screen to lose.
- **Flectar is not running:** nothing else to do. It starts with the new colors.

If Flectar does not close within 20 seconds, it is left running and a notification tells you to
close it and open it again yourself.

## Dependencies

- Omarchy with the shell plugin system, running Hyprland under `uwsm` (both Omarchy defaults).
- Python 3. The plugin uses only the standard library, including `sqlite3`.
- `pgrep`, from `procps-ng`, which Omarchy installs.
- Flectar Mail, opened at least once so it has saved its settings. Written against Flectar Mail
  0.1.0-beta.1.

## Install

```bash
omarchy plugin add https://github.com/YDoro/omarchy-flectar-mail-theme --enable
```

The plugin applies your current theme right away. If Flectar is open, the restart notification
appears.

## Usage

Nothing to do: switch Omarchy themes as usual and Flectar follows.

To run it by hand, for example to see an error:

```bash
plugin=~/.config/omarchy/plugins/io.github.ydoro.flectar-mail-theme

# Write the current theme's colors without notifying or restarting anything
python3 -I -B "$plugin/flectar_theme.py" apply --no-notify

# Restart a running Flectar Mail, the same as the notification's button
python3 -I -B "$plugin/flectar_theme.py" restart
```

## What it changes

- **Flectar's settings:** in `~/.local/share/flectar-mail/flectar-mail.db` (under `$XDG_DATA_HOME`
  if you set it), the `settings` row of the `app_settings` table. Only two keys change:
  `themePreset` becomes `custom`, and `customTheme` gets the theme's colors. Every other setting is
  left as it is. The write is a single transaction, so it is safe while Flectar is running.
- **A backup of your previous palette:** before its first change, the plugin saves Flectar's own
  `themePreset` and `customTheme` to `~/.local/state/flectar-mail-theme/previous-theme.json` (under
  `$XDG_STATE_HOME` if you set it). Later theme switches never overwrite it, and if it cannot be
  saved the plugin changes nothing. See [Remove](#remove) to put it back.
- **Runtime files:** `flectar-mail-theme.lock` and `flectar-mail-theme.notification` in
  `$XDG_RUNTIME_DIR`. They keep two restarts from running at once and let a new notification
  replace the previous one. They are cleared when you log out.

The plugin changes no other files, needs no extra permissions and makes no network requests.

## Remove

Disable the plugin, put back the palette you had before it, then remove it:

```bash
plugin=~/.config/omarchy/plugins/io.github.ydoro.flectar-mail-theme
omarchy plugin disable io.github.ydoro.flectar-mail-theme
python3 -I -B "$plugin/flectar_theme.py" restore
omarchy plugin remove io.github.ydoro.flectar-mail-theme
```

`restore` writes back the preset and Custom palette Flectar had before the plugin's first change,
then deletes the backup. Restart Flectar to see them. Disable the plugin first: while it is enabled,
it paints the Omarchy theme over them again at the next theme switch.

If you already removed the plugin, the backup is still in `~/.local/state/flectar-mail-theme/`:
install the plugin again, disable it, and run `restore`.

## Troubleshooting

**Flectar still shows the old colors.** It reads colors only at startup. Click **Restart now**, or
close Flectar and open it again.

**Nothing happens after a theme switch.** Run the plugin by hand (see [Usage](#usage)); it prints
the reason. The most common one is `Flectar Mail has no saved settings yet: open it once first`.

**Check that the plugin is enabled:**

```bash
omarchy plugin list | grep flectar
```

## Limitations

- **Restarting closes what you are writing.** Save a message as a draft before you click
  **Restart now**.
- **The window reopens on the current workspace**, not the one it was on.
- **Device sync carries the colors.** The Custom palette is one of the preferences Flectar's device
  sync shares. With device sync on, your other devices get these colors too.
- **No transparency.** Flectar accepts only opaque `#RRGGBB` colors. For a translucent window, use
  Omarchy's window opacity instead: add `o.transparent_window("com\\.flectar\\.mail")` to
  `~/.config/hypr/looknfeel.lua`.
- **Tied to Flectar's settings format.** A later Flectar that renames these settings would need an
  update here.

## Development

```text
manifest.json         Omarchy plugin manifest (a headless service)
Service.qml           Watches the active theme and runs flectar_theme.py on every switch
flectar_theme.py      Reads the theme, writes Flectar's palette, notifies or restarts
tests/                Unit tests
```

```bash
python3 -B -m unittest discover -s tests
omarchy plugin validate .
/usr/lib/qt6/bin/qmllint -I /usr/share/omarchy/shell Service.qml
```

Work in a clone inside your plugins folder, so the shell runs what you edit and saved changes reload
by themselves. Clone it there rather than linking it: `omarchy plugin validate` refuses a plugin
folder that is a symlink.

```bash
git clone https://github.com/YDoro/omarchy-flectar-mail-theme ~/.config/omarchy/plugins/io.github.ydoro.flectar-mail-theme
omarchy-shell shell rescanPlugins
omarchy plugin enable io.github.ydoro.flectar-mail-theme
```

## License

MIT
