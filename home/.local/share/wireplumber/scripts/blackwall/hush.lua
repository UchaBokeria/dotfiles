-- The sounds a silenced program makes itself.
--
-- A muted notification only hides its card; WhatsApp, Signal and the like play
-- their own sound beside it. `blackwall-quiet dnd-watch` knows which programs
-- are silenced and not in front of the reader, and writes their names (as in
-- application.process.binary) into the metadata "default" under
-- "blackwall.hush", one per line. What such a program starts to play goes to a
-- sink nobody hears. It is not muted: WirePlumber would remember that, and by a
-- name that many programs share ("Chromium").
--
-- What was heard once stays heard until it ends, so a voice message or a call
-- goes on when its window is left. No key, no daemon: everything sounds.
lutils = require ("linking-utils")
log = Log.open_topic ("s-blackwall")

local KEY, SINK = "blackwall.hush", "blackwall-hush"
local hushed, heard = {}, {}
local sink = nil

local function take (value)
  hushed = {}
  for name in (value or ""):gmatch ("[^\n]+") do hushed [name] = true end
  if next (hushed) and not sink then        -- lives in PipeWire, gone with WirePlumber
    sink = Node ("adapter", {
      ["factory.name"] = "support.null-audio-sink",
      ["node.name"] = SINK,
      ["node.description"] = "Silenced programs",
      ["media.class"] = "Audio/Sink/Internal",
      ["audio.rate"] = 48000, ["audio.channels"] = 2, ["audio.position"] = "FL,FR",
      ["node.virtual"] = "true",
      ["priority.session"] = 0, ["priority.driver"] = 0,
    })
    if sink then sink:activate (Feature.Proxy.BOUND) end
  end
end

SimpleEventHook {
  name = "blackwall/hush-list",
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "metadata-changed" },
      Constraint { "metadata.name", "=", "default" },
      Constraint { "event.subject.key", "=", KEY },
    },
  },
  execute = function (event)
    take (event:get_properties () ["event.subject.value"])
    event:get_source ():call ("schedule-rescan", "linking")
  end
}:register ()

SimpleEventHook {
  name = "blackwall/hush-target",
  before = { "linking/find-defined-target", "linking/find-default-target", "linking/find-best-target",
             "linking/find-filter-target", "linking/prepare-link" },
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "select-target" },
    },
  },
  execute = function (event)
    local _, om, si, props, flags, target = lutils:unwrap_select_target_event (event)
    if target or props ["media.class"] ~= "Stream/Output/Audio" then return end
    if not hushed [props ["application.process.binary"] or ""] or heard [si.id] then
      heard [si.id] = true
      return
    end
    local silent = om:lookup { type = "SiLinkable", Constraint { "node.name", "=", SINK } }
    if silent then
      log:info (si, "hushed: " .. props ["application.process.binary"])
      flags.has_defined_target = true
      event:set_data ("target", silent)
    end
  end
}:register ()

SimpleEventHook {
  name = "blackwall/hush-forget",
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "session-item-removed" },
      Constraint { "event.session-item.interface", "=", "linkable" },
    },
  },
  execute = function (event) heard [event:get_subject ().id] = nil end
}:register ()
