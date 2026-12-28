# =========================
# Interactive only
# =========================
if status is-interactive
    if not set -q TMUX
        if not set -q START_TMUX
	    tmux has-session -t default 2>/dev/null \
		|| tmux new-session -d -s default

	    tmux attach -t default
	end
    end
end

# =========================
# Bun
# =========================
set -Ux BUN_INSTALL $HOME/.bun
fish_add_path $BUN_INSTALL/bin

set --universal nvm_default_version latest
set -U fish_user_paths /usr/local/bin $fish_user_paths

# The desktop decides when it has an opinion (hypr/lua/laptop.lua).
set -q ELECTRON_OZONE_PLATFORM_HINT; or set -gx ELECTRON_OZONE_PLATFORM_HINT x11
fish_add_path $HOME/.cargo/bin

# =========================
# Aliases
# =========================

alias ls='eza --icons -X --color --hyperlink -@ -Z --git -a'
alias ll='eza --icons -X --color --hyperlink -@ -Z --git -a -l'
alias grep='grep --color=auto'
export EDITOR=vim visudo


# =========================
# Prompt (fish-native)
# =========================
function fish_prompt
    set_color cyan
    printf '[%s@%s %s]$ ' (whoami) (hostname -s) (prompt_pwd)
    set_color normal
end

fish_vi_key_bindings
set -U EDITOR nvim

bind ctrl-y accept-autosuggestion 

# Guarded, both of them. zoxide is in the OPTIONAL shell-tools group, so a
# core-only install had fish printing "Unknown command: zoxide" on every
# startup - and because fish then exits non-zero, it took the installer's
# `fish-universals` and `fish-plugins` steps down with it.
command -q zoxide; and zoxide init fish | source
command -q starship; and starship init fish | source







# Go
fish_add_path "$HOME/go/bin"

# opencode
fish_add_path "$HOME/.opencode/bin"
abbr -a oc 'opencode'
abbr -a oca 'opencode --auto'
abbr -a ocask 'opencode --agent ask'
abbr -a ocr 'opencode run'
abbr -a ocplan 'opencode --agent plan'
abbr -a ocs 'ocstatusline start --server http://127.0.0.1:4096'

# bun
set --export BUN_INSTALL "$HOME/.bun"
set --export PATH $BUN_INSTALL/bin $PATH

fish_add_path "$HOME/.spicetify"
export PATH="$HOME/.local/bin:$PATH"

set -x QT_QPA_PLATFORM wayland
fish_add_path "$HOME/.platformio/penv/bin"


if test -f ~/.config/fish/nuc.fish
    source ~/.config/fish/nuc.fish
end

# added by wa install.sh
fish_add_path $HOME/.local/bin
