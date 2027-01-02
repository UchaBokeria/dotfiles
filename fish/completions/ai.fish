complete -c ai -f
complete -c ai -s d -l do -d 'one command that does this, on your prompt'
complete -c ai -s w -l web -d 'look it up on the web first'
complete -c ai -s c -l continue -d 'go on with the last conversation'
complete -c ai -s i -l image -r -F -d 'a picture to look at'
complete -c ai -s f -l file -r -F -d 'a text file to read, or sound'
complete -c ai -s o -l out -r -F -d 'where the result goes'
complete -c ai -s m -l model -x -a '(command ai --models 2>/dev/null | string match -rg "^  (\S+)")' -d model
complete -c ai -s t -l think -x -a 'off low high max' -d 'how long it thinks first'
complete -c ai -l chat -d 'a longer talk'
complete -c ai -l list -d 'all chats'
complete -c ai -l open -x -d 'go on with a chat of the list'
complete -c ai -l start -d 'load the model'
complete -c ai -l stop -d 'unload the model'
complete -c ai -l status -d 'what runs now'
complete -c ai -l models -d 'all models'
for mode in ask plan accept bypass
    complete -c ai -l $mode -d 'what it may do'
end
