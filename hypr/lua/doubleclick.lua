-- Click twice, hold the second click, and the window comes along. On a touchpad:
-- tap, tap and keep the finger down.
--
-- The drag itself is Hyprland's own shortcut. It is switched on only between
-- the first click and a moment after it, so a single drag still selects text and a
-- plain double click still reaches the program. The clicks always do.
--
-- BLACKWALL_DRAG is written by the Settings app: where = "off", "top" (only the
-- upper edge of a window) or "anywhere"; ms = the time between the two clicks.
BLACKWALL_DRAG = BLACKWALL_DRAG or { where = "anywhere", ms = 280 }

local EDGE = 46
local held, round = false, 0
local grabbed          -- the window that saw the press which may drag it
local grab = hl.bind("mouse:272", hl.dsp.window.drag(), { mouse = true, non_consuming = true })
grab:set_enabled(false)

local function inside(p, x, y, w, h)
    return p.x >= x and p.x < x + w and p.y >= y and p.y < y + h
end

-- A panel over a window must not hand its clicks to the window below it.
local function may_grab()
    local where, p = BLACKWALL_DRAG.where, hl.get_cursor_pos()
    if where == "off" or not p then return false end
    for _, layer in ipairs(hl.get_layers()) do
        if layer.mapped and layer.layer >= 2 and inside(p, layer.x, layer.y, layer.w, layer.h) then return false end
    end
    local win = hl.get_active_window()
    if not win or (win.fullscreen or 0) ~= 0 then return false end
    local x, y = win.at.x or win.at[1], win.at.y or win.at[2]
    local w, h = win.size.x or win.size[1], win.size.y or win.size[2]
    return inside(p, x, y, w, where == "top" and math.min(EDGE, h) or h)
end

hl.bind("mouse:272", function()
    held = true
    grabbed = grab:is_enabled() and hl.get_active_window() or nil
end, { non_consuming = true })
hl.bind("mouse:272", function()
    held, round = false, round + 1
    -- Hyprland keeps the release that ends a drag to itself, moved or not. The
    -- program saw the press, and without this it would go on selecting.
    if grabbed then
        pcall(hl.dispatch, hl.dsp.send_key_state({ mods = "", key = "mouse:272", state = "up", window = grabbed }))
        grabbed = nil
    end
    local mine = round
    -- A moment later: the drag that this release ends is a shortcut too, and one
    -- that is switched off right now would never hear of the release.
    hl.timer(function()
        if mine ~= round or held then return end
        local ok, yes = pcall(may_grab)
        grab:set_enabled(ok and yes or false)
        if not (ok and yes) then return end
        hl.timer(function()
            if mine == round and not held then grab:set_enabled(false) end
        end, { timeout = BLACKWALL_DRAG.ms, type = "oneshot" })
    end, { timeout = 15, type = "oneshot" })
end, { release = true, non_consuming = true })
