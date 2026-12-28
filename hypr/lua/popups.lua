-- The small windows that ask one thing: a sign-in from a browser or an app, a
-- file picker, a permission. As on other systems they are small, in the middle
-- and above everything, also when windows stand side by side.
--
-- File pickers and portals have names of their own (rules.lua). A sign-in is an
-- ordinary browser window; it gives itself away in two ways:
--   * a page opened it, so it starts as "Untitled", and its browser was running
--     for a while already (windows that come back after a start do that too);
--   * its title speaks of signing in, a moment after it opened.
--
-- A window that another program or a terminal opened (a browser from a command,
-- a viewer from a chat) floats in the middle too, larger and not above the
-- rest. What the launcher and the keys start is Hyprland's own child and tiles.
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

-- `alone`: no other window of the same program; `ran`: seconds since its first one;
-- `last`: nobody will look again. A new window of the reader's own is "Untitled"
-- for a moment as well, so the title that follows has to be known first.
function M.is_popup(class, first_title, title, alone, ran, last)
    if not M.is_browser(class) or alone then return false end
    if (first_title or ""):find("^Untitled") and ran > 15 then
        if (title or ""):find("^New ") then return false end
        if last or not (title or ""):find("^Untitled") then return true end
    end
    return M.asks_to_sign_in(title) and ran > 3
end

-- One more window of a running browser that starts on a page and not on a new
-- tab: something opened it, whatever its title says.
function M.starts_on_a_page(class, first_title, alone, ran)
    local title = (first_title or ""):lower()
    return M.is_browser(class) and not alone and ran > 15 and title ~= "" and not title:find("^new ") and not title:find("private")
        and not title:find("incognito") and not title:find("^untitled")
end

-- Work happens in these: they take their place in the row, whoever opened them.
local WORK = { "kitty", "code", "cursor", "studio", "jetbrains", "idea", "obsidian", "nvim" }
-- They have no window of their own, yet somebody works in or behind them.
local BEHIND = { ["tmux: server"] = true, ["xdg-desktop-por"] = true, kitty = true }

function M.is_work(class)
    class = (class or ""):lower()
    for _, name in ipairs(WORK) do
        if class == name or class:find("^" .. name .. "[-_]") or class:find("%." .. name .. "$") then return true end
    end
    return false
end

-- Name and parent of a process.
function M.process(pid)
    local f = io.open("/proc/" .. pid .. "/stat")
    if not f then return nil end
    local text = f:read("a") or ""
    f:close()
    local name, parent = text:match("%((.*)%) %S (%d+)")
    return name, tonumber(parent)
end

-- `windows`: pid -> class of what is open. Did one of those, or a terminal, start this process?
function M.opened_by_program(pid, class, windows, process)
    process = process or M.process
    if M.is_work(class) then return false end
    local _, up = process(pid)
    for _ = 1, 25 do
        if not up or up <= 1 then return false end
        if windows[up] and windows[up] ~= class then return true end
        local name, parent = process(up)
        if not name then return false end
        if BEHIND[name] then return true end
        up = parent
    end
    return false
end

-- A file dialog of an Electron program: the same process, but the window calls
-- itself after the binary, and on Wayland it does not say whose dialog it is.
function M.is_dialog(address, pid, class, windows)
    local beside = false
    for _, one in ipairs(windows) do
        if one.address ~= address and one.pid == pid then
            if one.class == class then return false end
            beside = true
        end
    end
    return beside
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

local function look(address, last)
    local w, others = find(address)
    if not w then return true end
    if (tonumber(w.fullscreen) or 0) > 0 or w.pinned then return true end
    if not M.is_popup(w.class, w.initial_title, w.title, others == 0, os.time() - (BLACKWALL_SEEN[w.class] or os.time()), last) then return false end
    local who = "address:" .. tostring(w.address)
    local screen = hl.get_active_monitor()
    local high = screen and math.min(M.height, math.floor(screen.height / screen.scale) - 120) or M.height
    hl.dispatch(hl.dsp.window.float({ action = "enable", window = who }))
    hl.dispatch(hl.dsp.window.resize({ x = M.width, y = high, relative = false, window = who }))
    hl.dispatch(hl.dsp.window.center({ window = who }))
    hl.dispatch(hl.dsp.window.pin({ action = "enable", window = who }))
    return true
end

local function float_opened(address)
    local w, others = find(address)
    if not w or (tonumber(w.fullscreen) or 0) > 0 then return end
    if M.is_dialog(w.address, w.pid, w.class, hl.get_windows()) then
        local who, screen = "address:" .. tostring(w.address), hl.get_active_monitor()
        if not w.floating then hl.dispatch(hl.dsp.window.float({ action = "enable", window = who })) end
        if screen then
            local wide, high = math.floor(screen.width / screen.scale * 0.75), math.floor(screen.height / screen.scale * 0.8)
            hl.dispatch(hl.dsp.window.resize({ x = math.min(1000, wide), y = math.min(750, high), relative = false, window = who }))
        end
        hl.dispatch(hl.dsp.window.center({ window = who }))
        return
    end
    local windows = {}
    for _, one in ipairs(hl.get_windows()) do windows[one.pid] = one.class end
    local ran = os.time() - (BLACKWALL_SEEN[w.class] or os.time())
    if not M.opened_by_program(w.pid, w.class, windows) and not M.starts_on_a_page(w.class, w.initial_title, others == 0, ran) then return end
    local who = "address:" .. tostring(w.address)
    if not w.floating then hl.dispatch(hl.dsp.window.float({ action = "enable", window = who })) end
    local screen = hl.get_active_monitor()
    w = find(address)
    if screen and w and w.size then
        -- Its own size when that is a small one; a browser remembers a whole screen.
        local wide, high = math.floor(screen.width / screen.scale * 0.75), math.floor(screen.height / screen.scale * 0.8)
        local x, y = math.min(w.size.x, wide, 1280), math.min(w.size.y, high, 860)
        if M.is_browser(w.class) then x, y = math.min(wide, 1280), math.min(high, 860) end
        if x ~= w.size.x or y ~= w.size.y then hl.dispatch(hl.dsp.window.resize({ x = x, y = y, relative = false, window = who })) end
    end
    hl.dispatch(hl.dsp.window.center({ window = who }))
end

hl.on("window.open", function(w) if w then pcall(float_opened, w.address) end end)

hl.on("window.open", function(w)
    if not w or not M.is_browser(w.class) then return end
    local address = w.address
    local _, others = find(address)
    if others == 0 or not BLACKWALL_SEEN[w.class] then BLACKWALL_SEEN[w.class] = os.time() end
    if look(address) then return end
    -- The title comes with the page.
    for _, wait in ipairs({ 250, 700, 1500, 3500 }) do
        hl.timer(function() pcall(look, address, wait == 3500) end, { timeout = wait, type = "oneshot" })
    end
end)

return M
