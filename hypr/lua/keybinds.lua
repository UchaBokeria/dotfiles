-- Keybinds.
--
-- Everything is a typed dispatcher. There is no generic escape hatch:
-- `hl.dsp.exec_raw` is NOT one - it runs a shell command, exactly like
-- exec_cmd. An earlier version of this file used it as though it took a
-- dispatcher line, so `exec_raw("workspace 3")` tried to run a program called
-- `workspace` and 22 binds silently did nothing. `--verify-config` accepts it
-- happily, because it is a valid call; only running it shows the difference.
--
-- Two more things the .conf spelling does not survive:
--   * directions are left/right/up/down, never l/r/u/d
--   * there is no "workspace" dispatcher - switching is focus({workspace=...})

local B     = rawget(_G, "BLACKWALL") or {}
local SUPER = B.mod or "SUPER"
-- Built from $HOME, not spelled out: these paths used to start with
-- /home/scriptkid, which made every keybind below a no-op for anyone else who
-- installed the rice.
local home  = os.getenv("HOME") or ""
local bw    = home .. "/.config/.dotfiles/blackwall"
local rofi  = home .. "/.config/rofi/blackwall/launch"

local terminal    = B.terminal or "kitty"
local fileManager = B.file_manager or "thunar"
local shot        = bw .. "/scripts/blackwall-shot"
local audio       = bw .. "/scripts/blackwall-audio"
local quiet       = bw .. "/scripts/blackwall-quiet"

local function run(cmd) return hl.dsp.exec_cmd(cmd) end
local function ws(v)    return hl.dsp.focus({ workspace = tostring(v) }) end
local function tows(v)  return hl.dsp.window.move({ workspace = tostring(v) }) end

-- ---- launching -----------------------------------------------------------
hl.bind(SUPER .. " + return",         run(terminal))
hl.bind(SUPER .. " + SHIFT + return", run("env START_TMUX=0 " .. terminal))
hl.bind(SUPER .. " + R", run(rofi .. " grid"))
hl.bind(SUPER .. " + F", run(rofi .. " list -show ssh -filebrowser-directory ~"))
hl.bind(SUPER .. " + SHIFT + F", run(fileManager))
hl.bind(SUPER .. " + U", run(bw .. "/scripts/rofi-paper"))
hl.bind(SUPER .. " + SHIFT + Q", run(home .. "/.config/wlogout/launch"))
hl.bind(SUPER .. " + CTRL + Q", run("~/.config/.dotfiles/blackwall/scripts/blackwall-lock"))
-- Windows that stopped answering. In every mode, or it would not help when a mode is what hangs.
hl.bind(SUPER .. " + CTRL + ALT + U", run("~/.config/.dotfiles/blackwall/scripts/blackwall-unfreeze"), { submap_universal = true })
hl.bind(SUPER .. " + CTRL + SPACE",
    run(bw .. "/scripts/blackwall-settings"))
hl.bind(SUPER .. " + I", run(bw .. "/scripts/blackwall-settings keys"))
hl.bind(SUPER .. " + X", run(bw .. "/scripts/blackwall-captions"))
hl.bind(SUPER .. " + Z", run(bw .. "/scripts/blackwall-voice down"))
hl.bind(SUPER .. " + Z", run(bw .. "/scripts/blackwall-voice up"), { release = true })
hl.bind(SUPER .. " + M", run(bw .. "/scripts/blackwall-menu"))
hl.bind(SUPER .. " + E", run(bw .. "/scripts/blackwall-tools emoji"))
hl.bind(SUPER .. " + C", run(bw .. "/scripts/blackwall-tools colour"))
hl.bind(SUPER .. " + T", run(bw .. "/scripts/blackwall-reminders"))
hl.bind("CTRL + ALT + K", run("hyprctl switchxkblayout current next"))

-- ---- windows -------------------------------------------------------------
hl.bind(SUPER .. " + W", hl.dsp.window.close())
hl.bind(SUPER .. " + B", hl.dsp.window.fullscreen({ action = "toggle", mode = "fullscreen" }))
-- Float or tile the focused window. In the scrolling layout a bare
-- float-toggle looked dead: the window floats at its full column size and over
-- the same spot, so nothing seems to move. So on the way to floating we shrink
-- it to a centred panel; on the way back to tiling the layout reclaims it.
hl.bind(SUPER .. " + V", function()
    local w = hl.get_active_window()
    if not w then return end
    local who = "address:" .. tostring(w.address)
    if w.floating then
        hl.dispatch(hl.dsp.window.float({ action = "disable", window = who }))
        return
    end
    hl.dispatch(hl.dsp.window.float({ action = "enable", window = who }))
    local screen = hl.get_active_monitor()
    if screen then
        local wide = math.floor(screen.width / screen.scale * 0.6)
        local high = math.floor(screen.height / screen.scale * 0.6)
        hl.dispatch(hl.dsp.window.resize({ x = wide, y = high, relative = false, window = who }))
    end
    hl.dispatch(hl.dsp.window.center({ window = who }))
end)
hl.bind(SUPER .. " + P", hl.dsp.window.pseudo())
hl.bind(SUPER .. " + SHIFT + P", hl.dsp.window.pin())       -- on every workspace; floating ones only

-- Magnifier around the pointer.
local function zoom(by)
    return function()
        local now = tonumber(hl.get_config("cursor.zoom_factor")) or 1
        hl.config({ cursor = { zoom_factor = math.min(8, math.max(1, by == 0 and 1 or now * by)) } })
    end
end
hl.bind(SUPER .. " + equal", zoom(1.25),       { repeating = true })
hl.bind(SUPER .. " + minus", zoom(0.8),        { repeating = true })
hl.bind(SUPER .. " + SHIFT + minus", zoom(0))
hl.bind(SUPER .. " + G", hl.dsp.group.toggle())
hl.bind(SUPER .. " + SHIFT + space", hl.dsp.group.next())
hl.bind(SUPER .. " + ALT + space",   hl.dsp.group.lock({ action = "toggle" }))

hl.bind(SUPER .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(SUPER .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- ---- focus and movement --------------------------------------------------
local dirs = { h = "left", l = "right", k = "up", j = "down" }
for key, dir in pairs(dirs) do
    hl.bind(SUPER .. " + " .. key, hl.dsp.focus({ direction = dir }))
    hl.bind(SUPER .. " + SHIFT + " .. key, hl.dsp.window.move({ direction = dir }), { release = true })
end
local arrows = { left = "left", right = "right", up = "up", down = "down" }
for key, dir in pairs(arrows) do
    hl.bind(SUPER .. " + " .. key, hl.dsp.focus({ direction = dir }), { release = true })
    hl.bind(SUPER .. " + SHIFT + " .. key, hl.dsp.window.move({ direction = dir }), { release = true })
    hl.bind(SUPER .. " + ALT + " .. key,
        hl.dsp.window.resize(({ left  = { x = -20, y = 0, relative = true },
                                right = { x =  20, y = 0, relative = true },
                                up    = { x = 0, y = -20, relative = true },
                                down  = { x = 0, y =  20, relative = true } })[key]),
        { repeating = true })
end
hl.bind(SUPER .. " + CTRL + h",     ws("-1"),    { release = true })
hl.bind(SUPER .. " + CTRL + l",     ws("+1"),    { release = true })
hl.bind(SUPER .. " + CTRL + left",  ws("-1"),    { release = true })
hl.bind(SUPER .. " + CTRL + right", ws("+1"),    { release = true })
hl.bind(SUPER .. " + CTRL + k",     hl.dsp.focus({ monitor = "l" }),  { release = true })
hl.bind(SUPER .. " + CTRL + j",     hl.dsp.focus({ monitor = "r" }),  { release = true })
hl.bind(SUPER .. " + CTRL + up",    hl.dsp.focus({ monitor = "l" }),  { release = true })
hl.bind(SUPER .. " + CTRL + down",  hl.dsp.focus({ monitor = "r" }),  { release = true })
hl.bind(SUPER .. " + Tab", ws("previous"), { release = true })

-- ---- workspaces ----------------------------------------------------------
for i = 1, 10 do
    local key = (i == 10) and "0" or tostring(i)
    hl.bind(SUPER .. " + " .. key,           ws(i))
    hl.bind(SUPER .. " + SHIFT + " .. key,   tows(i))
end
hl.bind(SUPER .. " + S",         hl.dsp.workspace.toggle_special("magic"))
hl.bind(SUPER .. " + SHIFT + S", tows("special:magic"))
for i = 1, 12 do
    hl.bind(SUPER .. " + F" .. i,           hl.dsp.workspace.toggle_special("f" .. i))
    hl.bind(SUPER .. " + SHIFT + F" .. i,   tows("special:f" .. i))
end

-- ---- scrolling layout ----------------------------------------------------
-- SUPER+scroll walks the row of columns, which is the gesture the layout
-- exists for; workspace switching moves to SUPER+CTRL+scroll rather than
-- being lost.
hl.bind(SUPER .. " + mouse_down", hl.dsp.focus({ direction = "right" }))
hl.bind(SUPER .. " + mouse_up",   hl.dsp.focus({ direction = "left" }))
hl.bind(SUPER .. " + CTRL + mouse_down", ws("e+1"))
hl.bind(SUPER .. " + CTRL + mouse_up",   ws("e-1"))
-- Width, in whichever layout is actually running. These were `colresize`,
-- which exists only in the scrolling layout, and general.layout is dwindle -
-- so all four did nothing. splitratio is dwindle's equivalent. `center` and
-- `promote` have no dwindle counterpart and are gone rather than kept as keys
-- that quietly do nothing.
hl.bind(SUPER .. " + bracketright",
        hl.dsp.window.resize({ x = 60, y = 0, relative = true }), { repeating = true })
hl.bind(SUPER .. " + bracketleft",
        hl.dsp.window.resize({ x = -60, y = 0, relative = true }), { repeating = true })

-- Windows in a scrolling row, or floating: hypr/lua/hardware.lua.
hl.bind(SUPER .. " + Y", run(bw .. "/scripts/blackwall-power windows toggle"))
if require("hardware").windows == "scroll" then
    -- Wider and narrower in fixed steps; the whole row back in view; the
    -- window to its own column or back; the column along the row.
    hl.bind(SUPER .. " + period",         hl.dsp.layout("colresize +conf"))
    hl.bind(SUPER .. " + comma",          hl.dsp.layout("colresize -conf"))
    hl.bind(SUPER .. " + SHIFT + period", hl.dsp.layout("swapcol r"))
    hl.bind(SUPER .. " + SHIFT + comma",  hl.dsp.layout("swapcol l"))
    hl.bind(SUPER .. " + slash",          hl.dsp.layout("promote"))
end

-- ---- capture -------------------------------------------------------------
-- SUPER+Print is flameshot (select, annotate, Ctrl+C to copy) - user choice.
-- SUPER+N is blackwall-shot (grim/slurp/wl-copy): proven to land image/png on
-- the Wayland clipboard, which is what pasting into chats and terminals needs.
-- If a flameshot copy ever refuses to paste somewhere, grab it again with
-- SUPER+N. (--edit still opens the grim capture in flameshot for annotation.)
hl.bind(SUPER .. " + Print",         run("flameshot gui"))
hl.bind(SUPER .. " + SHIFT + Print", run(shot .. " region --edit"))
hl.bind(SUPER .. " + O",             run(shot .. " region --ocr"))
hl.bind(SUPER .. " + SHIFT + O",     run(shot .. " region --translate"))
hl.bind(SUPER .. " + SHIFT + N",     run(shot .. " region --ask"))
hl.bind(SUPER .. " + CTRL + V",      run(bw .. "/scripts/blackwall-shots"))
hl.bind(SUPER .. " + ALT + V",       run(bw .. "/scripts/blackwall-clip"))
hl.bind(SUPER .. " + N", run(shot .. " region"))

hl.bind(SUPER .. " + CTRL + ALT + F9",
    run('wf-recorder --audio="$(find_internal_audio)" -g "$(slurp)" -f $(xdg-user-dir VIDEOS)/recording-region-$(date +%Y%m%d-%H%M%S).mp4'))
hl.bind(SUPER .. " + CTRL + SHIFT + F9",
    run('wf-recorder --audio="$(find_internal_audio)" -f $(xdg-user-dir VIDEOS)/recording-$(date +%Y%m%d-%H%M%S).mp4'))
hl.bind(SUPER .. " + CTRL + SHIFT + F10",
    run('pkill wf-recorder && notify-send "Recording" "Stopped"'))

-- ---- audio, notifications, brightness ------------------------------------
hl.bind(SUPER .. " + A",         run(audio .. " pick-sink"))
hl.bind(SUPER .. " + SHIFT + A", run(audio .. " pick-source"))
hl.bind(SUPER .. " + D",         run(bw .. "/scripts/blackwall-panels notifications"))

-- Media keys do it and show it. A shell script, not blackwall-audio: a volume
-- key should not pay for a python start-up.
local osd = bw .. "/scripts/blackwall-osd "
local media = {
    { "XF86AudioRaiseVolume",  "volume up" },
    { "XF86AudioLowerVolume",  "volume down" },
    { "XF86AudioMute",         "volume mute" },
    { "XF86AudioMicMute",      "mic mute" },
    { "XF86MonBrightnessUp",   "brightness up" },
    { "XF86MonBrightnessDown", "brightness down" },
}
for _, m in ipairs(media) do
    hl.bind(m[1], run(osd .. m[2]), { repeating = true, locked = true })
end
for _, m in ipairs({
    { "XF86AudioNext",  "playerctl next" },
    { "XF86AudioPause", "playerctl play-pause" },
    { "XF86AudioPlay",  "playerctl play-pause" },
    { "XF86AudioPrev",  "playerctl previous" },
}) do
    hl.bind(m[1], run(m[2]), { locked = true })
end

-- The power button, when the System window gave it another meaning than logind's.
hl.bind("XF86PowerOff", run(bw .. "/scripts/blackwall-power event button"), { locked = true })

-- ---- archpilot -----------------------------------------------------------
local ap = bw .. "/archpilot/.venv/bin/archpilot"
hl.bind(SUPER .. " + grave",         run(ap .. " ui --toggle"))
hl.bind(SUPER .. " + SHIFT + grave", run(ap .. " shot"))
hl.bind(SUPER .. " + CTRL + grave",  run(ap .. " sessions"))
hl.bind(SUPER .. " + ALT + grave",   run(ap .. " history"))

-- ---- passthrough submap --------------------------------------------------
-- SUPER+Escape stops Hyprland acting on any bind, so a VM or a remote desktop
-- can have the whole keyboard, and the same chord gives it back. In Lua a
-- submap is a callback that receives its own bind table rather than a mode the
-- rest of the file falls into, so the binds inside cannot leak out by being
-- written after it - which is exactly what `submap = reset` existed to stop.
hl.bind(SUPER .. " + Escape", function()
    hl.dispatch(hl.dsp.submap("Passthrough"))
end)

hl.define_submap("Passthrough", function()
    hl.bind(SUPER .. " + Escape", function()
        hl.dispatch(hl.dsp.submap("reset"))
    end)
end)

-- ---- another machine's desktop, full screen --------------------------------
-- blackwall-remote opens it. While it fills the screen every shortcut belongs to
-- that machine, so this mode has next to nothing in it; leaving full screen, or
-- swiping to another workspace, gives the shortcuts back.
local function remote_keys()
    local w = hl.get_active_window()
    local title = w and w.title or ""
    local there = w ~= nil and (w.fullscreen or 0) > 0 and (w.class or ""):lower():match("remmina") ~= nil
        and (title:match("PC desktop") or title:match("g14 desktop")) ~= nil
    local mode = hl.get_current_submap()
    if there and mode ~= "Remote" then
        hl.dispatch(hl.dsp.submap("Remote"))
    elseif not there and mode == "Remote" then
        hl.dispatch(hl.dsp.submap("reset"))
    end
end
for _, event in ipairs({ "window.active", "window.fullscreen", "window.title", "window.close", "workspace.active" }) do
    hl.on(event, remote_keys)
end

hl.define_submap("Remote", function()
    hl.bind(SUPER .. " + SHIFT + Escape", hl.dsp.window.fullscreen({ action = "unset" }), { dont_inhibit = true })
    -- This screen is the one being looked at.
    hl.bind("XF86MonBrightnessUp",   run(osd .. "brightness up"), { locked = true, repeating = true, dont_inhibit = true })
    hl.bind("XF86MonBrightnessDown", run(osd .. "brightness down"), { locked = true, repeating = true, dont_inhibit = true })
end)
