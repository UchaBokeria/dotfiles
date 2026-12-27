-- Curves and animations.
--
-- `bw_ease` is the rice's own motion curve, generated from tokens.py into
-- colors.lua - so a window sliding settles exactly like a panel opening, from
-- one definition.
--
-- Settings (Look, Motion) chooses the style, the speed and two of the effects;
-- it writes BLACKWALL_MOTION into look.lua, which is read before this file.
-- Without it everything is as the rice ships it: "smooth", speed 1.

local bw = require("colors")

hl.curve("bw_ease",    { type = "bezier", points = bw.ease })
hl.curve("md3_decel",  { type = "bezier", points = { {0.05, 0.7},  {0.1, 1}    } })
hl.curve("md3_accel",  { type = "bezier", points = { {0.3, 0.8},   {0.15, 0}   } })
hl.curve("menu_decel", { type = "bezier", points = { {0.1, 1},     {0, 1}      } })
hl.curve("menu_accel", { type = "bezier", points = { {0.38, 0.04}, {1, 0.07}   } })
hl.curve("bw_soft",    { type = "bezier", points = { {0.4, 0},     {0.15, 1}   } })

local motion = BLACKWALL_MOTION or {}
local pace = math.max(0.4, math.min(2.5, tonumber(motion.speed) or 1))

-- Springs have no duration of their own: a faster one is stiffer.
local SPRINGS = { bw_bounce = { 230, 17 }, bw_jelly = { 170, 9.5 } }
for name, s in pairs(SPRINGS) do
    hl.curve(name, { type = "spring", mass = 1, stiffness = s[1] * pace * pace, damping = s[2] * pace })
end

hl.config({ animations = { enabled = true } })

-- `speed` in Hyprland is a duration, in tenths of a second.
local function set(leaf, duration, curve, style)
    local how = { leaf = leaf, enabled = true, speed = duration / pace, style = style }
    how[SPRINGS[curve] and "spring" or "bezier"] = curve
    hl.animation(how)
end

-- What each style changes from the shipped one: duration, curve, effect.
local STYLES = {
    smooth = {},
    bouncy = {
        windows = { 4, "bw_bounce" }, windowsIn = { 4.5, "bw_bounce", "popin 70%" }, windowsMove = { 6, "bw_bounce" },
        layersIn = { 4.5, "bw_bounce" }, workspaces = { 6, "bw_bounce" }, specialWorkspace = { 4.5, "bw_bounce" },
    },
    jelly = {
        windows = { 6, "bw_jelly" }, windowsIn = { 6.5, "bw_jelly", "popin 50%" }, windowsMove = { 7.5, "bw_jelly" },
        layersIn = { 6, "bw_bounce" }, workspaces = { 7.5, "bw_bounce" }, specialWorkspace = { 6, "bw_jelly" },
    },
    gentle = {
        windows = { 6, "bw_soft" }, windowsIn = { 6, "bw_soft", "popin 88%" }, windowsOut = { 5, "bw_soft", "popin 88%" },
        windowsMove = { 9, "bw_soft" }, layersIn = { 6, "bw_soft" }, layersOut = { 5, "bw_soft" },
        workspaces = { 9, "bw_soft", "slidefade 30%" }, fade = { 6, "bw_soft" }, specialWorkspace = { 6, "bw_soft" },
    },
    quick = {
        windows = { 1.6, "md3_decel" }, windowsIn = { 1.6, "md3_decel", "popin 92%" }, windowsOut = { 1.2, "md3_accel", "popin 92%" },
        windowsMove = { 2.6, "bw_ease" }, layersIn = { 1.8, "menu_decel" }, layersOut = { 1.2, "menu_accel" },
        workspaces = { 2.8, "menu_decel" }, fade = { 1.4, "md3_decel" }, specialWorkspace = { 1.8, "md3_decel" },
        fadeLayersIn = { 1, "menu_decel" }, fadeLayersOut = { 1.4, "menu_accel" },
    },
    fade = {
        windowsIn = { 3, "md3_decel", "popin 98%" }, windowsOut = { 3, "md3_accel", "popin 98%" },
        layersIn = { 3, "menu_decel", "fade" }, layersOut = { 2.5, "menu_accel", "fade" }, workspaces = { 4, "menu_decel", "fade" },
        specialWorkspace = { 3, "md3_decel", "fade" },
    },
}
local chosen = STYLES[motion.style] or STYLES.smooth

-- Movement is deliberately slower than opening and closing: under the
-- scrolling layout this is the column scroll, the one motion you watch all the
-- way through rather than glance at.
for _, one in ipairs({
    { "windows",          3,   "md3_decel",  "popin 60%" },
    { "windowsIn",        3,   "md3_decel",  "slide" },
    { "windowsOut",       3,   "md3_accel",  "popin 60%" },
    { "windowsMove",      7,   "bw_ease" },
    { "layersIn",         5,   "menu_decel", "slide right" },
    { "layersOut",        3,   "menu_accel", "slide right" },
    { "fadeLayersIn",     2,   "menu_decel" },
    { "fadeLayersOut",    4.5, "menu_accel" },
    { "workspaces",       7,   "menu_decel", "slide" },
    { "specialWorkspace", 3,   "md3_decel",  "slide" },
    { "fade",             3,   "md3_decel" },
}) do
    local leaf, new = one[1], chosen[one[1]] or {}
    local effect = new[3] or one[4]
    -- Chosen one by one, these win over the style.
    if leaf == "windowsIn" and motion.windows then effect = motion.windows end
    if leaf == "windowsOut" and motion.windows then effect = motion.windows end
    if leaf == "workspaces" and motion.workspaces then effect = motion.workspaces end
    set(leaf, new[1] or one[2], new[2] or one[3], effect)
end

-- Windows that bend while they are dragged, 0 to 100. The laptop has its own
-- default, and switches it off on battery (laptop.lua).
local wobble = tonumber(motion.wobble)
if wobble and not require("hardware").laptop then
    hl.config({ decoration = { wobble = { enabled = wobble > 0, intensity = wobble / 100, stiffness = 260, damping = 17, mass = 1 } } })
end
