# repo-watch: say what needs pulling when you enter a repo.
# Install: copy to ~/.config/fish/conf.d/repo-watch.fish (needs repo-watch on PATH).
status is-interactive; or return

function __repo_watch_pwd --on-variable PWD
    status is-command-substitution; and return
    set -l root (command git rev-parse --show-toplevel 2>/dev/null)
    test "$root" = "$__repo_watch_root"; and return  # still in the same repo
    set -g __repo_watch_root "$root"
    test -n "$root"; and command -q repo-watch; and command repo-watch enter "$root"
end

set -g __repo_watch_root ""
__repo_watch_pwd  # the directory the shell started in
