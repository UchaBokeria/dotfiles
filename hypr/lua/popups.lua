-- The small windows that ask one thing: a sign-in from a browser or an app, a
-- file picker, a permission. As on other systems they are small, in the middle
-- and above everything, also when windows stand side by side.
--
-- File pickers and portals have names of their own (rules.lua). A sign-in is an
-- ordinary browser window; it gives itself away in two ways:
--   * a page opened it, so it starts as "Untitled", and its browser was running
--     for a while already (windows that come back after a start do that too);
--   * its title speaks of signing in, a moment after it opened.
local M = {}
M.width, M.height = 560, 740

local BROWSERS = { "chrome", "chromium", "brave", "firefox", "librewolf", "vivaldi", "edge", "opera", "zen", "falkon" }
local WORDS = { "^sign in", "^log in", "^login", "^sign in with", "google accounts", "^authorize", "^authorise", "^sign in to your",
    "^sign%-in", "oauth", "^choose an account", "single sign", "^microsoft account", "^connect to " }

function M.is_browser(class)
    class = (class or ""):lower()
    for _, name in ipairs(BROWSERS) do
        if class:find(name, 1, true) then return true end
    end
    return false
end

function M.asks_to_sign_in(title)
    title = (title or ""):lower()
    for _, word in ipairs(WORDS) do
        if title:find(word) then return true end
    end
    return false
end

-- `alone`: no other window of the same program; `ran`: seconds since its first one.
function M.is_popup(class, first_title, title, alone, ran)
    if not M.is_browser(class) or alone then return false end
    if (first_title or ""):find("^Untitled") and ran > 15 then return true end
    return M.asks_to_sign_in(title) and ran > 3
end

if not hl then return M end

BLACKWALL_SEEN = BLACKWALL_SEEN or {}           -- class: when its first window came; kept over a reload
for _, w in ipairs(hl.get_windows()) do BLACKWALL_SEEN[w.class] = BLACKWALL_SEEN[w.class] or os.time() - 60 end

local function find(address)
    local found, others = nil, 0
    for _, w in ipairs(hl.get_windows()) do
        if w.address == address then found = w end
    end
    if found then
        for _, w in ipairs(hl.get_windows()) do
            if w.class == found.class and w.address ~= address then others = others + 1 end
        end
    end
    return found, others
end

local function look(address)
    local w, others = find(address)
    if not w then return true end
    if (tonumber(w.fullscreen) or 0) > 0 or w.pinned then return true end
    if not M.is_popup(w.class, w.initial_title, w.title, others == 0, os.time() - (BLACKWALL_SEEN[w.class] or os.time())) then return false end
    local who = "address:" .. tostring(w.address)
    local screen = hl.get_active_monitor()
    local high = screen and math.min(M.height, math.floor(screen.height / screen.scale) - 120) or M.height
    hl.dispatch(hl.dsp.window.float({ action = "enable", window = who }))
    hl.dispatch(hl.dsp.window.resize({ x = M.width, y = high, relative = false, window = who }))
    hl.dispatch(hl.dsp.window.center({ window = who }))
    hl.dispatch(hl.dsp.window.pin({ action = "enable", window = who }))
    return true
end

hl.on("window.open", function(w)
    if not w or not M.is_browser(w.class) then return end
    local address = w.address
    local _, others = find(address)
    if others == 0 or not BLACKWALL_SEEN[w.class] then BLACKWALL_SEEN[w.class] = os.time() end
    if look(address) then return end
    -- The title comes with the page.
    for _, wait in ipairs({ 500, 1500, 3500 }) do
        hl.timer(function() pcall(look, address) end, { timeout = wait, type = "oneshot" })
    end
end)

return M
