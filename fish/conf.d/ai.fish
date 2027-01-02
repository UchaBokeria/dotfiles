# Alt+A: what stands on the prompt in plain words becomes one command.
status is-interactive; or exit

function _ai_prompt
    set -l wish (commandline | string collect)
    test -n "$wish"; or return
    echo
    if set -l found (command ai -d -- $wish)
        commandline -r -- "$found"
    end
    commandline -f repaint
end

for mode in default insert
    bind -M $mode alt-a _ai_prompt
end
