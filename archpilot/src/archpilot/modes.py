"""Ask vs Action, expressed as CLI flags rather than prompt text.

The distinction is enforced by the engine, not by asking the model nicely:
  ask    - `--permission-mode manual` + `--disallowedTools Write Edit NotebookEdit`
           (NOT `plan`: its system prompt made every answer open with
           "this is not a planning task"); the hook refuses mutations outright
  action - `--permission-mode acceptEdits` plus the PreToolUse approval gate
  bypass - the same flags; the hook lets everything through except what is
           refused in every mode, and still asks before something is deleted

Flags here were validated against Claude Code 2.1.237; see docs/hook-contract.md
for the ones that bit (notably `--mcp-config '{}'` being invalid).
"""

from __future__ import annotations

import json

from pathlib import Path

ASK = "ask"
BYPASS = "bypass"
ACTION = "action"
#: In the order they are shown and cycled.
MODES = (ASK, BYPASS, ACTION)

#: Cycle orders for the clickable status-bar chips.
#: FABLE: `:fable` is accepted as a directive and by `:model`, so it belongs
#: in the cycle too — otherwise a turn can run on a model the chip can never
#: reach again.
MODEL_CYCLE = ("haiku", "sonnet", "opus", "fable")
#: Reasoning effort. Lower is cheaper and faster; on a subscription that is
#: rate-limit budget, so this is worth having one click away.
# U9: `ultra` is real on the newest Codex models (verified in
# ~/.codex/models_cache.json). Claude's --effort rejects unknown levels, so
# passing ultra on Claude fails the turn — but refusing it everywhere would
# strand Codex users; the daemon validates per engine via _models_for, and
# codex_argv clamps via codex_effort().
EFFORT_CYCLE = ("low", "medium", "high", "xhigh", "max", "ultra")


CLAUDE = "claude"
CODEX = "codex"
OPENCODE = "opencode"
LOCAL = "local"
#: Cycle order for the engine chip and ctrl+alt+tab. `local` is left out where
#: ~/ai does not exist (Daemon._engines).
ENGINE_CYCLE = (CLAUDE, CODEX, OPENCODE, LOCAL)

#: How long the local model may think first. Its own scale: "off" is the only
#: way to an answer at once, and it knows nothing between low and high.
LOCAL_EFFORTS = ("off", "low", "high", "max")

#: Codex has no PreToolUse hook to route through, so on that engine the sandbox
#: IS the mode: ask cannot write anywhere, action can write only inside the
#: session's working directory. Bypass has no sandbox, and no gate either: Codex
#: does not ask before it deletes.
CODEX_SANDBOX = {"ask": "read-only", "action": "workspace-write",
                 "bypass": "danger-full-access"}

#: Reasoning levels used when the model catalogue does not say.
#: U9: the newest models advertise `max` and `ultra`; the fallback covers
#: them so codex_effort() never raises on a level the account offers.
CODEX_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")


def cycle(values: tuple[str, ...], current: str) -> str:
    """Next value after `current`, wrapping. Unknown values restart the cycle."""
    try:
        return values[(values.index(current) + 1) % len(values)]
    except ValueError:
        return values[0]

#: Every ~20 configured MCP servers would otherwise load their tool schemas
#: into every single turn. On a subscription that is pure rate-limit waste, so
#: none load by default. The empty value MUST carry the mcpServers key -
#: '{}' is rejected outright.
#: Naming servers in config `[mcp] servers` opts those back in - that is how
#: you would enable e.g. the chrome or telegram integrations here.
_NO_MCP = ("--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}')


def mcp_args(servers: tuple[str, ...] = ()) -> list[str]:
    if not servers:
        return list(_NO_MCP)
    # Load the user's real MCP config but keep only the named servers.
    import json as _json
    from pathlib import Path as _Path
    try:
        raw = _json.loads((_Path.home() / ".claude.json").read_text())
        available = raw.get("mcpServers") or {}
    except (OSError, ValueError):
        available = {}
    chosen = {name: available[name] for name in servers if name in available}
    return ["--strict-mcp-config", "--mcp-config", _json.dumps({"mcpServers": chosen})]

#: Suppress user/project/local settings so the daemon's --settings file is the
#: only source of hooks. Prevents the user's own hooks firing on our turns.
_ISOLATED_SETTINGS = ("--setting-sources", "")

SYSTEM_PROMPT_SUFFIX = """
You are ArchPilot, a system-wide assistant embedded in an Arch Linux / Hyprland
desktop. Answers are rendered in a small on-screen widget, so be brief and
concrete. Prefer a direct answer over a preamble.

When your answer implies a concrete, safe command the user would plausibly want
to run right now, emit it as a fenced block tagged archpilot-action containing
only that command. Emit at most one such block, and never emit one for purely
informational answers (weather, definitions, explanations, status questions).

Always write at least one sentence of prose alongside it. Never reply with an
action block as the entire answer - the block is rendered as a button, so a
reply containing only a block shows the user a button with no explanation.

Never mention your own modes, tools, permissions or planning workflow. The user
sees a chat window, not a coding agent - "this is not a planning task" or "I
cannot edit files in this mode" is noise to them. Answer, or say plainly what
you would need in order to.
""".strip()


#: For the engines with a shell. The local AI has a tool of its own for this.
LOOK = """
When the user talks about their screen, a window, the desktop, or how something
of the rice looks, look for yourself instead of asking: run `archpilot look`
(or `archpilot look window` for only the window they use) and read the picture
whose path it prints. Skip it when a picture of the screen is already attached.
""".strip()


def system_prompt(machine: str = "", engine: str = CLAUDE) -> str:
    """The standing instructions, as every engine receives them."""
    parts = [machine, SYSTEM_PROMPT_SUFFIX, "" if engine == LOCAL else LOOK]
    return "\n\n".join(part for part in parts if part)


def build_argv(
    *,
    mode: str,
    session_id: str,
    model: str,
    settings_file: Path,
    resume: bool = False,
    effort: str | None = None,
    machine: str = "",
    mcp_servers: tuple[str, ...] = (),
) -> list[str]:
    """Assemble the `claude` argv for one session."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")

    argv = ["claude", "-p", "--model", model]

    # --session-id sets a NEW session's id (this is what makes the conversation
    # resumable from a terminal); --resume reattaches to an existing one.
    argv += ["--resume", session_id] if resume else ["--session-id", session_id]

    prompt = system_prompt(machine)

    # NOTE: --disable-slash-commands is deliberately absent. Without it
    # `/compact`, `/clear` and any installed skill or plugin command work from
    # this window exactly as they do in a terminal session.
    argv += [
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--include-partial-messages",
        "--verbose",
        "--append-system-prompt", prompt,
        "--settings", str(settings_file),
    ]
    if effort:
        if effort not in EFFORT_CYCLE:
            raise ValueError(f"unknown effort {effort!r}")
        # `ultra` is Codex's top rung; Claude warns and drops to its default.
        argv += ["--effort", "max" if effort == "ultra" else effort]

    argv += [*_ISOLATED_SETTINGS, *mcp_args(mcp_servers)]

    if mode == ASK:
        # Not `plan`: its system prompt made every answer begin "this is not a
        # planning task". The write tools are removed outright instead, so ask
        # still cannot modify anything, and the PreToolUse hook refuses any
        # mutating Bash rather than prompting for it.
        argv += ["--permission-mode", "manual"]
        argv += ["--disallowedTools", "Write", "Edit", "NotebookEdit"]
    else:
        argv += ["--permission-mode", "acceptEdits"]

    return argv


#: opencode agents by mode. Ask runs the read-only `plan` agent (the only
#: structural read-only story this engine has — there is no PreToolUse hook
#: and no sandbox). Action runs the default agent; its tools are governed by
#: opencode's own permission config, NOT by ArchPilot's gate. The repo's
#: opencode.json ships `"*": "allow"` — tighten it or ask mode is the only
#: safe mode. NEVER pass --auto (auto-approves everything).
OPENCODE_AGENT = {"ask": "plan", "action": "build", "bypass": "build"}
OPENCODE_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")


def opencode_argv(
    *,
    mode: str,
    cwd: Path,
    model: str = "",
    effort: str | None = None,
    session_id: str = "",
    binary: str = "opencode",
    agent: str = "",
) -> list[str]:
    """Assemble one turn's `opencode run` argv (message positional, no stdin).

    Probed 2026-09-25: the `-` stdin form hangs with `--dir` (no output
    until timeout-killed), and bare `run` rejects --dir AND --variant as
    "Unrecognized flag" despite listing both in --help. The working shape
    passes the message positionally, sets the directory via the process cwd
    instead of --dir, and skips --variant (effort stays a daemon-side chip
    with no CLI mapping on this engine for now).
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    argv = [binary, "run", "--format", "json"]
    if mode == ASK:
        # The read-only rules travel in the environment (opencode_ask_env),
        # and only a private server reads this process's environment: the
        # default background service would ignore them.
        argv.append("--standalone")
    if session_id:
        argv += ["-s", session_id]
    # opencode only takes "provider/model"; anything else ("default", a Claude
    # alias left on the tab) would fail the turn, so opencode picks its own.
    if "/" in model:
        argv += ["-m", model]
    argv += ["--agent", agent or OPENCODE_AGENT[mode]]
    return argv


#: Everything off, then reading and searching back on. Last matching rule wins.
OPENCODE_READ_ONLY = (
    ("*", "*", "deny"),
    ("read", "*", "allow"),
    ("read", "*.env", "deny"),
    ("read", "*.env.*", "deny"),
    ("read", "*.env.example", "allow"),
    ("external_directory", "*", "allow"),
    ("glob", "*", "allow"),
    ("grep", "*", "allow"),
    ("webfetch", "*", "allow"),
    ("websearch", "*", "allow"),
)


def opencode_ask_env(agent: str = "", inherited: str = "") -> dict[str, str]:
    """Environment that makes the ask agent actually read-only.

    The built-in `plan` agent is not: a global `"*": "allow"` permission in
    the user's opencode config is appended after its `edit: deny`, so it wrote
    files and ran commands (opencode 2.5). Inline config is applied after both
    the global and the project files, so these rules have the last word.
    """
    try:
        config = json.loads(inherited) if inherited.strip() else {}
    except ValueError:
        config = {}
    if not isinstance(config, dict):
        config = {}
    agents = config.get("agents")
    agents = dict(agents) if isinstance(agents, dict) else {}
    name = agent or OPENCODE_AGENT[ASK]
    entry = agents.get(name)
    entry = dict(entry) if isinstance(entry, dict) else {}
    entry["permissions"] = [
        {"action": action, "resource": resource, "effect": effect}
        for action, resource, effect in OPENCODE_READ_ONLY]
    agents[name] = entry
    config["agents"] = agents
    return {"OPENCODE_CONFIG_CONTENT": json.dumps(config)}


def codex_effort(effort: str, supported: tuple[str, ...] = ()) -> str:
    """The strongest level the model offers that does not exceed `effort`.

    ArchPilot's scale ends at `max`; not every Codex model goes that far
    (gpt-5.5 stops at xhigh), and an unsupported value fails the turn.
    """
    levels = tuple(supported) or CODEX_EFFORTS
    if effort in levels:
        return effort
    if effort not in EFFORT_CYCLE:
        raise ValueError(f"unknown effort {effort!r}")
    for candidate in reversed(EFFORT_CYCLE[: EFFORT_CYCLE.index(effort) + 1]):
        if candidate in levels:
            return candidate
    return levels[0]


def codex_argv(
    *,
    mode: str,
    cwd: Path,
    model: str = "",
    effort: str | None = None,
    thread_id: str = "",
    binary: str = "codex",
    supported: tuple[str, ...] = (),
) -> list[str]:
    """Assemble one turn's `codex exec` argv. The prompt arrives on stdin ("-")."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    sandbox = CODEX_SANDBOX[mode]

    argv = [binary, "exec"]
    if thread_id:
        # `resume` itself takes neither --sandbox nor -C, so the directory is
        # the process's own cwd. The sandbox is given twice: as `exec`'s own
        # flag, and as the override 0.177 marks deprecated. Losing it would
        # leave the thread on the config's default, which may be full access.
        argv += ["--sandbox", sandbox, "resume", "-c", f'sandbox_mode="{sandbox}"']
    else:
        argv += ["--sandbox", sandbox, "-C", str(cwd)]
    argv += ["--json", "--skip-git-repo-check"]
    if model and model != "default":
        argv += ["-m", model]
    if effort:
        argv += ["-c", f'model_reasoning_effort="{codex_effort(effort, supported)}"']
    if thread_id:
        argv.append(thread_id)
    argv.append("-")
    return argv
