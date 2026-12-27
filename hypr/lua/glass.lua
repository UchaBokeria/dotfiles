-- Liquid glass, from the hyprglass plugin.
--
-- Hyprland's own blur only smears what is behind a surface. hyprglass treats a
-- surface as a thick slab of glass instead: flat in the middle, where light
-- passes almost straight through (blur, plus a slight dome), and curved at the
-- edge, where it bends outward, pulls in what lies just beyond the surface and
-- splits into colours. A highlight catches the top rim and a shadow sits on
-- the bottom one. Middle is blur, edges are glass; `edge_thickness` is where
-- one becomes the other.
--
-- The tuning is restraint. Apple's material is desaturated, low in contrast
-- and refracts gently - it sits behind the content and stays out of the way.
-- Every knob turned up gives a windscreen in the rain, not glass. The plugin's
-- defaults are already close to Apple's, so the presets below move a few of
-- them on purpose, and the tint comes from the wallpaper like every other
-- colour in the rice.
--
-- The plugin is built and installed by `blackwall-glass install`. Without the
-- .so this file does nothing, and the compositor blur in rules.lua stays in
-- charge - a fresh machine still boots into a working rice.

local SO = os.getenv("HOME") .. "/.local/share/blackwall/hyprglass/hyprglass.so"

local function exists(path)
    local f = io.open(path, "rb")
    if f then f:close() end
    return f ~= nil
end

-- hl.plugin.load is DECLARATIVE, exactly like `plugin =` in the .conf: it adds
-- the path to a list that Hyprland empties at the start of every reload. After
-- the config has run, Hyprland loads whatever is on the list and unloads
-- whatever is not, and reloads again if either changed. So this call has to
-- happen on every pass, unconditionally.
--
-- It was once guarded with `if not hl.plugin.hyprglass`. The plugin's
-- functions are registered before the config runs, so the second pass saw
-- them, skipped the call, and Hyprland unloaded the plugin. The pass after
-- that loaded it again, and the cycle never ended. Every reload also re-ran
-- the autostart, which left about 200 waybars running. It took the session
-- down (2026-09-12).
if exists(SO) then
    hl.plugin.load(SO)
end

-- On the very first pass the plugin is only queued, not loaded yet, so its
-- namespace is missing. Hyprland loads it right after and runs the config
-- again, and on that pass everything below applies.
--
-- Also: none of this does anything unless hyprland.lua actually requires this
-- file. The plugin's own author lost two hours to that one.
if not hl.plugin.hyprglass then
    return
end

local bw = require("colors")
local hg = hl.plugin.hyprglass

hg.config({
    -- Windows opt in by rule (below). Most windows here are opaque content -
    -- a browser, a chat app - and glass under an opaque window is GPU spent
    -- on pixels nobody can see. Layers are unaffected; they have their own
    -- whitelist.
    enabled = false,
    default_theme = "dark",
    default_preset = "blackwall",
    tint_color = bw.glass_tint,

    layers = {
        enabled = true,
        -- Re-render a panel's glass when what is behind it changes (a video,
        -- a scrolling terminal), capped so an idle scene costs nothing.
        live_resample = true,
        live_resample_fps = 30,
    },
})

-- Apple's own material is the waypoint, not the destination: it is built to
-- work for a billion people over every app ever written, so it is deliberately
-- conservative. This is built for one person, so it pushes where they cannot -
-- the three settings that actually read as glass rather than as blur are
-- refraction (light bending outward at the rim, dragging in what lies beyond
-- the window), chromatic aberration (blue bends most, so the rim fringes), and
-- the dome in the middle.
hg.preset("blackwall", {
    blur_strength        = 1.8,
    blur_iterations      = 3,
    -- The one that separates glass from blur. Below ~0.5 the edge just looks
    -- soft; here the rim visibly pulls the wallpaper in from outside.
    refraction_strength  = 0.72,
    chromatic_aberration = 0.45,
    fresnel_strength     = 0.68,
    specular_strength    = 0.78,
    -- Where the flat middle becomes the curved rim. 0.05 was a hairline; at
    -- 0.09 there is enough curve to see light bend through it.
    edge_thickness       = 0.09,
    lens_distortion      = 0.55,
    dark = {
        brightness   = 0.86,
        contrast     = 1.15,
        saturation   = 0.88,
        vibrancy     = 0.35,
        -- Pulls bright areas behind the glass down so text stays readable
        -- over a light wallpaper. This is the half that makes Apple's work
        -- over any background.
        adaptive_dim = 0.50,
    },
})

-- The laptop has a screen worth looking into: OLED, 243 dpi. Its glass is a
-- clear lens instead of frost - the wallpaper stays sharp enough to recognise,
-- bends and splits into colour in a narrow rim, and the rim mirrors what is
-- next to it. Frost comes in only where another window lies behind, which is
-- where text would fight text. The light comes from the top left everywhere.
--
-- A preset of the same name extends the first, so everything below that says
-- `inherits = "blackwall"` follows.
local laptop = require("hardware").laptop
if laptop then
    local lens = {
        blur_strength        = 0.55,
        blur_iterations      = 3,
        frost                = 0.85,
        frost_blur           = 2.4,
        edge_thickness_px    = 26,
        edge_height          = 44,
        refraction_strength  = 0.90,
        chromatic_aberration = 0.55,
        fresnel_strength     = 0.50,
        fresnel_tint         = 0.35,
        fresnel_reflection   = 0.60,
        specular_strength    = 0.90,
        specular_angle       = 325,
        bevel_strength       = 0.80,
        bevel_size           = 2.5,
        bevel_tint           = 0.30,
        bevel_angle          = 325,
        bevel_shadow         = 0.40,
        focus_light          = 0.50,
        lens_distortion      = 0.35,
        dark = {
            brightness   = 0.92,
            contrast     = 1.12,
            saturation   = 1.05,
            vibrancy     = 0.45,
            adaptive_dim = 0.42,
        },
    }
    hg.preset("blackwall", lens)
    hg.preset("blackwall_calm", { inherits = "blackwall", frost = 0, blur_strength = 0.9, blur_iterations = 2 })
end

-- Panels hold text read at a glance - the launcher, notifications, the
-- control centre. More frost and more dimming behind them, and less movement
-- at the rim, so the words never swim.
hg.preset("blackwall_panel", {
    inherits             = "blackwall",
    blur_strength        = 2.4,
    -- Still glass, but a panel is read, not looked at: half the rim movement
    -- of a window and a third of the dome, so a line of text never swims.
    refraction_strength  = 0.45,
    chromatic_aberration = 0.22,
    lens_distortion      = 0.18,
    edge_thickness       = 0.06,
    dark = {
        brightness   = 0.78,
        contrast     = 1.05,
        saturation   = 0.80,
        vibrancy     = 0.22,
        adaptive_dim = 0.62,
    },
})
if laptop then
    hg.preset("blackwall_panel", {
        inherits             = "blackwall",
        blur_strength        = 1.5,
        frost                = 0,
        edge_thickness_px    = 18,
        edge_height          = 30,
        refraction_strength  = 0.70,
        chromatic_aberration = 0.35,
        lens_distortion      = 0.10,
    })
end

-- ---- layers ---------------------------------------------------------------
-- Each call whitelists a namespace; anything not named here keeps Hyprland's
-- blur (rules.lua). An empty whitelist would mean EVERY layer, so this list is
-- never allowed to be empty.
--
-- mask_threshold is an alpha cut-off: pixels fainter than it get no glass.
-- Shadows count as visible content, so without it a panel with a drop shadow
-- gets a glass rectangle around the shadow's whole box. It sits above every
-- panel's shadow alpha and below its fill (the glass tokens are 55-74%).
--
-- waybar is deliberately absent: the bar is finished and stays on the
-- compositor's blur.
local layers = {
    "rofi",
    "bw_launcher",
    "bw_due",
    "notifications",               -- mako
    "swaync-control-center",
    "swaync-notification-window",
    "eww_ios",
    "eww_calendar",
    "eww_wifi",
}
for _, ns in ipairs(layers) do
    hg.layer(ns, { preset = "blackwall_panel", mask_threshold = 0.45 })
end

-- ---- windows --------------------------------------------------------------
-- Only windows that are actually translucent get glass. kitty draws its
-- background at 40%; Thunar and ArchPilot draw theirs from the glass tokens.
for _, class in ipairs({ "kitty", "[Tt]hunar", "dev\\.archpilot\\.ui", "[Xx]dg-desktop-portal-gtk",
    "org\\.kde\\.polkit-kde-authentication-agent-1", "qt[56]ct" }) do
    hl.window_rule({ match = { class = "^(" .. class .. ")$" }, tag = "+hyprglass_enabled" })
end

-- Small tools that paint a solid window. Their stylesheets cannot be made
-- see-through one by one, so the window as a whole is, a little.
for class, title in pairs({ ["org\\.pulseaudio\\.pavucontrol"] = ".*", ["blueman-.*"] = ".*",
    ["nm-connection-editor"] = ".*", ["org\\.remmina\\.Remmina"] = "Remmina Remote Desktop Client",
    ["virt-manager"] = "Virtual Machine Manager", ["org\\.kde\\.kcalc"] = ".*" }) do
    hl.window_rule({ match = { class = "^(" .. class .. ")$", title = "^(" .. title .. ")$" },
        tag = "+hyprglass_enabled", opacity = "0.88 0.84" })
end

-- Refraction over a playing video is GPU for nothing.
hl.window_rule({ match = { class = "^(mpv|vlc|imv)$" }, tag = "+hyprglass_disabled" })

-- THERE IS NO `fullscreen = true` RULE HERE, and there must not be one.
--
-- It looked harmless - a fullscreen window has no visible edge, so why spend
-- the GPU - but `tag = "+hyprglass_disabled"` is a tag, and a tag STAYS. The
-- window goes fullscreen once, picks the tag up, leaves fullscreen, and keeps
-- it. Over a session every window that ever went fullscreen loses glass
-- permanently: a terminal was carrying BOTH hyprglass_disabled and
-- hyprglass_enabled with fullscreen=0, and the browser beside it was tagged
-- disabled having been fullscreen for one video. That is what "the glass
-- stopped working" looks like from the outside - it degrades quietly, window
-- by window, and a reload does not bring it back because the tag survives.
--
-- If fullscreen really needs to skip the effect, it has to be something the
-- plugin re-evaluates per frame, not a tag applied once at a state change.
