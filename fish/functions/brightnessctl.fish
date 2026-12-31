function brightnessctl --description 'brightnessctl, on the backlight that drives the panel'
    # A hybrid laptop has two backlights. The NVIDIA one comes first and drives
    # nothing, so without a device "set 70%" says it worked and changes nothing.
    set -l panel
    if not string match -qr -- '^(-[a-zA-Z]*[dl]|--device|--list)' $argv
        and not string match -qr -- 'leds' $argv
        set panel (command ls /sys/class/backlight 2>/dev/null | string match -v 'nvidia*')[1]
    end
    if test -n "$panel"
        command brightnessctl -d $panel $argv
    else
        command brightnessctl $argv
    end
end
