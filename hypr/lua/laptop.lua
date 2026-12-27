-- What a laptop has and a desktop does not: a lid, a touchpad, vendor keys and
-- a built-in screen whose scale and refresh rate change while it runs.

local function battery()
    for _, name in ipairs({ "BAT0", "BAT1" }) do
        local f = io.open("/sys/class/power_supply/" .. name .. "/capacity")
        if f then f:close() return true end
    end
    return false
end
if not battery() then return end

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
hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })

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
