#!/bin/sh
# A laptop panel has a backlight; an external monitor answers over DDC.
if grep -qs Battery /sys/class/power_supply/BAT*/type; then
    exec ~/.config/.dotfiles/blackwall/scripts/blackwall-power brightness
fi
ddcutil getvcp 10 2>/dev/null \
| awk -F'=' '{print $2}' \
| awk -F',' '{print int($1)}'
