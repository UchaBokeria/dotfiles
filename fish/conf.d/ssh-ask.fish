# ssh asks in the window of the rice instead of in the terminal. Not in a session
# that came in over ssh: its window would open on a screen nobody looks at.
if status is-interactive; and set -q WAYLAND_DISPLAY; and not set -q SSH_CONNECTION
    set -l ask ~/.config/.dotfiles/blackwall/scripts/blackwall-ssh-ask
    if test -x $ask
        set -gx SSH_ASKPASS $ask
        set -gx SSH_ASKPASS_REQUIRE prefer
        # git would send its own questions there too, a user name for example.
        set -q GIT_ASKPASS; or set -gx GIT_ASKPASS ""
    end
end
