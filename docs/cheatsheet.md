# blackwall — how to use it

Living reference. Anything added to the rice gets an entry here, so this file
is the answer to "what was that keybind again".

Prefix is **C-a** (tmux). `SUPER` is the Windows/Meta key.

---

## If the shortcuts do nothing

| the sign | what it is | the way out |
|---|---|---|
| the bar says **Shortcuts off** | `SUPER+Escape` was pressed: every shortcut goes to the program instead | `SUPER+Escape` again, or click the sign |
| typing works, `SUPER` does nothing | the laptop's own Windows key lock (ROG keyboards) | `Fn` + Windows key |

## Screen capture

Every capture goes to **the clipboard and to disk**, so you can paste it
immediately and still find it a week later. Saved to `~/Pictures/Screenshots/`
as `YYYY-MM-DD_HH-MM-SS.png`.

| Keys | Does |
|---|---|
| `SUPER+N` | select a region |
| `SUPER+Print` | **flameshot**, plain — its own selector and toolbar, nothing of ours in front |
| `SUPER+SHIFT+Print` | select a region, then open it in flameshot to annotate |
| `SUPER+O` | select a region, put **its text** on the clipboard (OCR) |
| `SUPER+SHIFT+O` | select a region, ArchPilot **translates** it; the translation is also on the clipboard |
| `SUPER+SHIFT+N` | select a region and **ask ArchPilot** about it |
| `SUPER+CTRL+V` | **browse past captures** — pick one, then pick an action |

An OCR capture puts the *text* on the clipboard and nothing else. It used to
put the image there too, and because `wl-copy` takes ownership a moment after
it returns, the image could land after the text and replace it — which is why
`SUPER+O` seemed to extract nothing while `SUPER+SHIFT+O` worked (its
translation round trip let the image settle first). The text is also read
several ways now — as captured, enlarged and normalised, and inverted — and
the best result wins, because pale text on a translucent panel is the case
tesseract is worst at.

The history browser offers every action above on an old capture: copy, edit,
extract text, translate, ask ArchPilot, open the folder, delete.

**flameshot needs three things to be true on Hyprland**, and none of them was:

* `~/.config/flameshot/flameshot.ini` has to exist, without the old
  `useGrimAdapter` line: version 15 refuses to start with it. The first capture
  asks "Allow apps to take screenshots?"; answer Allow once. The repo carried the file but nothing installed it, and the copy it carried
  saved to `/home/bu/Pictures` — the other machine. Step `flameshot-config`
  renders it per machine now.
* a portal preference file has to name **hyprland** for Screenshot, or
  xdg-desktop-portal answers with whichever backend is already running, which
  is the GTK one, which cannot grab a Hyprland screen. That is what "Screenshot
  aborted" meant. It lives in `~/.config/xdg-desktop-portal/hyprland-portals.conf`.
* the overlay has to be the whole screen. The blanket "every window floats at
  1200x800" rule in `hypr/lua/rules.lua` was catching flameshot too, so the
  region you drew was a region of a floating box.

Screen **recording** is `SUPER+CTRL+ALT+F9` (region) and `SUPER+CTRL+SHIFT+F9`
(everything), or the record button in the control centre. Both pass
`--audio="$(find_internal_audio)"`, which prints one PulseAudio source name —
the `internal_monitor` loopback if pipewire's drop-in made it, otherwise the
default sink's own monitor.

### From a terminal

```
blackwall-shot region --ocr          # any mode + any modifiers
blackwall-shot --file shot.png --ask # act on an image already on disk
blackwall-shots                      # the history browser
```

Modes: `region` `output` `window`.
Modifiers: `--edit --ocr --translate --ask --no-copy --no-save`.

**Languages.** OCR uses `eng` by default. For another language install its data
and set the variable:

```fish
sudo pacman -S tesseract-data-kat        # Georgian, or -rus, -deu, ...
set -x OCR_LANGS eng+kat                 # both at once is fine
set -x TRANS_TARGET ka                   # what --translate translates *into*
```

Translation tries Google, then Bing, then Apertium — Google rate-limits
translate-shell hard, so the fallback is doing real work, not being defensive.

---

### Sending a capture to the cloud session

**SUPER+SHIFT+V** in a terminal: an image or copied file goes to the machine that
terminal is logged into, and its path is typed there. The terminal in use when
you press the key gets it, even if you switch away during the upload.

`c2c` ships files to the session on the server and hands back a remote path.

| Command | Does |
|---|---|
| `c2c` | whatever is on the clipboard (image, or a copied file) |
| `c2c FILE [FILE...]` | specific files, any type |
| `c2c --shot` | select a region and upload it |
| `c2c --clip-path …` | put the remote path on the clipboard instead |

The path lands on the **primary selection** — middle-click (or shift+insert)
pastes it into the remote session. The clipboard keeps the image itself, so
the same capture can still be pasted into a *local* chat, and `--shot` saves a
copy into the screenshot history as well. Putting the path on the clipboard is
what used to destroy the image.

---

## Clipboard

| Keys | Does |
|---|---|
| `SUPER+ALT+V` | clipboard history — pick an entry to copy it back |

Backed by `cliphist`, recording text **and** images, large screenshots too. What
you copied stays after its window is closed (`wl-clip-persist`). Copies that a
password manager marks as secret are not kept in the history. All three helpers
are started by `blackwall-autostart`.

```
blackwall-clip            # the picker
blackwall-clip --delete   # remove one entry
blackwall-clip --wipe     # clear everything
```

---

## Launchers

| Keys | Does |
|---|---|
| `SUPER+R` | app grid, full screen; type to search, the most used come first |
| `SUPER+F` | the same as a list, on the SSH servers, with tabs for apps, files (from your home folder) and windows |
| `SUPER+U` | wallpaper picker — 3×3 previews, applies and re-themes the rice |

**Live captions**: `SUPER+X` shows what the laptop plays as text at the bottom, and hides it again. Georgian, English, Russian, Ukrainian, Armenian, found by
listening. With the pointer on the strip: language, laptop's sound or microphone, close. It runs on the processor, and nothing is recorded
(`scripts/blackwall-captions`, TinyASR in `~/ai/tools/tinyasr`).

**Folders** in the app menu: drag an app onto another one or onto a folder, or right click it (two-finger tap), "Move to folder". Folders stand in "Now and then". `Ctrl+N` or the
folder sign beside the search makes an empty one. Inside a folder, drag an app onto "All programs" to take it out. Right click a folder to rename it or take it
apart; the apps stay installed. Kept in `~/.local/state/blackwall/menus.json`.

**A command from plain words**: `ai -d the ten biggest files here`, or type the wish and press `Alt+A`. One fish line lands on the prompt; Enter runs it, or
change it first.

**Keyring**: the laptop signs in by itself, so `blackwall-keyring keep` seals the keyring's password once and `blackwall-keyring.service` opens it at login.
Chrome then does not ask. `blackwall-keyring forget` takes it back.

**Lock screen**: under the field stands how many tries are left, and after three wrong passwords the time until the next one. The face works in between.

These two, the clipboard, emoji and every small list are windows of the rice
(`settings/blackwall_settings/launcher.py`), drawn by a process that stays ready:
the wheel scrolls smoothly, the search is a real text field (Ctrl+A, copy, paste).
Tab changes the tab, Ctrl+J/K or the arrows move, Backspace in an empty search goes
one folder up. rofi still opens when that process does not answer; `BW_MENU=rofi` in
front of a command asks for it.

In the search field of the app grid and of the wallpapers: **order** (choosing the
same one again turns it around), **groups**, which follow the order, and **hidden**.
Right click an app to open, close or hide it. Close shows how many windows it has,
and asks when there is more than one. Helpers nobody opens (Avahi, the Java consoles)
are hidden from the start; the eye shows them. Kept in
`~/.local/state/blackwall/menus.json`.

`SUPER+SHIFT+Q` is the power menu: arrows and Enter, or the letter under a square.

```
blackwall-launch grid            # or list
seq 3 | blackwall-launch compact -dmenu -p number
```

The rofi menus share one generated theme (`rofi/shared/blackwall.rasi`); the
layouts in `rofi/blackwall/` hold nothing but geometry. Since 2026-09-12 that
shell is glass: the frosted fill, a 1px rim that follows the corner, the
spacing scale, and 13px Inter like every other panel. hyprglass frosts it (see
**Liquid glass**). The three tile launchers (app grid, wallpapers, screenshots)
show the selected tile the same way: an accent tint with an accent rim.

---

## The bar

```
waybar/variant              # which variant is active
waybar/variant capsule      # one glass pill per module group  (current)
waybar/variant pill         # workspaces + media + ONE right-hand pill
waybar/variant dock         # a single full-width sheet
```

Switching is a symlink swap plus a restart — no diff to revert.

### The workspace pills

They are ten custom modules (`custom/ws1` … `custom/ws10`), not waybar's own
`hyprland/workspaces`. That module renders perfectly but sends a click into
Hyprland's socket as `dispatch workspace 3`, and the Lua config parses a
dispatch as Lua — so every click was a silent syntax error and the bar did
nothing at all. `scripts/blackwall-bar-workspaces` renders each pill and
dispatches the click in Lua instead; its `listen` daemon refreshes the bar
(signal 9) whenever a workspace changes. The look is unchanged: the same rules
apply to `.ws` that applied to `button`.

---

**Right click** opens the place where a thing is set: the speaker, Wi-Fi, the battery,
the graphics chip and the recording sign open their card in Settings, the player opens
the volume of each app, "Shortcuts off" the list of shortcuts, the clock Reminders. On
the Arch logo it is the app menu, the same as `SUPER+R`. The power mode is Fn+F5.

The song in the middle: cover, title, and a line for how far it is. A click goes to the
player; the pointer on it brings out back, pause and next. A middle click pauses.

## tmux

Prefix **C-a**. `C-b` on its own toggles the status bar.

| Keys | Does |
|---|---|
| `prefix` `/` | search the scrollback |
| `prefix` `C-u` | jump to the last URL on screen |
| `Escape` or `q` | leave copy mode |

**tmux-copycat is removed.** It rebound every cancel and copy key in
copy-mode-vi through an async `run-shell`, so `Escape` stopped cancelling a
mouse selection. It is unmaintained and tmux has had its search built in since
3.1 — the two binds above are the useful half of it, on native search.

```
tmux/variant                # which status variant is active
tmux/variant segment        # joined segments, rounded joins  (current)
tmux/variant dots           # page-indicator dots, only the current window named
tmux/variant pill           # rounded capsules
tmux/variant minimal        # no fills at all
```

### Sessions survive a reboot

tmux-continuum saves the layout every **5 minutes** and restores it when the
server starts. A save identical to the previous one is thrown away, so an idle
machine costs nothing. Saves live in `~/.local/share/tmux/resurrect/`, and
`last` points at the one that gets restored.

| Keys | Does |
|---|---|
| `prefix` `C-s` | save now |
| `prefix` `C-r` | restore from `last` |

`tmux/resurrect-guard` keeps `last` honest. A save taken while the server is
going down comes out **empty**. resurrect linked that empty file as `last`, and
the next boot restored nothing. That is how every session vanished on
2026-09-12. The guard runs after every save, before every restore and at config
load. It moves empty saves to `~/.local/share/tmux/resurrect-empty/` (they are
never deleted) and relinks `last` to the newest save that has panes in it.

If sessions are ever missing, check `readlink ~/.local/share/tmux/resurrect/last`
and the timestamps beside it, then `prefix` `C-r`.

---

## WhatsApp

`wa` is a terminal WhatsApp client in `whatsapp/`, driven by vim keys. It is a
compiled Go binary rather than a script, so it goes on PATH through its own
Makefile rather than through `scripts/link-bin`:

```
cd whatsapp && ./install.sh       # installs Go and wacli if missing, then wa
cd whatsapp && ./install.sh --check   # report what is missing, change nothing
cd whatsapp && ./install.sh --headless  # a server: skip clipboard and xdg-utils
cd whatsapp && make install       # just build and install, nothing else
```

On another machine, with no checkout:

```
go install github.com/UchaBokeria/dotfiles/whatsapp/cmd/wa@latest
curl -fsSL https://raw.githubusercontent.com/UchaBokeria/dotfiles/nuc/whatsapp/install.sh | bash
```

`install.sh` handles the parts that otherwise bite: a distribution whose
package manager is not apt, a Go too old to build the module, wacli missing
(fetched from its published binaries, checksum verified), a headless server
where a clipboard helper would only pull in X11, and adding `~/.local/bin` to
bash, zsh *and* fish rather than only the shell you happened to run it from.

It runs on a headless Ubuntu box as it does on Arch: pure Go, `CGO_ENABLED=0`,
no desktop. `ffmpeg` is the one optional program worth having — without it a
video shows no frame and a voice note no waveform.

It needs [wacli](https://wacli.sh) 0.18+, already authenticated. `wa doctor`
says what it can see; `wa` on its own opens the client.

| Keys | Does |
|---|---|
| `Tab` | move between the conversation and the input box |
| `S-Tab` | cycle all three sections: list, conversation, input |
| `i` | type — the search box on the left, the message composer on the right |
| `Escape` | leave insert; again to leave the draft |
| `Enter` | open a chat, or send the message |
| `j` `k` `gg` `G` `C-d` `C-u` | move |
| `/` `n` `N` | search inside the open conversation |
| `Space` `Space` | jump to a chat by name |
| `Space` `i` | toggle the results list; `Space` `i` `n` walks it |
| `Space` `.` | context menu for whatever has focus |
| `r` | reply to the selected message |
| `Y` | copy the selected message |
| `Space` `e` `w` | react, forward |
| `Space` `d` `D` | download this attachment, or every one in the chat |
| `Space` `u` | browse for a file to attach — the paperclip by the prompt does it too |
| `Space` `A` | attach by typing the path — `:attach <path>` |
| `w` `b` `e` `0` `$` | with the input focused: move through the draft, not the chat |
| `C-a` `C-e` `M-b` `M-f` `C-k` | while typing: the readline keys |
| `C-v` | paste: a picture attaches, text types |
| `Space` `o` | open or play it — Cine for video, mpv in the background for sound, the desktop otherwise |
| `Space` `M` `P` | what media this chat holds; inline previews on or off |
| — | attachments up to `media.auto_download` (2MB) fetch themselves |
| — | photographs draw as pixels in kitty, ghostty and wezterm |
| — | press the leader and pause: what may follow appears; `<BS>` back, `<Esc>` out |
| `Space` `?` | every binding, scrollable — `q` or `Escape` closes it |
| `Space` then `Backspace` | the whole top level: what j, k, Tab and the ctrl keys do |
| `C-^` | back to the last chat |
| `C-v` | mark chats, contacts or messages; the next action works on all of them |
| `C-v` `C-n` `C-Down` in the input | column select, a cursor per occurrence, a cursor per line |
| `Space` `f` … | find messages, attachments, pictures, video, docs, links, starred |
| `Space` `C` | the profile: counts, links, media by kind, how far back it goes |
| `Space` `g` … | the chat drawer: favourite, export, clear, archive, mute, delete |
| `Space` `n` … | contacts: address book, rename, tag, add, forget |
| `:lock set` | choose a password from inside wa; `Space` `l` locks the screen |
| `u` | undo the last archive, pin, mute or read |
| `ZZ` | quit |

The look follows the rest of the rice: the same Nerd Font half-circle pills tmux
and waybar use, icons instead of words, spacing from one scale, colours from
the generated `whatsapp/theme.toml` (linked to `~/.config/wa/theme.toml`).
Everything is configuration and applies on `:reload`:

```toml
[ui]
shape = "pill"          # pill, rounded, square
icon_set = "nerd"       # nerd, unicode, ascii
bubble_edges = "half"   # half, ends, all
[ui.layout]
margin = 1
gap = 2
list_rows = 2
[icons]
pin = ""                # any single icon, by name
[theme.colors]
accent = "#AA9B75"      # any single palette role
```

`./install.sh` installs JetBrainsMono Nerd Font when no Nerd Font is present.

The mouse works throughout: left click selects, right click opens the same
context menu WhatsApp shows, dragging selects text and copies it on release
(through `wl-copy`, falling back to OSC 52), and the wheel scrolls whichever
pane the pointer is over.

Pixel-accurate pictures need `set -g allow-passthrough on` in tmux — it is in
`tmux.conf.local` — because kitty's graphics protocol travels in an escape tmux
does not otherwise forward. Without it wa falls back to half blocks.

`wa doctor` reports what it can see, the media cache, and how many of
WhatsApp's newer `@lid` addresses it folded onto phone numbers — without that
folding one person shows up as two chats, each with half the conversation.

URLs are clickable, through OSC 8. A link too long for the bubble wraps but
stays one link, so either half opens the whole address; tmux forwards the
sequence from 3.4 onwards, and a terminal that ignores it just shows the text.
The message context menu lists each link in the message to open or copy.
`ui.links = false` turns it off.

```
:media                      # what attachments this chat holds
:download all               # fetch every attachment in this chat
:retry                      # expired media: ask the phone to upload it again
:w  :wq  :x                 # send the draft; send and quit
:arch                       # any unambiguous abbreviation works
:attach ~/photo.jpg         # send a file; the draft becomes its caption
:detach                     # take the last attachment back off
:preview                    # inline previews on or off
:grep deploy the nuc        # search every conversation into the results list
:filter unread              # narrow the chat list
:chat Team                  # open a chat by name
:set ui.list_width=40       # change a setting for this session
:set! ui.list_width=40      # and keep it
:map n <C-p> picker.chats   # rebind a key now
:actions                    # everything that can be bound
:revoke                     # unsend the selected message
```

The draft is a real vim buffer, one per chat with its own undo history, so
`ciw`, `daw`, `u` and macros work while composing. **`u` never unsends** — only
`:revoke` does, and only your own messages.

Images, video frames and text documents are drawn inside the conversation with
half-block characters, which works in tmux and over ssh — kitty's graphics
protocol would need `set -g allow-passthrough on`. Nothing is downloaded
automatically: `Space` `d` fetches one, `:download all` fetches the chat.

Pinning, muting, archiving, deleting and downloading all need wacli's store
lock, which the background sync holds. `wa` stops it, does the work and starts
it again, so those take a few seconds and say so in the status line. Sending
and reacting are delegated to the running sync and are immediate.

Settings live in `~/.config/wa/config.toml`, which is watched: saving it
re-applies without a restart. `:set!` writes to `overrides.toml` beside it
rather than editing the file you wrote by hand. `blackwall-theme wa` regenerates
the palette, so a wallpaper change re-themes the client with everything else.

`wa lock set` puts a password in front of the interface. It hides the interface
only — it does not encrypt wacli's message store, which stays readable on disk.

---

## ArchPilot

`SUPER+~` toggles the assistant window; `archpilot/README.md` documents all of
it. What is new is which engine answers.

**Ask** changes nothing, **Bypass** runs commands without asking (only deleting
asks), **Act** asks before anything that cannot be undone. `shift+tab` steps
through them. On Codex and opencode Bypass has no question before deleting.

It can look at your screen. Talk about "my screen", "this window" or how
something looks and it takes the picture itself, without its own window in it;
`:screen` attaches one by hand.

`:translate` (or "translate this") translates the selected text, `:translate German`
picks the language. The answer is on the clipboard too.

### This laptop, Claude, Codex or opencode

Under the line you type in, the name after the modes opens a menu: who answers,
the model, and how long it thinks. `ctrl+alt+tab` or `:engine local|claude|codex|opencode`
does the same.

**This laptop** is the local AI (`~/ai`). It uses the Qwen that was used last in
the terminal or in Open WebUI, so asking here never swaps the model. The chats are
shared: they show up in Open WebUI and in `ai --list`, and `ctrl+h` here finds
theirs while Open WebUI runs. `:chats` shows only those and starts it.

The chat stays where it is. The engine you switch to is handed a short replay
of the turns it missed, and the model resets to that engine's default, so
`ctrl+tab` on Codex cycles Codex's own model list. New chats and new tabs open
on the engine you picked last.

Codex's modes are its sandbox: **ask** is read-only, **action** may write
inside the session's folder and has no approval prompt (the Claude side keeps
its PreToolUse gate). Pick a Codex chat up in a terminal with
`codex resume <thread>`.

If Codex is signed out the widget says so and offers the fix, `codex login`.

opencode's **ask** can only read, search and browse. Its **action** follows
your own `opencode.json` permissions, with no approval prompt from ArchPilot.
`ctrl+tab` cycles `default` plus the favourites and recent models from
opencode's own picker.

A Claude chat left idle for ten minutes drops its background process to save
battery; the next prompt carries on where it was. `[session]
idle_stop_minutes = 0` in `~/.config/archpilot/config.toml` keeps it.

---

## Theming

One generator feeds every surface. Change the wallpaper and the whole rice
follows — bar, launcher, notifications, terminal, GTK, Qt, Spotify, nvim, tmux.

```
setwall ~/path/to/image.jpg   # wallpaper + re-theme everything
blackwall-theme               # re-derive tokens without changing wallpaper
blackwall-theme --list        # every target and where it is written
blackwall-theme --check       # audit hand-written files against the radius scale
blackwall-theme --explain IMG # what a wallpaper does to readability; applies nothing
theme/run-tests               # the token system, the scripts, the tmux guard
```

**Windows that something opens**: a browser started from a terminal or another program, or a page
that opens a window, floats in the middle; a sign-in is small and stays on top. What you start
yourself (launcher, keys) and editors take their place in the row. SUPER+V puts any window there.
Files, pictures, video and music (Thunar, gThumb, Cine, mpv, G4Music) always float in the middle, whoever opens them.

**Several screens**: panels, launcher, menus, the volume display and new windows come on the screen with the pointer. A click on
another screen's bar moves an open panel there.

**Own colours**: Settings, Look, Colours. "From the wallpaper" is on by default. Choosing any
colour (accent, background, text, the six of the terminal) switches it off, and that colour
replaces the wallpaper's in every program; what is not chosen stays the wallpaper's. The next
wallpaper you choose brings its own colours again; yours are remembered for the next time the
switch goes off. A colour too dark to read is lightened, a light background is darkened.
`setwall --colours` applies them again without touching the wallpaper.

**Never hardcode a colour, radius or gap in a surface's config.** Edit
`theme/blackwall_theme/tokens.py` and re-run the generator.

### Readability

wallust promises nothing about contrast, so every palette passes through
`theme/blackwall_theme/repair.py` before any surface sees it. It keeps main text
at 7:1, the terminal's normal colours at 4.5:1 and dim text at 3:1, keeps the
background dark, and makes sure red, green and yellow still mean something. A
palette that already does all that is used exactly as wallust made it.

Terminals are see-through, so the colours are also checked against what is
really drawn: `bg` at kitty's opacity over the blurred (hyprglass or plain)
wallpaper. There the normal colours may drop to 4.25:1 in front of its typical
part and 3.5:1 in front of its brightest 1%. When a wallpaper is so bright that no colour could manage that,
kitty, the bar or the panels are made more opaque instead: a little for white
patches under glass, more without the plugin. The bar has no glass, so it
reaches that point first; only the top of the wallpaper counts for it.

Colour 0 is ANSI "black", a fill behind other colours, and stays dark.

```
blackwall-theme --explain                 # the current wallpaper
blackwall-theme --explain some.jpg        # any other, nothing is applied
BLACKWALL_BACKDROP=blur blackwall-theme --explain some.jpg   # without the plugin
```

`setwall` runs wallust with `--skip-sequences`: otherwise wallust pushes its
unrepaired colours straight into every open terminal.

The terminal rises to more than 0.40 opacity through `background_opacity` in the
generated `kitty/colors.conf`; a kitty started before
`dynamic_background_opacity` was in `kitty.conf` picks that up when restarted.

In nvim `<leader>st` opens the theme switcher (same as `<leader>tst`, or
`:SetTheme <name>`); the choice is saved to
`~/.local/share/nvim/blackwall-theme.conf` and restored on the next start.

The scales, so the same role looks the same on every surface:

| | |
|---|---|
| radius | 22 app windows (= Hyprland `rounding`) · 18 panels · 12 rows, buttons, cards, tiles · 8 small marks · pill |
| spacing | 4 between rows · 6 between chips · 8 inside controls · 12 between sections and inside cards · 18 panel padding · 20 screen edge to panel (= `gaps_out`) |
| type | 10 · 11 · 13 body · 15 · 24, in Inter (GTK apps too: `Inter 10`) |
| states | keyboard selection = accent fill · checked or current item = accent tint + accent ring · hover = a faint tint |

Thunar has its own target. `blackwall-theme thunar` writes
`.themes/wallust/gtk-3.0/thunar.css`, and `~/.config/gtk-3.0/gtk.css` imports
it, because user CSS outranks the Sweet theme underneath. Every rule is scoped
to Thunar's main window except menus, which are styled in every GTK3 app.

---

## Liquid glass

Panels and translucent windows are real glass, not just blur. The **hyprglass**
compositor plugin treats a surface as a thick slab of glass. In the middle,
light passes almost straight through: frost and a slight dome. At the rim, the
light bends, pulls in what lies just beyond, and splits a little into colour.
A highlight catches the top edge and a shadow sits on the bottom one.

It is tuned for restraint, the way Apple's material is: desaturated, low in
contrast, with gentle refraction. The tint comes from the wallpaper like every
other colour (`glass_tint` in `tokens.py`).

```
blackwall-glass status     # Hyprland version, what is built, whether it is loaded
blackwall-glass install    # build the release made for this Hyprland, install, load
blackwall-glass off        # plain blur for this session (back at the next reload)
blackwall-glass on         # load it again, config and all
```

The plugin is rebuilt by itself after a Hyprland update. A plugin has
to be built against the exact compositor it runs in, and a mismatch is the
first thing that goes wrong with one.

| What | Where it is decided |
|---|---|
| which panels are glass | the `layers` list in `hypr/lua/glass.lua`: launcher, notifications, control centre, calendar, wifi. **Not waybar**, which stays on the compositor's blur |
| which windows are glass | kitty, Thunar and ArchPilot, tagged `hyprglass_enabled`. Opaque apps are skipped, because glass under an opaque window is GPU spent on pixels nobody sees |
| how it looks | preset `blackwall` for windows, and `blackwall_panel` for panels (more frost and less movement at the rim, so words never swim), both in `glass.lua` |
| never glass | Cine, mpv, vlc, gThumb, and anything fullscreen |

`mask_threshold` (0.45) is the knob to know about. Pixels fainter than it get
no glass. Shadows count as content, so without the threshold a panel with a
drop shadow gets a glass rectangle around the shadow's whole box.

Try a preset on the focused window without editing anything. The tag toggles,
so running the same line twice puts it back:

```
hyprctl dispatch 'hl.dsp.window.tag({ tag = "hyprglass_preset_subtle" })'
hyprctl dispatch 'hl.dsp.window.tag({ tag = "hyprglass_disabled" })'
```

Without the plugin installed, `glass.lua` does nothing and the blur in
`rules.lua` takes over, so a fresh machine still boots into a working rice.
Read the two Lua traps under **The Hyprland config, in Lua** before changing
how the plugin is loaded. Getting that wrong once took the whole session down.

---


### If the glass is gone after a reboot

`hyprctl plugin list` says `no plugins loaded`, and `hyprctl plugin load` on
the file says why:

```
libaquamarine.so.13: cannot open shared object file
```

The plugin is built against the exact libraries Hyprland was built with. On
2026-09-18 pacman moved aquamarine from `.so.13` to `.so.14` and rebuilt
Hyprland as `0.56.2-3` — **the version string did not change**, so nothing
that compares versions noticed. The running compositor kept the old library in
memory, and the glass disappeared at the next reboot, three days later.

It fixes itself now: `blackwall-glass.path` notices the update and runs
`blackwall-glass keep`, which rebuilds the plugin right away, so the next login
already has one that fits. Login checks again in case that did not happen. It
builds only the plugin commit listed for that Hyprland in
`hypr/hyprglass.pins`. When a new Hyprland is not listed there, it asks you to
run `blackwall-glass install`, which takes the newest release and lists it. By hand it is `blackwall-glass install`, and
`blackwall-glass status` says whether the plugin fits.

### If the glass stops working (a trap)

A window rule that applies a **tag** on a condition that comes and goes never
takes it off again. `glass.lua` used to carry

```lua
hl.window_rule({ match = { fullscreen = true }, tag = "+hyprglass_disabled" })
```

so every window that was ever fullscreened kept `hyprglass_disabled` for the
rest of its life. The effect does not break — it retreats, window by window,
over a session. Caught with:

```fish
hyprctl clients -j | jq -r '.[] | "\(.class) fullscreen=\(.fullscreen) \(.tags)"'
```

`kitty` was carrying both tags at `fullscreen=0`; the browser next to it had
been fullscreen for one video. **Tags are identity, not state.**

Two things that will mislead you while fixing it: a rule-applied tag (the `*`
suffix) is **not** dropped by `hyprctl reload`, and `hl.dsp.window.tag({ tag =
"-hyprglass_disabled", ... })` returns `ok` while changing nothing. The window
has to be re-mapped. So test the fix by opening a **new** window and reading
its tags — not by looking at the ones already open.
## Installing on a new machine

```
git clone -b nuc <remote> ~/.config/.dotfiles/blackwall
cd ~/.config/.dotfiles/blackwall
./install              # probe, ask, show the whole plan, then do it
./install --dry-run    # the same screens, nothing changed
./install --restore    # undo the last run: originals back, added files removed
```

`./install` is only a doorway: it refuses root, offers to install `rust` if
cargo is missing, asks for sudo **once** in a normal terminal (a keep-alive
stops a long pacman run from asking again), builds `installer/` and hands over
to the TUI.

| Screen | What happens there |
|---|---|
| preflight | Arch, network, AUR helper, graphical session, sudo — and a red list if this clone is missing files the catalogue expects |
| what to install | the required core, fonts and theming are locked on; tick optional groups with space |
| a few questions | the four things the machine cannot answer (below) |
| first wallpaper | the whole palette is derived from this one image |
| the plan | everything that will happen, with what is already true greyed out. **space** takes an item out; files in the way are counted in the footer and will be moved to a backup |
| output | live log and progress |
| done | failures, where the backup went, and what waits for the first login |

Nothing is assumed. Every package is checked with pacman, every link against
the filesystem, every step against its own check command, and every
gsettings/xfconf value by reading the value back out of the tool, so running it
again on a half-installed machine proposes only what is left.

`--restore` is the whole undo, not half of it: originals that were moved aside
go back, and the links and copies the run *added* where nothing had been are
removed again — but only where they are still exactly what the installer left,
so a file you have since edited stays and is named in the output.

**Credentials are asked for, never shipped.** A question marked `secret` is
shown masked, kept out of every step's environment, and never put in a command
line — the installer runs that question's own `apply` with the value on
**stdin**, so it appears neither in `ps` nor in the log. Leave one empty and
nothing is written. Today that is the opencode API key (stored as a fish
universal variable, in `~/.config/fish` and not in this repo) and the WhatsApp
pairing, which cannot be copied between machines at all. A scripted install can
export the variable instead of typing it; it still goes in through stdin.

Nothing secret is in the repo, and `theme/run-tests` fails if that changes: one
test refuses tracked filenames that look like key material (`*.pem`, `*.key`,
`.env`, `id_rsa`, `auth.json`…) and another greps every tracked file for
private-key headers, `sk-`/`ghp_`/`AKIA`/`xox` tokens and `sshpass -p`. That
test exists because `~/.config/opencode` is a symlink into this repo, so
whatever opencode writes there lands in `git add -A` — which is exactly how an
RSA private key for its browser extension reached a commit once.

**What it asks.** Everything answerable by looking is detected, so this screen
is usually four lines and an enter. What is left is in
`installer/data/questions.toml`: the **modifier key** every binding hangs off,
the **VA-API driver** (detected from lspci), whether to **update the system
first**, and whether to make fish the **login shell**. Each answer is exported
to every step as an environment variable.

The first two end up in **`hypr/lua/machine.lua`**, which is gitignored and
written per machine. `hypr/lua/hyprland.lua` defines a `BLACKWALL` table of
this repo's defaults and then `pcall(require, "machine")`, so anything the file
sets wins — the modifier, the terminal, monitors, and an `extra_binds` function
called after `keybinds.lua` so its bindings override the standard ones. This is
the file that used to be hand-edited on each box and lost on every clone;
`hypr/lua/machine.lua.example` is the tracked template.

**The AUR is not a guarantee.** A real install on a bare Arch container caught
the AUR package `wallust` failing its own checksum - upstream replaced the
3.5.2 tarball and the PKGBUILD still pins the old sha256sum, so it cannot
build at all. wallust is what derives the whole palette, so that is the
difference between a rice and a grey one. Step `wallust-fallback` runs
`cargo install --locked wallust` — crates.io has 3.5.1, the same v3 line the
config in `wallust/` is written for — and only when the binary is genuinely
absent afterwards. Not `wallust-git`: that is the v4-alpha line, it installs
happily and then refuses the config with "use `wallust migrate`". The same shape of failure can hit
any AUR package; the pattern to copy is that step.

And AUR packages are installed **one at a time**. `yay -S a b c` builds them
all and installs them in a single transaction, so wallust failing took eww and
wlogout down with it — both had built fine, and the rice has no panels and no
power menu without them. Repository packages stay one pacman transaction,
where a missing name means the catalogue is wrong rather than somebody's
PKGBUILD being broken this week.

**It runs in two passes.** Some steps need a live Hyprland session — the
autostart, `setwall`, building the glass plugin, spicetify, the selftest — so
the first run defers them. Log in, open a terminal, run `./install` again.

What it installs is data, not code, in `installer/data/`:

| File | Holds |
|---|---|
| `packages.toml` | 22 groups, 94 required packages. Built from what the configs actually call — `pacman -Qqe` alone misses 30 packages the rice needs that are only installed here as dependencies |
| `links.toml` | every file linked or copied into place, plus gsettings/xfconf values. `home/` in the repo holds the configs that used to live only in `~/.config` |
| `steps.toml` | builds, generators and services, in order, each with a check |

Personal things — ssh config, the WhatsApp session, cloud sync targets,
the WhatsApp session — are skipped. (`scripts/c2a`, which carried plaintext
passwords, is not in the repo at all any more: it lives in `~/.local/bin` on
the one machine that uses it.) Anything moved aside goes to
`~/.local/state/blackwall/backups/<timestamp>/`.

**Undoing it.** `./install --restore` puts back everything moved aside and
removes what the run added, and `blackwall-undo` does the same in plain bash so
it still works on a machine where the Rust build is broken:

```fish
blackwall-undo                  # what backups exist
blackwall-undo --show latest    # what it would put back and remove
blackwall-undo --restore latest --dry-run
blackwall-undo --restore latest
```

A file the installer created is removed only if it is still exactly what the
installer left — a symlink still pointing at the repo, or a copy identical to
its source. Anything edited since is kept and named in the output. That is what
makes installing over somebody's existing rice safe: theirs is moved into
`~/.local/state/blackwall/backups/<timestamp>/` with its path intact, never
deleted, and one command puts it back.

**The trap that matters: a file that exists here but was never committed is
missing on every other machine.** The preflight screen lists any such file it
can see. Commit before you clone somewhere else.

---

## Remote desktop into a Blackwall machine

Install the `network` group (it carries `wayvnc`). `blackwall-autostart` then starts
wayvnc inside the running Hyprland session on a **unix socket**,
`$XDG_RUNTIME_DIR/wayvnc.sock` (mode 0700: only your account, no TCP port, so no
password is needed). From another machine, forward that socket over SSH:

```sh
ssh -N -L 5901:/run/user/1000/wayvnc.sock scriptkid@HOST   # your uid; leave running
remmina -c vnc://127.0.0.1:5901                  # or: vncviewer 127.0.0.1:5901
```

You get the real session: glass, panels, keybinds. Someone must be logged in first;
before login there is no compositor to share (the SDDM greeter is only on the console).
A headless server shows its virtual monitor size (1280x800 on the test VPS); set a
larger mode in `hypr/lua/machine.lua` if you want one.

From Windows: the same tunnel works in PowerShell (Windows ships OpenSSH), then
TigerVNC Viewer to `127.0.0.1:5901`. To keep SUPER binds without opening the Start
menu, enable Options > Input > "Pass system keys directly to server (full screen)"
and go full screen (F8 > Full screen); the Win key then reaches Hyprland, and leaving
full screen gives it back to Windows. Fn never works as a modifier: the keyboard's
firmware consumes it and no viewer can forward it.

```powershell
ssh -N -L 5901:/run/user/1000/wayvnc.sock scriptkid@HOST   # your uid on HOST
```

Between pc and g14 it is one command, or "PC desktop" in the app menu:

```sh
blackwall-remote pc
```

It opens full screen and every shortcut works on the other machine. Swipe with four
fingers to leave it running and come back; `SUPER+SHIFT+Escape` leaves full screen.
Only the brightness keys stay with the laptop.

## Pinned folders in file dialogs

```sh
blackwall-pins
```

Pins projects, the shared folder, screenshots, wallpapers and this repository in every
upload and save dialog and in Thunar. Drag a folder into Thunar's side pane for your own.

## Tailscale without sudo

`tailscale up`, `down`, `login`, `switch` and `set --exit-node=/--accept-dns=/--accept-routes=`
never ask for a password, on any account. `tailscale switch` alone lists the accounts and
asks which; part of a name is enough: `tailscale switch comics`. Everything else is the
normal program.

## Clone this machine

```sh
blackwall-clone backup --to /path/clone.tar.gpg   # old machine
./install && reboot                               # new machine, then
blackwall-clone restore /path/clone.tar.gpg       # ... and re-links
blackwall-clone reauth                            # what needs signing in again
```

## Safety net

```
scripts/blackwall-snapshot save "why"    # checkpoint the whole rice
scripts/blackwall-snapshot list
scripts/blackwall-snapshot diff          # what changed since the last save
scripts/blackwall-snapshot restore <id>  # roll back (takes its own snapshot first)
```

Covers the tracked config *and* the bits outside the repo (`~/.config/gtk-*`,
`qt6ct`, `Kvantum`).

---

## Notifications that watch things

Clicking a notification runs its action — from the popup and from the list
inside the control centre alike. Both were checked with a real pointer. It
works because every notification this rice sends names its action `default`,
which is the one swaync invokes on a click.

An action that takes a while says so. Clicking "clean up" answers immediately
with what it is about to reclaim, and the result replaces that card when it is
finished. A click that appears to do nothing gets clicked again, which is how
a cleanup ends up running twice.

**Card anatomy, floating and panel alike.** A normal card is the glass gradient
with a hairline ring and a specular hairline across the top. Critical carries
no stripe — it gets a soft bad-tinted glow bleeding in from the left edge under
a faint bad ring, which is the same signal built from the paint the rest of the
glass already uses. Corners are 36px, half the 72px minimum card height: the
same stadium proportions as the bar's capsules, but fixed, so a tall card keeps
the corner instead of ballooning into an ellipse. A card without buttons is at
least 72px tall and its text block is vertically centred in that height (swaync
centres the text box inside the content box; GTK CSS has no valign, so the
height comes from `min-height` on `.notification-content`, not on the card —
put it on the card and the text hangs from the top). With buttons the card is
just text, gap, buttons. Long bodies grow the card rather than clamping it,
because a CSS clamp on the card measures the wrong thing and overlaps text
instead of cutting it. Action buttons are short (28px) accent-labelled pills
that fill the content width: one action is full width, two or three split the
row evenly, accent-filled on hover with on-accent text. The close button is a
28px disc, 12px in from the card's right edge, centred in the first 72px of the
card and bad-tinted on its own hover. swaync keeps it in a revealer that opens
only while the pointer is over the card, so it cannot be shown at rest, and a
screenshot taken with the cursor elsewhere shows none; the text block keeps 28px
clear of it. The disc is an overlay on `.notification-background`, the card's
*parent*, not inside `.notification`, so its hover rules select through the
background node — a selector through `.notification` matches nothing. Hovering
a card in the panel brightens it (never dims it) and keeps a critical card's
glow; an icon sits flush with the text column and does not make its card taller
than the 72px floor; the pill's hover fill moves away from the label colour, so
the label stays legible on any wallpaper's accent.

**One spacing scale.** Card padding is 12px top and bottom, 18px left and right
(`s_lg` / `s_xl`) — equal on both sides; only the text block gives up another
28px at the right for the close disc. Text to buttons, button to button and card
to card are all 8px (`s_md`). The panel's own padding is 18px, the widgets inside
it are flush (swaync's default 8px margin and 8px padding on `.widget` are
zeroed), and title, DND row and card text all start 18px in. swaync adds 2px
between rows on its own, so the row padding is 3px, not 4. Popups sit 20px
(`gutter`) from the screen edge, like the panel, and take the soft shadow:
the row box clips anything bigger.

**One scrollbar.** The control centre is two nested scrolled windows, the outer
one being `.control-center` itself. The outer one ends up slightly shorter than
its content as well and grows its own bar over the list's; it is hidden with
`opacity: 0`. The list's bar is a 4px pill, faint at rest, brighter on hover.
GTK draws overlay scrollbars only while the pointer is inside the window, so a
screenshot needs the cursor over the panel.

**One card per notification.** swaync groups notifications by app by default
and draws a collapsed group as cards stacked behind each other; with two apps
repeating themselves the stacks ran into the row below and the list read as
overlapping rectangles. `notification-grouping` is `false` in
`swaync/config.json`, and the stylesheet gives a group no geometry of its own
in case it is ever turned back on. The keyboard focus ring is styled too — with
`keyboard-shortcuts` on and nothing saying otherwise, GTK drew its own yellow
dashed rectangle.

`blackwall-watch` runs read-only checks in the background and raises a
notification when something wants attention. Each one carries a default action
— clicking the card itself runs it — plus 1–2 pill buttons, drawn by swaync.
The default is the one you would want most often; the others exist so the
common follow-ups do not need a terminal.

| Check | Tier | Fires when | Click (default) | Pills |
|---|---|---|---|---|
| `disk` | 1 | root ≥85% full | runs the safe cleanup | **what's big** (`ncdu /`, or `du`), **mute 1d** |
| `units` | 1 | any failed systemd unit | `systemctl status` + `journalctl -n 30` for each | **reset** (`reset-failed`; a system unit opens a kitty for the sudo prompt), **mute** |
| `pacnew` | 1 | `.pacnew`/`.pacsave` waiting | lists them | **merge** (`sudo pacdiff`, only if pacdiff is installed), **mute 1d** |
| `desktop` | 1 | bar, panel or wallpaper died | re-runs autostart | **log** (the autostart log), **mute 1h** |
| `archpilot` | 1 | a command awaits approval | opens the widget | **mute 1h** |
| `reminders` | 1 | plans left for today | opens the calendar | **snooze 2h** |
| `updates` | 2 | ≥25 updates pending | shows the list — **never upgrades** | **AUR updates** (if `yay`/`paru`), **mute 1d** |
| `downloads` | 2 | `~/Downloads` over 5 GB | opens the folder | **what's big**, **mute 1w** |
| `gitdirty` | 2 | uncommitted work in a repo whose last commit is over a week old | shows each repo's `status -s` | **mute 2d** |
| `memory` | 3 | RAM ≥92% | `btop` (or `htop`, or `ps`) | **mute 1h** |
| `network` | 3 | no default route | `ip addr` + `ip route` | **mute 15m** |

```
blackwall-watch --list          # every check, its tier, mute and when it last fired
blackwall-watch --once          # run them all now
blackwall-watch --check disk    # one check, ignoring its cooldown and strikes (exits 0 either way)
blackwall-watch --mute units "sys:x.service user:" 1h   # silence that exact set
blackwall-watch --unmute units
TIERS="1 2" blackwall-watch     # drop the noisy tier
```

A failed condition notifies at most **three times**, spaced by its check's
cooldown, and then goes quiet until the set changes or clears. A new unit
failing, or a disk that crosses into its next tier, is a change: that fires at
once and starts the count again. Recovery clears the state, so the same failure
later is news again (every check except `units` hands back its strikes and
drops any mute but keeps its last-fired time, so one that flaps around its line
still waits out its cooldown). This is why a dead `kded6` that has been failed since last
week does not nag hourly.

What counts as "the same condition" is deliberately coarse, because a changed
message bypasses the cooldown. `disk` is keyed on a tier — warn from 85%,
critical from 95% — not on the percentage: usage that wobbles 95↔96 is one
card, going from warn to critical is a new one, and drifting back down is
silent for the rest of that episode. `memory`, `downloads` and `updates` are
keyed on a constant ("high", "big", "pending"); the card title carries the live
number. Three points of slack (`disk` 82–84%, `memory` 89–91%) keep a reading
that hovers at the line from counting as recovered and alerting again.

A probe that fails is not a recovery. A `systemctl --failed` that times out, a
`df` or `free` that prints nothing, a `du` or `git status` that hangs, a
calendar that returns garbage or a `pgrep` that errors all end the pass with
the state untouched, so a flaky bus cannot turn into a card per poll. `desktop`
and `network` also look a second time a few seconds later before alarming, so a
bar restarting for a theme change, or a route that drops while a VPN switches,
stays quiet.

**Mute** silences one exact condition — the exact unit set, the disk tier. A
mute with no duration (or `forever`) holds until that condition changes; a mute
with one (`1h`, `1d`) lapses by itself. A changed condition ignores the mute and
alerts, because it is a different problem. A mute is dropped when its
condition clears, and `--unmute` also gives a capped check its three strikes
back. Durations are `90`, `15m`, `2h`, `1d`, `1w`; anything else is refused
rather than read as "until it changes". `--list` shows which check is muted and
until when.

Every action shows a low "starting: …" notification the moment it is chosen,
and runs detached, so a long cleanup never holds up a later check. Tools an
action needs are looked up when the card is built (`command -v`) and fall back
to something that needs nothing extra.

### Reclaiming disk

```
blackwall-clean          # show what each step would free, change nothing
blackwall-clean --run    # do the safe steps
blackwall-clean --run --deep   # also drop docker images nothing references
```

Only touches things that regenerate themselves: dangling docker images,
wallust's raw image dumps, thumbnails, the yay build cache. Steps needing root
(pacman cache, journal) are printed for you to run, never executed — a cleanup
triggered from a notification must not be able to ask for your password.

---

## Panels

Three of waybar's right-hand icons open a panel each, so no one panel has to
hold everything.

| Icon | Opens |
|---|---|
| wi-fi | network, bluetooth and VPN |
| speaker | audio devices and per-app volume |
| arch | control centre |

The control centre from top to bottom: connections (the round button switches, the
words open the details) and the three switches used most; what is playing, only while
something is; brightness, sound and microphone, where the sign mutes and the button
beside it chooses the device; things to do; how the machine is doing; notifications.

### Notifications always have a picture

`scripts/notify-send` is linked as `~/.local/bin/notify-send`, so every script finds it
first. It adds a picture that fits the app or the title when the caller named none, and
then runs the real one. The rules are `TOPICS` in `scripts/blackwall_glyphs.py`, the
pictures `settings/icons`, drawn by `settings/icons/build.py`.

### Face instead of the password

```sh
blackwall-face setup            # learn your face, then switch it on
blackwall-face add              # learn it again, with glasses or other light
blackwall-face off              # password only; "forget" also deletes the face
```

For `sudo` and the lock screen, on a machine with an
infrared camera. Look at it and nod. For `sudo` a window then shows the command
with Allow (click it) and Cancel, so no program becomes root just because you sit there.
The password always works too; over ssh, with the lid closed and for the disk
after a restart it is the only way.

### Heat, fans and alarms

The battery panel shows the processor, graphics, SSD and fans; a click opens Settings,
Sensors: everything the machine measures, live, with the lowest and highest since it was
opened. The RTX shows up only while something uses it.

A message that stays until it is closed, also in Do Not Disturb: processor or Radeon at
97 °C for 20 seconds (their limit is 100), RTX at 87 °C (it slows down at 89, switches off
at 92), SSD at 84 °C, less than 7% of the memory left. The same one comes again after half an
hour at the earliest. As long as it lasts there is also a red badge in the bar; a click opens
the sensors. High and critical values carry a badge on the page and in the battery panel too.

The **i** beside a value says what is normal, from where on it is critical and what to try.

The laptop's fans follow the processor and graphics chips only. While it charges and does
little, the chips stay cool, the fans stay off and the case still gets warm from the battery
and the charging electronics. Settings, Sensors, Fans (or Performance), **Soft** keeps the two outer fans
turning at their slowest instead (2400 rpm); it is remembered for the mode it was set in.
Pointing at the fans in the battery panel says which one is on.

### Network

Every row is a control, not a readout.

Settings, Network has the same and more room: Tailscale accounts, the way out to the
internet through another machine, WireGuard and Fortinet.

### Audio

The two sliders you reach for constantly stay in the control centre. This panel
holds what you only occasionally need: which output, which input, and which app
is too loud. Per-app volume is the half of pavucontrol anyone actually opens it
for — one app being loud is not a reason to turn everything down.

## Control centre

Waybar's arch icon (far right) opens it. `~/.config/eww/scripts/toggle control_center`.

Network lives in its own panel now (see above); this leaves the control
centre as audio, system, quick actions and notification history. On a laptop
the battery has its own panel too, under its icon in the bar.

**The network panel** — every row is a control, not a readout:

| Row | Left pill | Body |
|---|---|---|
| wi-fi | toggles the radio | expands nearby networks — click one to connect |
| ethernet | — | shows link state |
| tailscale | `tailscale up`/`down` | shows your tailnet IP and peer count |
| bluetooth | powers the adapter | expands known devices — click to connect/disconnect |

Connecting to a locked network asks for the password in a rofi prompt only if
the saved profile fails, so rejoining a known network is one click.

**Audio pane** — the speaker/mic glyph is a **mute button**, the level is a
slider, and the device name on the right expands a picker.

| Keys | Does |
|---|---|
| `SUPER+A` | choose an output device |
| `SUPER+SHIFT+A` | choose an input device |

```
blackwall-audio status      # level, mute and device for both directions
blackwall-audio sinks       # output devices, as JSON
blackwall-audio mute-sink
blackwall-audio set-sink NAME
```

Switching a device also **moves anything already playing** onto it. pactl's
`set-default-sink` alone only affects streams that start afterwards, so without
that step music keeps coming out of the old device after you "switched".

The icon follows *silence*, not the mute flag: a sink at 0% with mute unset
sounds exactly like a muted one, so both show the crossed-out speaker.

**Inputs on this machine:** there is no microphone. The only source is
`internal_monitor`, a loopback of the HDMI output, and the picker labels it
`loopback` so it is not mistaken for a mic.

**System pane** — CPU, RAM, disk and network as gauges. Disk turns amber past 85%.

**Notification history** — every notification, with a relative time and a dot
coloured by urgency (grey low, blue normal, red critical). `clear` empties it.

```
blackwall-notify history 40    # newest first, as JSON
blackwall-notify count
blackwall-notify clear
```

**swaync is the notification daemon** (mako is masked; undo with
`systemctl --user unmask mako.service`). It draws real action buttons, which
mako could not — mako rendered a notification's actions as click targets on
the notification itself, so one offering three actions had one usable one.

Each row in the history carries a badge showing which application sent it,
tinted by urgency — critical ones are red. The glyphs are chosen in
`blackwall-notify`, not in the widget: eww has no user-defined functions, so
the alternative was a ten-branch ternary inside the markup. Adding an
application means one line in `GLYPHS` there.

| Keys | Does |
|---|---|
| `SUPER+D` | open the notification centre — do-not-disturb and
  per-application silencing live in the control centre's notification
  settings, which is where the state is visible |

```
blackwall-quiet dnd on          # and `off`, `toggle`
blackwall-quiet dnd-state
blackwall-quiet mute slack 1h   # silence one app for a while: 15m, 1h, 1d or forever
blackwall-quiet ignore slack    # drop it entirely, no history (same durations, default forever)
blackwall-quiet unmute slack
blackwall-quiet list            # what is muted, and until when (`silenced` is the JSON form)
```

**Do-not-disturb silences everything, including critical.** That is not what
swaync does on its own: its notify path computes `bypass_dnd = urgency ==
CRITICAL || hint SWAYNC_BYPASS_DND` and skips the DND check entirely when that
is true, so a critical notification (which is everything `blackwall-watch`
sends) pops while DND is on. An inhibitor does not help either — the same
computed line short-circuits before inhibitors are looked at. The enforcement
is a `muted` `notification-visibility` rule covering every urgency, applied
when the notification is parsed, *before* that bypass is consulted: the popup
is never drawn, and the notification still lands in the centre. `blackwall-quiet
dnd` writes and removes the rule alongside the setting, and `blackwall-quiet
dnd-watch` (started from `blackwall-autostart`) keeps it in step however DND
was flipped, including from swaync's own panel switch.

**A swaync crash or restart does not lose do-not-disturb.** swaync 0.12.6 has an
upstream use-after-free that segfaults it now and then (a popup removed while
the pointer is over it); systemd restarts it within about a second. Checked
live with `systemctl --user restart swaync` and with `kill -KILL`: the daemon
binds its DND property to gsettings `org.erikreider.swaync dnd-state` (dconf),
reads it back on start and writes nothing on the way up, so DND stays on, and
the `blackwall-dnd` rule is in `config.json`, which a restart does not touch.
Critical notifications stay silent across the restart. What *is* lost is the
notification-centre history (it is in memory only; `blackwall-notify`'s
recorder log keeps the record). Do not hover popups to test this: that is the
crash.

```
blackwall-quiet dnd-sync            # apply the DND silence rule to match DND now
blackwall-quiet dnd-watch           # keep it applied (runs as a daemon)
```

**`swaync-client -dn` turns do-not-disturb *on*; `-df` turns it off.** They read
like "disturb: no" and "disturb: off" and mean the opposite of that — `n` is
enable, `f` is disable. Getting this backwards inverts the whole feature while
looking correct, which it did once.

Text you type anywhere in these panels goes through **rofi**, not through the
panel itself. eww 0.5.0's `focusable` is one boolean meaning *exclusive*
keyboard interactivity on a layer surface — a panel that takes every key and
leaves no way to reach anything else, which froze the session when it was
tried — and there is no on-demand setting to ask for instead. So a text field
inside a panel renders, accepts clicks, and swallows everything you type. The
calendar's plan and note fields, the world-clock city field and the VPN
credential fields are all buttons that open a rofi prompt.

Silencing an app writes a `notification-visibility` rule into swaync's config.
Two settings that read alike:

| Setting | Effect |
|---|---|
| `muted` | not shown, but still recorded in history |
| `ignored` | dropped entirely, as if it never arrived |

blackwall uses `muted`, so a silenced app's notifications are still there to
read afterwards.

Backed by `blackwall-notifyd`, started from `hypr/configs/exec.conf`. It is a
**passive D-Bus monitor**: it logs every notification with a timestamp while
swaync receives and displays them over its own connection, unchanged. swaync
stays the notification daemon; notifyd only watches.

This exists because a daemon's own buffer holds a handful of entries, carries
no timestamps, and empties whenever it restarts — which a re-theme does. The
log keeps the last 500 in `~/.local/share/blackwall/notifications.jsonl`.

The panel itself scrolls, so adding a section later cannot push anything off
the bottom of the screen.

```
blackwall-net status        # everything as one JSON blob
blackwall-net pick-wifi     # rofi wifi picker, no panel needed
blackwall-net pick-bt       # rofi bluetooth picker
blackwall-net vpn-toggle
```

VPN and screen brightness have their own commands:

```
blackwall-vpn status            # every tunnel, as JSON
blackwall-vpn forti-toggle      # and wg-toggle, ts-toggle
blackwall-vpn-form forti        # its settings in a window; also: wg NAME
blackwall-vpn wg-edit NAME      # open a tunnel's config in $EDITOR
blackwall-vpn ts-login          # and ts-switch <profile>
blackwall-dim 60                # DDC/CI backlight, 0-100
blackwall-power mode next       # laptop: silent, balanced, turbo (Fn+F5)
blackwall-power charge 70       # laptop: stop charging at any level, 20 to 100
blackwall-power charge full     # laptop: full charge once, then the limit is back
blackwall-power awake toggle    # laptop: hold off sleep, also with the lid shut
```

"Configuration" on the fortinet tab and the pencil of a WireGuard tunnel open a
window with every setting. Saving asks for the password and goes through
`/usr/local/lib/blackwall/net-save`, which accepts a fixed list of settings and
checks each value.
`PostUp`, `PreUp`, `PostDown` and `pppd-plugin` are permanently excluded — a
wireguard config executes those as root, so a writable `PostUp` is a writable
root shell.

Tailscale's operator grant belongs to the profile it was made on. Switching
profiles loses it and logs you out of the panel's view; `sudo tailscale switch
<profile>` puts it back.

Scanning only runs while its section is open — a wifi scan is not free and
there is no reason to run one when nobody is looking at the list.

---

**Battery page** (laptop): click the battery in the Power section. The last 24
hours as a chart, what each sleep cost, and the busiest programs. Also as JSON:
`blackwall-power history`.

**Volume and brightness keys** show what they did at the bottom of the screen for
a moment (`scripts/blackwall-osd`).

**An amber pill beside the clock** means a program is using the microphone,
sharing the screen or asking for the location; point at it for the name.

While the screen is shared or recorded, notifications wait in the list and
password windows are a black box for the others. Settings, Notifications has the
switch.

## System

`SUPER+M`, "System" in the launcher or in the control centre. One window for updates,
installing and removing programs, restore, health, tools (emoji, reminders, colour
picker, web apps, the shared folder) and power. Type to search, Enter presses the
first button. Settings changes how things are; System does things.

It is also a command:

```
blackwall-system update      # Arch, AUR, rice, AI tools; snapshot first, says when to restart
blackwall-system restore     # one file, the rice, or all system files
blackwall-system install     # search, Tab picks several
blackwall-system remove      # largest first
blackwall-system health      # what is wrong, and an offer to repair it
```

"All system files" refuses when the kernel was another one at that moment: the
kernel is not part of a snapshot, so that needs the boot menu.

| Keys | Does |
|---|---|
| `SUPER+E` | emoji, copied and pasted |
| `SUPER+C` | colour of a point on the screen, copied as #rrggbb |
| `SUPER+T` | Reminders: tasks with states, steps, times and alarms. Type `20m tea`, `15:30 call`, `fri 10:00 dentist`, or choose in the picker; survives a restart |
| `SUPER+O` | text from the screen, or what a QR code says |

```
blackwall-tools reminders              # what is still to come
blackwall-tools webapp URL NAME        # a website in its own window, in the launcher
blackwall-tools webapp-remove
```

`SUPER+F` opens on SSH and has four tabs: Apps, Files, SSH, Windows. Files starts in the home folder. `ALT+H` and `ALT+L` change the tab.
Files: `../` is the first row, typing searches every file (`CTRL+G`: only this folder).
SSH: the servers of `~/.ssh/config`; Enter connects in a terminal without tmux, `CTRL+N`
adds one, a right click changes or deletes it. `ssh ALIAS` with Tab works in any terminal,
and a password is asked in a window that can remember it (`blackwall-ssh`).

System (`SUPER+M`), Programs: installing, removing and updating on one page. Typing
suggests at once and Tab completes; a click picks several, and the bar below installs or
removes them. Health shows the numbers of the machine and what can be cleaned.

A right click on a button of the control center opens its settings.

Without a time it is a task that waits in the list. A task has a state (To do, Doing, Waiting,
Done; click the badge to change it) and can have steps: **Add a step**, Enter for the next one,
Ctrl+Enter saves. The picker and the alarm below belong to the line with the cursor, so every
step can have its own. The picker is a month and two wheels; choosing in it gives the line a
time, the switch above takes it away. The field under it takes the time as text: `14:30`, `1430`,
`9`, `20m`, `fri 10:00`. On the right is the list, with All, Today, Doing and Waiting. Finished
ones stay under Done for a week. Tasks are in `~/.local/state/blackwall/tasks.json`.

A reminder that is due is a card at the bottom right, and stays in the notifications.
**Alarm** rings until it is stopped, also in Do Not Disturb, with
the bell, a Spotify song (the one playing, or a copied link) or a music file; without it,
the card stays until it is answered, or goes away by itself. In Do Not Disturb a plain
reminder is only in the list. "Choose from Spotify" opens a page with Spotify's own search and what you played and liked; a click takes the song.

A click on the notification of a screenshot opens it for drawing.

## Settings

`SUPER+CTRL+SPACE`, the cog in the control centre, or "Settings" in the launcher.
`SUPER+I` opens it on the shortcuts.

```
blackwall-settings            # last page
blackwall-settings keys       # look display windows input keys power net sound notify start all
```

- Every Hyprland option is under "Everything else"; the arrow beside a value
  puts the rice's own value back.
- Shortcuts: click one, press the new keys. The cross switches it off. A key
  that is already in use is refused, with the name of what uses it.
- A new resolution, scale or position goes back by itself after 12 seconds
  unless you press "Keep it".
- Choices live in `~/.local/state/blackwall/settings.json`, outside the repo, so
  each machine keeps its own. Delete the file and reload to start over.

**Evening colours**: Settings, Look, "By the clock". Switching by hand holds until the
next of the two times.

**Windows that stop answering**: `SUPER+CTRL+ALT+U` wakes them and writes down the state for later
(`~/.local/state/blackwall/freeze`). It closes nothing.

**Lock screen**: always English, whatever language was on. The field turns orange when Caps Lock is on.

**Move a window**: hold `SUPER` and drag, with one click or a double click. Without a key a
double click does not move it; Settings, Windows turns that on: anywhere on the window, or only
at its upper edge, and the time between the clicks. Plain double clicks and
selecting text work as before.

**Magnifier**: `SUPER+=` and `SUPER+-`, off with `SUPER+SHIFT+-`. `SUPER+SHIFT+P` keeps a
floating window on every workspace. System menu, "Make a picture or video smaller" puts
a small copy on the clipboard.

**Dictation** (`SUPER+Z`, page "Dictation"): "Set it up" installs Voxtype. A setup
you replace stays under "Recent setups" with a button to use it again.

## Calendar

The **date** half of the waybar clock opens it. Three views in one pane:

- **month** — today is ringed, the selected day filled. A day with unfinished
  plans carries an accent dot; one with a note carries an amber one.
- **picker** — click the month name. Twelve months and a decade of years, so
  jumping to next March is two clicks rather than seven presses of an arrow.
- **day** — click any date. Reminders opens beside the calendar for that day: with a time it reminds you, without one it is
  a plan to tick off. The two close together.

Unfinished plans for today raise a notification (tier 1, every 4h).

```
blackwall-cal due                      # today's unfinished plans
blackwall-cal add 2026-09-01 "text"
blackwall-cal note 2026-09-01 "text"
```

## Clocks

The **time** half of the clock opens them — the two halves finally mean
different things.

Local time large, then your zones with their offset. A zone on a different
calendar day says so (`wed · tomorrow`) rather than making you compare two
faces. `+` adds one: type a **city** and it is matched against the tz database,
so "lisbon" finds `Europe/Lisbon` without anyone memorising the area prefix.

```
blackwall-cal zone-find lisbon
blackwall-cal zone-remove Asia/Bangkok
```
---

The cities are also in Settings, Clock.

## Wallpapers

67 of them in `wallpapers/`, named for what is in them — `red-lantern-market`,
`teal-hair-hacker`, `water-town-boat`. The picker (`SUPER+U`) reads separators
as spaces, so it lists them as *"red lantern market"*.

Names that encode a **palette** rather than a picture were left alone:
`dracula`, `gruvbox-light`, `cobalt-2`, `blood-moon`, `argonaut` are all the
Arch logo, and the theme name is the only information the filename carries.

### If a wallpaper produces a colourless rice

Two guards exist, because a flat logo is not a photograph:

- **wallust** rejects images with too few distinct colours (its default
  threshold is 10; `arch-logo-dark.png` is 48 shades of near-identical grey).
  `setwall` now walks the threshold down to 5, 2, 1 before giving up, and says
  which one worked. It used to ignore the exit status entirely, so the
  wallpaper changed while the colours stayed from the previous one.
- **The accent** is checked for chroma. A greyscale image yields an accent a
  shade off the background, which makes every selected state invisible. A
  colourless accent is replaced with the fallback blue; a coloured but dim one
  is brightened, keeping its hue.

---

## Scrolling layout

Windows form one horizontal row of columns that scrolls, niri-style, instead
of subdividing the screen.

| Keys | Does |
|---|---|
| `SUPER` + scroll | move along the row |
| `SUPER+CTRL` + scroll | switch workspace (where plain `SUPER`+scroll used to) |
| `SUPER` `[` / `]` | cycle the focused column's width |
| `SUPER+C` | centre the focused column |
| `SUPER+SHIFT+G` | promote the window to the front of the row |

Widths cycle through `0.333, 0.5, 0.667, 1.0`, set in
`hypr/configs/scrolling.conf`.

### Tuning the scroll feel

Two numbers control it, and they do different jobs:

| Where | What |
|---|---|
| `animations.conf` → `windowsMove, 1, 7, bw_ease` | how long the travel takes — 7 = 700ms. Raise to slow it. |
| `scrolling.conf` → `follow_min_visible = 1.0` | when the view moves at all |

`follow_min_visible` is the one that decides whether scrolling feels
*continuous* or *steppy*. Hyprland's default of `0.4` lets a column sit 60%
off-screen and only jumps once it crosses that line, so the view catches up in
lurches. At `1.0` it keeps the focused column whole and travels on every step.

The curve `bw_ease` is generated from `tokens.py` into `configs/colors.conf`,
so the compositor and the widgets share one motion curve — change it there and
a window sliding settles like a panel opening.

**This is Hyprland's own layout, not a plugin.** Worth stating because the
obvious search leads nowhere useful: `hyprwm/hyprscrolling` does not exist, and
`dawsers/hyprscroller` — the plugin everyone links to — was abandoned in April
2025 with a final commit titled *"Last commit :-("*, well before this
compositor was built. Hyprland's plugin ABI breaks between releases, so it
would not load anyway.

### Going back to floating

`SUPER+Y`, or Settings, Windows, Arrange. Windows stand side by side in a row that
scrolls; the choice is kept in `~/.local/state/blackwall/windows.lua`, and
`hypr/lua/hardware.lua` reads it.

---

## Checking the whole rice still works

```
blackwall-selftest
```

Runs every panel script, checks the daemons are up, clicks through the
calendar and network panels with a real pointer, and confirms state changes
land in eww. 30 checks; exits non-zero if any fail.

The clicks are real ones. `tools/bwclick` drives a wlr virtual pointer,
because this machine has no uinput and Hyprland has no click dispatcher.
That distinction matters: a hover test cannot stand in for it, since GTK
delivers enter/leave to an eventbox but button-press to the button — which is
how a fix once looked verified and was not.

One thing it does that looks odd on purpose: it clicks the calendar
repeatedly until a click registers before it starts measuring. The first
click after a panel maps can land before the widget is hittable, and without
that warm-up a cold run reports failures that are only a race.

---

## Autostart

Everything the session needs is started by one idempotent script, called from
`hypr/lua/env.lua` on every config pass:

```
blackwall-autostart            start whatever is not running
blackwall-autostart --status   what is up and what is not
```

It starts only what is missing, adopts what is already running, waits for the
compositor to answer before starting Wayland clients, and holds a lock so two
passes cannot race. Both earlier shapes were wrong in opposite directions: a
plain list of `hl.exec_cmd` lines re-ran on every reload (four waybars, then
seventeen `blackwall-watch` daemons, then hundreds of each during a reload
storm), while moving that list into `hl.on("hyprland.start", …)` meant nothing
started at all when the event had already fired — the "no bar until I run
hyprctl reload" login.

The wallpaper was part of the same symptom. `hypr/scripts/last_wallpaper` read
`$(cat ~/.cache/last_wallpaper > /dev/null)`, where the redirect applies to
`cat` and not to the substitution, so the path was always empty and
`awww img ""` failed at every login — which is why the desktop came up showing
Hyprland's own default picture.

---

## Files between machines and phones

`~/Downloads/shared` is one folder on pc, blackwall and g14. The control center's
**Share** section says whether it is up to date and which way it goes:

- **both**: two ways, the normal state
- **send**: changes here go out, nothing comes in
- **get**: changes elsewhere come in, nothing goes out
- **off**: paused

**send** and **visible** are LocalSend, for phones and other people's computers on
the same network. It has to be visible only while somebody sends to this machine.

```
blackwall-share status
blackwall-share sync both|send|receive|off
blackwall-share send FILE...
blackwall-share receive on|off|toggle
```

---

## Apps and workspaces after a restart

Off until you switch it on. Suspend and lock keep everything anyway; this is
for a real restart.

```
blackwall-reopen on        # and `off`, `toggle`
blackwall-reopen status    # one line of JSON: on, saved_at, windows, apps
blackwall-reopen save      # write the snapshot now
blackwall-reopen restore --dry-run   # what would be started, starts nothing
```

While it is on, a daemon keeps a snapshot current, and the first login after a
boot puts each window back on its workspace and monitor, with its floating
state, size and fullscreen. It never does so twice per boot, or when windows are
already open. Logging out and in again restores nothing.

**What comes back.** Apps with a `.desktop` entry. Browsers reopen their own
tabs. kitty returns in its folder, attached to the same tmux session, and
tmux-continuum brings that session's panes back.

**What does not.** Programs that ran inside a terminal; extra kitty tabs and
splits (only the one in use); anything on a scratchpad (special workspace);
apps with no `.desktop` entry (a notification names them); the exact shape of
a tiled layout; groups and pinned windows; unsaved work inside any app.

A window closed less than a minute before the restart comes back: closed
windows stay in the snapshot until the desktop has been quiet that long, so
that a shutdown closing them one by one does not empty it. Closing everything
keeps the last snapshot too.

The snapshot is `~/.local/state/blackwall/session-snapshot.json` (readable by
you only), with the one before it in `session-snapshot.prev.json`. The login
run logs to `$XDG_RUNTIME_DIR/blackwall/session.log`.

---

## Scripts on PATH

`scripts/link-bin` symlinks these into `/usr/local/bin`. Until it is run they
must be called by full path.

```
sudo ~/.config/.dotfiles/blackwall/scripts/link-bin
```

Worth knowing: `setwall`, `rofi-paper` and `find_internal_audio` were once
*copied* into `/usr/bin` rather than linked, so edits in this repo had no effect
on what actually ran. `link-bin` puts links in `/usr/local/bin`, which precedes
`/usr/bin` on PATH, so it shadows those stale copies without deleting anything —
they are still there, and the `find_internal_audio` among them is the version
that printed two device ids and made every recording silent.

`c2a` is deliberately not here and not in this repo: it carries plaintext
passwords and lives in `~/.local/bin` on the one machine that uses it.

---

## The Hyprland config, in Lua

Hyprland 0.57 removes the `.conf` format. The config lives in `hypr/lua/` and
**this is what loads now**. The `.conf` is still there, untouched, as the
fallback.

Hyprland prefers `hyprland.lua` over `hyprland.conf` when both exist, so the
symlink is the whole switch:

```
rm ~/.config/hypr/hyprland.lua                                    # revert to the .conf
ln -sfn lua/hyprland.lua ~/.config/hypr/hyprland.lua              # switch back to Lua
```

Both take effect at the **next login** — a config is only read at startup, so
neither does anything to the session you are in. If a login comes up wrong,
reach a TTY with `Ctrl+Alt+F2`, run the `rm`, and log in again.

Two things nesting could not verify, so try them first after switching:
**focus by direction** (hjkl and the arrows) and **SUPER+drag** to move or
resize a window.

Check a config without loading it — this is what makes the switch safe to try:

```
Hyprland --config ~/.config/hypr/lua/hyprland.lua --verify-config
```

Careful: `--verify-config` **executes** the `exec_cmd` entries. It starts
waybar, eww and swaync while checking. Every one is single-instance guarded so
you get no duplicates, but it is not a side-effect-free check.

**`config ok` is not "it works".** It means the Lua ran without raising. A
call can be perfectly valid and still do the wrong thing — `exec_raw` is a
*shell command*, not a dispatcher, and `exec_raw("workspace 3")` parses fine
while trying to run a program called `workspace`. That silently killed 22
binds once.

To actually run it, boot Hyprland **nested**. With `WAYLAND_DISPLAY` set it
starts inside the current session as a window, with its own socket:

```
Hyprland --config ~/.config/hypr/lua/hyprland.lua      # a window, not a takeover
```

Then talk to it by setting `HYPRLAND_INSTANCE_SIGNATURE` to the new entry in
`$XDG_RUNTIME_DIR/hypr/`, and compare against the live session. Strip the
`hl.exec_cmd` lines from a copy first, or it starts a second waybar and eww.

There is a self-test that runs every dispatcher this config uses, inside a
real compositor, and reports what each one actually did:

```
WAYLAND_DISPLAY=wayland-1 Hyprland --config hypr/lua/tests/dispatch-selftest.lua
cat /tmp/bw-dispatch-selftest.txt
```

Read it knowing what it can and cannot prove. Lines showing a state change
(`HL.Workspace(1:1) -> HL.Workspace(3:3)`) are real evidence. Lines saying
`accepted` are not: with no window open, `direction = "banana"` is accepted
too. Argument validation happens at dispatch, against a target that is not
there.

It cannot test focus-by-direction, and this is not fixable. A nested
compositor never assigns itself a focused window - `hl.get_window()` stays nil
even with clients mapped inside it, through host focus, cursor entry and a
real click alike. With nothing focused, every direction reports no change,
`"banana"` included. Those binds have to be checked by using them.

One trap: **`hl.timer` crashes `--verify-config`** — the verifier has no event
loop and dumps core. So the self-test cannot be verified, only run, and a
timer must never go in the real config or the safety check stops working.

The dispatchers are documented inside the binary — the shipped default Lua
config is embedded there:

```
strings /usr/bin/Hyprland | grep '^hl\.'
```

That is where the real spellings came from: directions are `left/right/up/down`
and never `l/r/u/d`, there is no workspace dispatcher (`focus({workspace=…})`
does it), and `bindm` is `{ mouse = true }`.

**Never `rm -rf` anything under `$XDG_RUNTIME_DIR/hypr/`.** Those directories
hold the compositor's *listening* sockets. Deleting a live one leaves the
session running perfectly — windows, input and any client that already
connected keep working — while every new `hyprctl` call fails, and it cannot
be undone: the socket is still open, but an unlinked one cannot be linked back
(the fd is on procfs, the target on tmpfs, so `linkat` returns `EXDEV` even as
root). Only a restart of Hyprland brings it back. Stale directories from
exited nested instances are safe to remove, but the live one is not
distinguishable by reading `/proc/<pid>/environ` — the host's signature is not
in there.

Two traps that cost a session on 2026-09-12:

- **Top-level `hl.exec_cmd` is `exec`, not `exec-once`.** It runs again on
  every reload, and Hyprland reloads whenever a config file is saved. Every
  edit had quietly been starting another waybar. Autostart now lives in
  `hl.on("hyprland.start", function() ... end)` in `env.lua`, which fires once
  per session.
- **`hl.plugin.load(path)` is declarative**, like `plugin =` in the .conf. It
  adds the path to a list that is emptied on every reload. After the config
  runs, Hyprland loads what is listed, unloads what is not, and reloads again
  if anything changed. It must therefore be called on *every* pass. Guarding
  it with `if not hl.plugin.X` skipped it on the second pass, so the plugin was
  unloaded, then loaded again on the pass after, forever. The result was
  hundreds of reloads and about 200 waybars, and then the compositor aborted.

Dispatchers are typed — `hl.dsp.window.close()` rather than `killactive`. Where
there is no typed form (workspace switching, `layoutmsg`, groups),
`hl.dsp.exec_raw` takes the same string the `.conf` used. `colors.lua` is
generated from the same tokens as everything else; never edit it by hand.

---

## eww, and four things that cost hours

**`:onclick` goes on the button, not the eventbox around it.** An `eventbox`
with `:onclick` wrapping a plain `box` fires. The same eventbox wrapping a
`button` does not — GtkButton consumes the press before the eventbox sees it.
The button's own `:onclick` fires. What made this expensive is that hover
*does* reach the eventbox, so a hover test says the eventbox works and the
conclusion is wrong.

**A script an eww handler launches cannot call `eww update`.** eww waits for
the handler to finish; the handler waits for eww to answer. Neither times out
and nothing is logged — the click simply does nothing. Every script eww invokes
re-execs itself detached first:

```bash
if [[ "${BW_DETACHED:-}" != 1 ]]; then
    BW_DETACHED=1 setsid "$(readlink -f "$0")" "$@" >/dev/null 2>&1 &
    exit 0
fi
```

**`:focusable true` on a layer-shell window freezes the session.** It requests
exclusive keyboard interactivity, and a panel that takes every key leaves no
way to reach anything else — including whatever you would use to close it.

**Polls cannot read variables.** `defpoll` has no access to eww state at all, so
anything derived from state has to be *pushed* in by a script rather than
polled. `:visible` is also unreliable on boxes; a `for` over a list that is
empty or has one element is the only conditional rendering that behaves.

---

## Testing that a click actually works

There is no uinput module on this machine and Hyprland has no click dispatcher,
so nothing could press a button to check a fix. `tools/bwclick` is a small
wlr-virtual-pointer client that can:

```
bwclick X Y          # click at an absolute position
bwclick X Y W H      # click the centre of a rectangle
```

Combined with `hyprctl layers` to find a panel's geometry, this turns "I think
that works now" into something you can run. Several fixes that were asserted
and shipped did not work; this is how that stopped.

---

## `eww reload` keeps the old config when the new one is broken (a trap)

A yuck file with one paren too many does not produce an error you will see.
`eww reload` reports success, the daemon keeps serving the **last config that
parsed**, and every edit after that silently does nothing — you change a
widget, reload, screenshot, and see the old one, over and over.

What surfaces it:

```
eww open <window>     # "No window named 'x' exists in config"
```

That message means the config failed to load, not that the window is missing.
To check a file directly:

```
python3 -c "s=open('widgets/…/net.yuck').read(); print(s.count('('), s.count(')'))"
```

Widget definitions also do not always come back on `eww reload`. When a change
refuses to appear and the parens balance, restart the daemon:

```
eww kill && eww daemon
```

---

## A wrapped label that truncates anyway (a trap)

`:wrap true` on an eww label is not enough. `show-truncated` defaults to on
and sets Pango's ellipsize, which wins over wrapping — so a long hint renders
as one clipped line ending in `…` no matter how much width it has. Both must
be set:

```lisp
(label :xalign 0 :hexpand true :wrap true :show-truncated false :text "…")
```

Things that look like the fix and are not: `:hexpand true` alone, `:width N`,
and `:limit-width N` — the last one makes it worse, because that is the
property that turns ellipsize *on*.

---

## Styling text inside buttons (a trap)

`eww.scss` opens with `* { all: unset; font-family: $font_ui; color: $fg; }`.
That sets font and colour **directly on every element**, including the label
eww creates inside a `(button ... "text")`. A directly-set value beats an
inherited one, so a rule on the button never reaches its own text — the button
gets the background, the text keeps the default.

Any rule changing a button's font or colour must name the label too:

```scss
.thing, .thing label { color: $faint; }
```

This bit twice: the audio icons and the calendar's out-of-month days both
looked styled in the stylesheet and rendered unstyled on screen.

Icons additionally need the icon family, via the `$font_icon` token:

```scss
.thing, .thing label { font-family: $font_icon; }
```

Two things bite here:

1. `* { font-family: $font_ui }` in `eww.scss` sets the family *directly* on
   every label. A directly-set value beats an inherited one, so putting an icon
   font on a parent button does nothing to the label inside it.
2. `$font_icon` is `"Symbols Nerd Font"` and nothing else. Asking GTK for
   `"JetBrainsMono Nerd Font"` renders **different symbols** at the same
   codepoints, reproducibly, even though every Nerd Font file on disk contains
   the right glyph when rendered directly. Why is not understood. Use the
   family that works.

Diagnosing this: render the codepoint straight from the `.ttf` with PIL to
learn what it *should* look like. `fc-list :charset=…` only proves a font
*contains* a glyph, never that Pango will reach that font.

---

## Rebuild the server anywhere

`blackwall-restore` rebuilds the Blackwall server from the restic backup on the
Hetzner Storage Box. It asks for exactly two secrets (the Storage Box user and
the restic password), shows the Storage Box host-key fingerprint before it
trusts it, and logs to `/var/log/blackwall-restore.log`. Run it as root.

```
blackwall-restore --from-rescue /dev/vda    # provider rescue system: wipes the disk, installs Arch, restores on first boot
blackwall-restore --in-place                # already-running Arch image: no partitioning, restore now
blackwall-restore --in-place --dry-run      # print the plan, run nothing
```

Extra flags: `--snapshot ID` (not the newest), `--yes` (skip confirmations),
`--no-reboot` (stop before the final reboot). `--from-rescue` refuses a disk
that has mounted partitions or that the rescue system booted from, and asks you
to type the disk name unless `--yes`. After the restore it runs the cloud repo's
`server/apply` and the rice `./install --profile server`.
