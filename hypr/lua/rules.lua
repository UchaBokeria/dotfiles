-- Window and layer rules.

-- Every panel in this rice is a layer-shell surface that wants the same
-- treatment: blur what is behind it, skip fully transparent pixels, and do not
-- use xray - xray makes blur sample only the wallpaper, so a terminal behind a
-- translucent surface stays perfectly sharp through it.
--
-- A loop rather than 24 near-identical lines: the .conf had three lines per
-- namespace and adding a panel meant remembering all three.
local panels = {
    { ns = "waybar",                    alpha = 0.2  },
    { ns = "rofi",                      alpha = 0.15 },
    { ns = "bw_launcher",               alpha = 0.15 },
    { ns = "bw_secret",                 alpha = 0.15 },
    { ns = "bw_due",                    alpha = 0.15 },
    { ns = "notifications",             alpha = 0.15 },
    { ns = "eww_ios",                   alpha = 0.15 },
    { ns = "eww_calendar",              alpha = 0.15 },
    { ns = "eww_wifi",                  alpha = 0.15 },
    { ns = "bw_osd",                    alpha = 0.15 },
    { ns = "bw_captions",               alpha = 0.15 },
    { ns = "swaync-control-center",     alpha = 0.15 },
    { ns = "swaync-notification-window", alpha = 0.15 },
}

for _, p in ipairs(panels) do
    hl.layer_rule({
        match = { namespace = p.ns },
        blur = true,
        ignore_alpha = p.alpha,
        xray = false,
    })
end

-- Panels slide in from their edge; the menus sit in the middle and grow there.
hl.layer_rule({ match = { namespace = "bw_launcher" }, animation = "fade" })
hl.layer_rule({ match = { namespace = "bw_secret" }, animation = "fade", no_screen_share = true })

-- While the screen is shared or recorded: windows with passwords are a black box,
-- notifications wait in the list, and a critical one, which ignores that, is a
-- black box as well. Do Not Disturb is not touched. The switch is in Settings,
-- Notifications.
do
    local f = io.open(os.getenv("HOME") .. "/.local/state/blackwall/share-everything")
    local share_all = f ~= nil
    if f then f:close() end

    if not share_all then
        for _, class in ipairs({ "[Bb]itwarden", "dev\\.blackwall\\.password", "chrome-nngceckbapebfimnlniiiahkandclblb-.*" }) do
            hl.window_rule({ match = { class = "^(" .. class .. ")$" }, no_screen_share = true })
        end
    end

    -- Only during a share: their surfaces are far larger than what they show,
    -- so always on would leave a black strip in ordinary screenshots.
    local boxes = {}
    for _, ns in ipairs({ "swaync-notification-window", "swaync-control-center" }) do
        boxes[#boxes + 1] = hl.layer_rule({ match = { namespace = ns }, no_screen_share = true })
    end

    -- How many shares run, in a file: a reload starts this config from nothing
    -- while the share goes on. One file per session, so a crash leaves nothing.
    -- Counted even while the switch is off, so turning it on during a share works.
    local count_file = string.format("%s/blackwall/sharing.%s", os.getenv("XDG_RUNTIME_DIR") or "/tmp",
        os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or "none")
    local function count(new)
        local file = io.open(count_file, new and "w" or "r")
        if not file then return new or 0 end
        local now = new or tonumber(file:read("*a")) or 0
        if new then file:write(tostring(new)) end
        file:close()
        return now
    end

    local held
    local function hold(on)
        on = on and not share_all
        for _, rule in ipairs(boxes) do rule:set_enabled(on) end
        if held ~= on then
            held = on
            hl.exec_cmd("swaync-client " .. (on and "-Ia" or "-Ir") .. " screen-shared")
        end
    end
    hold(count() > 0)

    hl.on("screenshare.state", function(on)
        local now = count(math.max(0, count() + (on and 1 or -1)))
        if not on then
            if now == 0 then hold(false) end
            return
        end
        -- A screenshot is the same event, over after 0.4 seconds.
        hl.timer(function()
            if count() > 0 then hold(true) end
        end, { timeout = 600, type = "oneshot" })
    end)
end

-- Notifications wait while a film or a game fills the screen (switch in Settings,
-- Notifications). Terminals do not count: work happens in those.
do
    local f = io.open(os.getenv("HOME") .. "/.local/state/blackwall/quiet-fullscreen")
    local wanted = f ~= nil
    if f then f:close() end
    local waiting
    local function look()
        local w = wanted and hl.get_active_window()
        local on = w and (tonumber(w.fullscreen) or 0) >= 2 and w.class ~= "kitty" or false
        if on ~= waiting then
            waiting = on
            hl.exec_cmd("swaync-client " .. (on and "-Ia" or "-Ir") .. " full-screen")
        end
    end
    if wanted then
        -- A moment later: at the event itself a closing window is still the active one.
        local function soon() hl.timer(look, { timeout = 150, type = "oneshot" }) end
        for _, what in ipairs({ "window.fullscreen", "window.active", "window.destroy", "workspace.active" }) do hl.on(what, soon) end
    end
    look()
end

-- These two dim what is behind them as well; they are modal.
for _, ns in ipairs({ "logout_dialog", "gtk-layer-shell" }) do
    hl.layer_rule({
        match = { namespace = ns },
        blur = true,
        ignore_alpha = 0.05,
        dim_around = true,
    })
end

-- ---- windows -------------------------------------------------------------

hl.window_rule({
    name = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})

hl.window_rule({
    name = "fix-xwayland-drags",
    match = {
        class = "^$", title = "^$",
        xwayland = true, float = true,
        fullscreen = false, pin = false,
    },
    no_focus = true,
})

hl.window_rule({
    name = "move-hyprland-run",
    match = { class = "hyprland-run" },
    move = "20 monitor_h-120",
    float = true,
})

-- A job from the System menu: a terminal in the middle, gone when it is done.
hl.window_rule({
    match = { class = "^(blackwall-job)$" },
    float = true, center = true, size = "1100 720",
})

-- Portal dialogs are dialogs; they float wherever they are asked to appear.
hl.window_rule({ match = { tag = "portal-dialogs" }, float = true, center = true, size = "50 60" })
for _, c in ipairs({ "xdg-desktop-portal-gtk", "xdg-desktop-portal-kde", "org\\.freedesktop\\.impl\\.portal\\..*" }) do
    hl.window_rule({ match = { class = "^(" .. c .. ")$" }, float = true, center = true, size = "1000 750" })
end
hl.window_rule({ match = { class = "^(xdg-desktop-portal-hyprland)$" }, float = true, center = true })
-- "Select what to share", and Hyprland's own questions: above what asked for them.
for class, size in pairs({ ["hyprland-share-picker"] = "720 520", ["hyprland-dialog"] = false }) do
    hl.window_rule({ match = { class = "^(" .. class .. ")$" }, float = true, center = true, pin = true, size = size or nil })
end

-- Unless the windows scroll in a row (hardware.lua), every new one floats,
-- centred, by request. A tiling layout with nothing to tile arranges nothing,
-- so it is one or the other. Dialogs and small tools float in both.
if require("hardware").windows == "float" then
    hl.window_rule({ match = { class = "^(.*)$" }, float = true, center = true, size = "1200 800" })
end

-- ArchPilot sizes itself: it opens as a prompt box and grows with the answer,
-- up to a cap. The blanket rule above was forcing it to 1200x800 at map time,
-- which is why it came up as a full-height panel with one line of text in it.
-- 780x112 is the widget's own WIDTH x MIN_HEIGHT.
hl.window_rule({
    match = { class = "^(dev\\.archpilot\\.ui)$" },
    float = true, center = true, size = "780 112",
})

-- The password window: above everything, and it keeps the keyboard.
hl.window_rule({
    match = { class = "^(dev\\.blackwall\\.password)$" },
    float = true, center = true, pin = true, stay_focused = true, tag = "+hyprglass_enabled",
})

-- Drawing on a screenshot, opened from its notification.
hl.window_rule({ match = { class = "^(com\\.gabm\\.satty)$" }, float = true, center = true, size = "monitor_w*0.75 monitor_h*0.8" })

-- Steam: only its main window takes a place in the row. Settings, friends,
-- sign-in, properties and offers are small windows in the middle.
hl.window_rule({ match = { class = "^(steam)$", title = "negative:^(Steam|Steam Big Picture Mode)$" }, float = true, center = true })

-- The Settings app: a window of its own size, on glass like the panels.
hl.window_rule({
    match = { class = "^(dev\\.blackwall\\.(settings|system))$" },
    float = true, center = true, size = "1000 700", tag = "+hyprglass_enabled",
})

hl.window_rule({
    match = { class = "^(dev\\.blackwall\\.reminders)$" },
    float = true, center = true, size = "1020 840", tag = "+hyprglass_enabled",
})
hl.window_rule({
    match = { class = "^(dev\\.blackwall\\.recorder)$" },
    float = true, center = true, size = "560 700", tag = "+hyprglass_enabled",
})
-- Opened from a day of the calendar: beside that panel.
hl.window_rule({
    match = { class = "^(dev\\.blackwall\\.reminders)$", title = "^Reminders beside the calendar$" },
    size = "900 680", move = "monitor_w-1342 79",
})

-- flameshot's selection overlay has to BE the screen. The blanket rule above
-- was giving it 1200x800 in the middle of the monitor, so the region you drew
-- was a region of a floating box. It also must not be frosted: it is a picture
-- of the screen, and refracting it would refract the thing being captured.
hl.window_rule({
    match = { class = "^(flameshot)$" },
    float = true, move = "0 0", size = "100% 100%",
    tag = "+hyprglass_disabled",
})

-- Genuine dialogs get a size that suits them rather than the blanket one.
hl.window_rule({
    match = { class = "^(pavucontrol|nm-connection-editor|blueman-manager)$" },
    float = true, center = true, size = "900 640",
})

-- Files, pictures, video and music: looked at for a moment, whoever opened them,
-- so they float in the middle, smaller than the screen. Thunar's own small
-- windows (rename, properties, copying) keep the size they ask for.
for _, one in ipairs({
    { class = "[Tt]hunar", title = "^.* - Thunar$", size = "1100 720" },
    { class = "[Tt]hunar", title = "negative:^.* - Thunar$" },
    { class = "org\\.gnome\\.gthumb|gthumb|imv|swayimg", size = "monitor_w*0.7 monitor_h*0.78" },
    { class = "io\\.github\\.diegopvlk\\.Cine|cine|mpv|vlc", size = "monitor_w*0.7 monitor_h*0.72" },
    { class = "com\\.github\\.neithern\\.g4music|g4music", size = "960 680" },
}) do
    hl.window_rule({ match = { class = "^(" .. one.class .. ")$", title = one.title }, float = true, center = true, size = one.size })
end

-- A small tool, not a column in the row.
hl.window_rule({
    match = { class = "^(org\\.localsend\\.localsend_app|localsend)$" },
    float = true, center = true, size = "860 640",
})

-- ArchPilot pins itself above everything.
for _, c in ipairs({ "eww-archpilot" }) do
    hl.window_rule({ match = { class = "^(" .. c .. ")$" }, float = true, pin = true })
end
