"""Commands ask mode used to run unattended although they can do anything."""

from __future__ import annotations

import pytest

from archpilot import paths, policy
from archpilot.policy import Verdict


def verdict(command):
    return policy.classify("Bash", {"command": command}, str(paths.DOTFILES))[0]


@pytest.mark.parametrize("command", [
    # The Lua config evaluates these: any code at all.
    """hyprctl eval 'os.execute("touch /tmp/x")'""",
    """hyprctl repl 'os.execute("x")'""",
    """hyprctl -i 0 eval 'x()'""",
    """hyprctl dispatch 'hl.dsp.exec_cmd("touch /tmp/x")'""",
    """hyprctl dispatch 'hl.dsp.exec_raw("x")'""",
    """hyprctl dispatch 'os.execute("x")'""",
    """hyprctl dispatch 'hl.dsp.focus({window=os.execute("x")})'""",
    """hyprctl dispatch 'hl.dsp.focus("a") os.execute("x")'""",
    """hyprctl dispatch 'hl.dsp.send_shortcut({key="Return"})'""",
    """hyprctl --batch 'dispatch exec touch /tmp/x'""",
    """hyprctl clients --batch 'dispatch exec touch /tmp/x'""",
    """hyprctl clients --batch='dispatch exec touch /tmp/x'""",
    "hyprctl dispatch -j exec 'touch /tmp/x'",
    "hyprctl keyword -i 0 exec kitty",
    """hyprctl 'eval os.execute("x")'""",
    "hyprctl 'dispatch exec' 'touch /tmp/x'",
    "hyprctl /eval 'x()'",
    "hyprctl clients {--batch,'dispatch exec x'}",
    "hyprctl clients $FLAGS",
    # The shell expands what stands outside the quotes.
    """hyprctl dispatch 'hl.dsp.focus("'*'")'""",
    """hyprctl dispatch 'hl.dsp.focus('{'"a"',--batch}')'""",
    """hyprctl dispatch 'hl.dsp.focus("a")' {--batch,x}""",
    """hyprctl dispatch 'hl.dsp.focus("a")' 'x'""",
    """hyprctl dispatch hl.dsp.focus\\(\\{window=\\"a\\"\\}\\)""",
    "hyprctl dispatch workspace ~",
    "hyprctl clients *",
    "hyprctl clients /--batch",
    "hyprctl clients plugin load /tmp/a.so /--batch",
    "hyprctl dispatch workspace 3 /--batch",
    """hyprctl 'clients'""",
    "hyprctl clients > /tmp/elsewhere",
    """hyprctl dispatch "hl.dsp.focus({ window = '$X' })\"""",
    """hyprctl dispatch "hl.dsp.focus({ window = '${X}' })\"""",
    "hyprctl {eval,'x()'}",
    "hyprctl",
    "hyprctl kill",
    "hyprctl setprop active opacity 0",
    "hyprctl plugin load /tmp/a.so",
    # A second command on the next line was never looked at.
    "ls\ntouch /tmp/x",
    "cat a\r\nrm -r notes",
    # Not continuations, although a backslash ends the line.
    "ls \\\\\ntouch /tmp/x",
    "cat <<E\nx\\\nE\ntouch /tmp/x",
    "ls # \\\ntouch /tmp/x",
    "ls 'a\\\n' ; touch /tmp/x",
    "ls <(touch /tmp/x)",
    # Redirects the pattern skipped.
    "echo x 2>/etc/hosts",
    "echo x &>/home/elsewhere",
    "ls >&/tmp/elsewhere",
    # Read-only verbs made to write or run something.
    "git diff --output=/tmp/x",
    "git diff {--output=/tmp/x,}",
    "git diff {,}--output=/tmp/x",
    "git diff {,}'--output=/tmp/x'",
    "git diff {,}{,}--output=/tmp/x",
    "find . {,}-delete",
    "git diff HEAD${IFS}--output=/tmp/x",
    "git diff HEAD$IFS--output=/tmp/x",
    """git diff "$UNSET"--output=/tmp/x""",
    """git diff "$*"--output=/tmp/x""",
    "git diff $'a\\' {--output=/tmp/x,} \\''",
    """git diff $"a" --stat""",
    "git diff {'--output=/tmp/x',}",
    "git diff -{-output=/tmp/x,p}",
    "git diff ''{--output=/tmp/x,}",
    "git diff ''-{-output=/tmp/x,p}",
    "sort ''-{o,u} /tmp/x",
    "git diff {a,{--output=/tmp/x,b}}",
    "git log --ext-diff",
    "GIT_EXTERNAL_DIFF='touch x' git diff",
    "env LD_PRELOAD=/tmp/a.so ls",
])
def test_asks(command):
    assert verdict(command) is Verdict.ASK, command


@pytest.mark.parametrize("command", [
    "hyprctl -j clients",
    "hyprctl -j monitors all",
    "hyprctl clients -j",
    "hyprctl clients -j 2>/dev/null",
    "hyprctl clients -j | jq length",
    """hyprctl dispatch "hl.dsp.focus({ workspace = '3' })\"""",
    "hyprctl dispatch workspace -1",
    "ls *.{png,jpg}",
    "ls $HOME/notes",
    """ls "$HOME/my notes\"""",
    "grep -c '^a$' file",
    'grep -c "^a$" file',
    "ls src/{a,b}/c",
    "grep -c '{--x,y}' file",
    "hyprctl reload",
    "hyprctl plugin list",
    "hyprctl dispatch workspace 3",
    """hyprctl dispatch 'hl.dsp.focus({ window = "class:^(kitty)$" })'""",
    """hyprctl dispatch 'hl.dsp.submap("reset")'""",
    """hyprctl dispatch 'hl.dsp.window.close()'""",
    "ls\ngrep -c x file",
    "echo hi > /dev/null",
    "ls 2>&1 | head -3",
    "echo hi >&2",
    "LC_ALL=C sort file",
])
def test_still_runs(command):
    assert verdict(command) is Verdict.ALLOW, command
