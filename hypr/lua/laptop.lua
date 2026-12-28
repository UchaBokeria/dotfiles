-- What a laptop has and a desktop does not: a lid, a touchpad, vendor keys and
-- a built-in screen whose scale and refresh rate change while it runs.

if not require("hardware").laptop then return end

local power = os.getenv("HOME") .. "/.config/.dotfiles/blackwall/scripts/blackwall-power"
local function run(cmd) return hl.dsp.exec_cmd(cmd) end

-- blackwall-power keeps the current panel line here, so a reload does not
-- fall back to the wildcard rule in env.lua and flash the screen.
pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/monitor.lua")

hl.config({
    input = { touchpad = { natural_scroll = true, tap_to_click = true, disable_while_typing = true,
        clickfinger_behavior = true } -- two fingers pressed are a right click, wherever they are
    },
    -- Without this XWayland windows are drawn at scale 1 and stretched.
    xwayland = { force_zero_scaling = true },
})

-- GTK 4 starts Vulkan by default, and Vulkan opens every card: each GTK window
-- woke the RTX for four seconds. Its OpenGL renderer stays on the Radeon. This
-- is about GTK alone; games and AI choose their card as before.
hl.env("GSK_RENDERER", "gl")

-- Electron programs up to version 37 (WhatsApp) choose X11 when nobody asks,
-- and X11 knows no scale: their file dialog came out tiny.
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")

-- Three fingers move through windows, four through whole screens. Sideways
-- scrolls the row inside the workspace and follows the fingers; it never
-- leaves the workspace. Up and down change workspace.
if require("hardware").windows == "scroll" then
    hl.gesture({ fingers = 3, direction = "horizontal", action = "scroll_move", scale = 2.2 })
    hl.gesture({ fingers = 3, direction = "vertical",   action = "workspace", disable_inhibit = true })
else
    hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace", disable_inhibit = true })
end
hl.gesture({ fingers = 4, direction = "horizontal", action = "workspace", disable_inhibit = true })
hl.gesture({ fingers = 4, direction = "up",   action = function() hl.exec_cmd("~/.config/rofi/blackwall/launch grid") end })
hl.gesture({ fingers = 4, direction = "down", action = function() hl.exec_cmd("~/.config/eww/scripts/toggle control_center") end })
-- Pinch: fullscreen, and out again.
hl.gesture({ fingers = 3, direction = "pinch", action = "fullscreen" })

-- The keys along the top of a ROG keyboard. M1, M2 and M3 already send the
-- ordinary volume and microphone keys, which keybinds.lua handles.
local locked = { locked = true }
hl.bind("XF86Launch4", run(power .. " mode next"), locked)                      -- Fn+F5
hl.bind("XF86Launch1", run("~/.config/eww/scripts/toggle control_center"))      -- ROG key
hl.bind("XF86Launch3", run(power .. " keyboard toggle"), locked)                -- Fn+F4
hl.bind("XF86KbdLightOnOff", run(power .. " keyboard toggle"), locked)
hl.bind("XF86KbdBrightnessUp", run(power .. " keyboard up"), locked)            -- Fn+F3
hl.bind("XF86KbdBrightnessDown", run(power .. " keyboard down"), locked)        -- Fn+F2
hl.bind("XF86TouchpadToggle", run(power .. " touchpad"))                        -- Fn+F10
hl.bind("XF86Display", run("~/.config/.dotfiles/blackwall/scripts/blackwall-settings display"))             -- Fn+F9
hl.bind("XF86SelectiveScreenshot", run("~/.config/.dotfiles/blackwall/scripts/blackwall-shot region"))      -- Fn+F6

-- logind sleeps on lid close and hypridle locks first, unless the System window
-- (Power) says otherwise; blackwall-power knows. With "keep awake" on, the lid
-- still locks.
--
-- With a monitor attached the closed laptop is a desktop: nothing locks and only
-- the built-in screen goes dark. The file tells blackwall-power to leave that
-- screen alone, and a reload to keep it dark. When the last monitor is pulled
-- out with the lid closed, it locks and sleeps like any closed laptop.
local lid_file = (os.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/blackwall/lid-closed"
local function lid_closed()
    local f = io.open(lid_file)
    if f then f:close() end
    return f ~= nil
end
local function builtin(name) return name:find("^eDP") ~= nil end
local function other_screen(gone)
    for _, m in ipairs(hl.get_monitors()) do
        if not builtin(m.name) and m.name ~= gone and not m.name:find("^HEADLESS") then return true end
    end
    return false
end
local function builtin_off() hl.monitor({ output = "eDP-1", disabled = true }) end
local function builtin_on()
    os.remove(lid_file)
    if not pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/monitor.lua") then
        hl.monitor({ output = "eDP-1", mode = "preferred", position = "auto", scale = 1.5 })
    end
end
hl.bind("switch:on:Lid Switch", function()
    if not other_screen() then
        hl.exec_cmd(power .. " event lid")
        return
    end
    hl.exec_cmd(power .. " event lid-screen")
    local f = io.open(lid_file, "w")
    if f then f:close() end
    builtin_off()
end, locked)
hl.bind("switch:off:Lid Switch", function()
    if lid_closed() then builtin_on() end
    hl.exec_cmd(power .. " idle on")
end, locked)
hl.on("monitor.removed", function(m)
    local name = type(m) == "string" and m or m.name
    if lid_closed() and not builtin(name) and not other_screen(name) then
        builtin_on()
        hl.exec_cmd("loginctl lock-session; sleep 1; systemctl suspend --check-inhibitors=yes")
    end
end)
if lid_closed() then
    if other_screen() then builtin_off() else os.remove(lid_file) end
end

-- ---- effects --------------------------------------------------------------
-- "rich" on the charger, "calm" on battery (blackwall-power switches, and the
-- control center can fix it to one). The look is the same in both; calm drops
-- what keeps the GPU drawing: the wobble, the long springs, the frost pass, and
-- most refreshes of the glass behind panels.
--
-- Windows move on springs here and not on curves, so a drag that is cut short
-- or reversed carries its speed over instead of starting again.
hl.curve("bw_spring",      { type = "spring", mass = 1, stiffness = 210, damping = 21 })
hl.curve("bw_spring_calm", { type = "spring", mass = 1, stiffness = 420, damping = 41 })

function blackwall_effects(level)
    local rich = level ~= "calm"
    local spring = rich and "bw_spring" or "bw_spring_calm"
    BLACKWALL_CALM = not rich                   -- glass.lua keeps its light still then
    local motion = BLACKWALL_MOTION or {}
    local wobble = tonumber(motion.wobble) or 35
    if not motion.style and not motion.speed then       -- a style from Settings stays as it is
        hl.animation({ leaf = "windows",     enabled = true, speed = 4, spring = spring, style = "popin 82%" })
        hl.animation({ leaf = "windowsIn",   enabled = true, speed = 4, spring = spring, style = motion.windows or "popin 82%" })
        hl.animation({ leaf = "windowsMove", enabled = true, speed = 4, spring = spring })
        hl.animation({ leaf = "workspaces",  enabled = true, speed = 4, spring = spring, style = motion.workspaces or "slidefade 18%" })
    end
    hl.config({ decoration = { wobble = {
        enabled = rich and wobble > 0, intensity = wobble / 100, stiffness = 260, damping = 17, mass = 1,
    } } })
    if hl.plugin.hyprglass then
        hl.plugin.hyprglass.config({
            default_preset = rich and "blackwall" or "blackwall_calm",
            layers = { live_resample_fps = rich and 60 or 8 },
        })
    end
end

local ok, level = pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/effects.lua")
blackwall_effects(ok and level or "rich")
