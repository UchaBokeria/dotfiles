-- What a laptop has and a desktop does not: a lid, a touchpad, vendor keys and
-- a built-in screen whose scale and refresh rate change while it runs.

if not require("hardware").laptop then return end

local power = os.getenv("HOME") .. "/.config/.dotfiles/blackwall/scripts/blackwall-power"
local function run(cmd) return hl.dsp.exec_cmd(cmd) end

-- blackwall-power keeps the current panel line here, so a reload does not
-- fall back to the wildcard rule in env.lua and flash the screen.
pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/monitor.lua")

hl.config({
    input = { touchpad = { natural_scroll = true, tap_to_click = true, disable_while_typing = true } },
    -- Without this XWayland windows are drawn at scale 1 and stretched.
    xwayland = { force_zero_scaling = true },
})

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

-- logind sleeps on lid close and hypridle locks first. This covers the case
-- where "keep awake" holds the sleep back: the lid still locks.
hl.bind("switch:on:Lid Switch", run("loginctl lock-session"), locked)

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
    hl.animation({ leaf = "windows",     enabled = true, speed = 4, spring = spring, style = "popin 82%" })
    hl.animation({ leaf = "windowsIn",   enabled = true, speed = 4, spring = spring, style = "popin 82%" })
    hl.animation({ leaf = "windowsMove", enabled = true, speed = 4, spring = spring })
    hl.animation({ leaf = "workspaces",  enabled = true, speed = 4, spring = spring, style = "slidefade 18%" })
    hl.config({ decoration = { wobble = {
        enabled = rich, intensity = 0.35, stiffness = 260, damping = 17, mass = 1,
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
