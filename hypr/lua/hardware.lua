-- What kind of machine this is. A laptop is one with a battery of its own.
local M = { laptop = false, windows = "float" }
for _, name in ipairs({ "BAT0", "BAT1" }) do
    local f = io.open("/sys/class/power_supply/" .. name .. "/capacity")
    if f then f:close() M.laptop = true end
end

-- How new windows are placed: "scroll", in a row wider than the screen, or
-- "float". blackwall-power writes the choice; a laptop starts with scroll.
local ok, chosen = pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/windows.lua")
if not ok or (chosen ~= "scroll" and chosen ~= "float") then
    chosen = M.laptop and "scroll" or "float"
end
M.windows = chosen
return M
