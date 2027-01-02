function ai --wraps ai --description 'The local AI; with -d the command it finds lands on the prompt'
    set -l asks no
    for word in $argv
        switch $word
            case --
                break
            case -d --do
                set asks yes
        end
    end
    if test $asks = no; or not isatty stdout
        command ai $argv
        return
    end
    set -l found (command ai $argv)
    or return
    commandline -r -- "$found"
end
