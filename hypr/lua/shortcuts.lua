-- Every bind passes through here, so a shortcut can be moved, switched off or
-- added in the Settings app without editing keybinds.lua.
--
-- shortcuts.tsv names them. ~/.local/state/blackwall/shortcuts.lua, written by
-- the app, holds what the owner changed:
--   { moved = { ["super+w"] = "SUPER + Q", ["super+p"] = false },
--     own   = { { key = "SUPER + T", run = "thunar", name = "Files" } } }
--
-- A broken file must never cost the keyboard, so anything unexpected falls
-- back to the bind as written.
local M = {}
local SUPER = (rawget(_G, "BLACKWALL") or {}).mod or "SUPER"
local real_bind, real_submap = hl.bind, hl.define_submap

-- "SUPER + Shift+W" and "shift + super + w" are the same shortcut.
function M.plain(key)
    local mods, last = {}, nil
    for part in tostring(key):gmatch("[^+]+") do
        if last then mods[#mods + 1] = last end
        last = part:match("^%s*(.-)%s*$"):lower()
    end
    table.sort(mods)
    mods[#mods + 1] = last
    return table.concat(mods, "+")
end

local names = {}
local here = debug.getinfo(1, "S").source:sub(2):match("^(.*)/") or "."
local list = io.open(here .. "/shortcuts.tsv")
if list then
    for line in list:lines() do
        local _, key, name = line:match("^([^#\t][^\t]*)\t([^\t]+)\t(.+)$")
        if key then names[M.plain((key:gsub("^SUPER", SUPER)))] = name end
    end
    list:close()
end

local ok, chosen = pcall(dofile, os.getenv("HOME") .. "/.local/state/blackwall/shortcuts.lua")
if not ok or type(chosen) ~= "table" then chosen = {} end
local moved = type(chosen.moved) == "table" and chosen.moved or {}

local inside = false            -- the binds of a submap are its own business
function hl.define_submap(name, ...)
    local args = { ... }
    for i, arg in ipairs(args) do
        if type(arg) == "function" then
            args[i] = function(...)
                inside = true
                local fine, problem = pcall(arg, ...)
                inside = false
                if not fine then error(problem, 0) end
            end
        end
    end
    return real_submap(name, table.unpack(args))
end

function hl.bind(key, action, options)
    if inside or type(key) ~= "string" then return real_bind(key, action, options) end
    local id = M.plain(key)
    local to = moved[id]
    if to == false then return end
    local given = options
    if names[id] then
        given = {}
        for k, v in pairs(options or {}) do given[k] = v end
        given.description = given.description or names[id]
    end
    if type(to) == "string" then
        if pcall(real_bind, to, action, given) then return end
    end
    if given ~= options and pcall(real_bind, key, action, given) then return end
    return real_bind(key, action, options)
end

function M.own()
    for _, one in ipairs(type(chosen.own) == "table" and chosen.own or {}) do
        pcall(function()
            real_bind(one.key, hl.dsp.exec_cmd(one.run), { description = one.name })
        end)
    end
end

return M
