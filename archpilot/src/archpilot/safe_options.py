"""Options known to change nothing, for programs that also have harmful ones.

The gate used to name the harmful options instead. That list was never complete:
`sort --compress-program`, `less +!cmd`, `git fetch --upload-pack`, shortened
spellings (`--outp`) and letters joined together (`-uo`) all passed. Here an
option nobody listed asks. A program without an entry has no harmful option.
"""

from __future__ import annotations

import re

#: program: (letters without a value, letters with one, long names)
_OPTIONS: dict[str, tuple[str, str, str]] = {
    "sort": ("bdfgiMhnRrVcCmsuz", "kSt",
             "key field-separator reverse unique numeric-sort human-numeric-sort version-sort general-numeric-sort "
             "ignore-case stable check debug zero-terminated month-sort random-sort ignore-leading-blanks "
             "dictionary-order merge parallel buffer-size"),
    "uniq": ("cduizD", "fsw", "count repeated unique ignore-case zero-terminated skip-fields skip-chars check-chars"),
    "fd": ("HIusigFalLp01q", "dteEScj",
           "hidden no-ignore no-ignore-vcs unrestricted case-sensitive ignore-case glob fixed-strings absolute-path "
           "list-details follow full-path print0 max-results max-depth min-depth exact-depth type extension exclude "
           "size changed-within changed-before owner color threads and quiet prune strip-cwd-prefix"),
    "rg": ("isSwxvclnNoHIuUFPpqzaL0.", "ABCefgtTmrMjEd",
           "ignore-case case-sensitive smart-case word-regexp line-regexp invert-match count count-matches "
           "files-with-matches files-without-match line-number no-line-number only-matching with-filename no-filename "
           "hidden no-ignore no-ignore-vcs unrestricted multiline fixed-strings pcre2 pretty quiet text follow null "
           "after-context before-context context regexp glob iglob type type-not type-list max-count max-depth "
           "max-columns max-filesize replace threads encoding files sort sortr stats json vimgrep heading no-heading "
           "color colors trim column passthru no-messages no-config"),
    "ag": ("isSwvclLnoQuUatHz", "ABCmGg",
           "ignore-case case-sensitive smart-case word-regexp invert-match count files-with-matches hidden literal "
           "nocolor color nogroup group nobreak noheading numbers nonumbers depth ignore stats"),
    "tree": ("adfilxpshugDFrtcCnSAJXNqvQ", "LPI",
             "noreport dirsfirst filesfirst metafirst du prune gitignore filelimit charset si inodes device sort "
             "timefmt matchdirs ignore-case"),
    "bat": ("npAf", "rlH",
            "plain number language line-range style color paging theme show-all wrap tabs highlight-line decorations "
            "file-name list-themes list-languages terminal-width diff"),
    "less": ("RSNFXiInreEMqs", "", ""),
    "more": ("dflcpsu", "n", "silent logical no-pause print-over clean-print squeeze plain lines"),
    "file": ("biLzsr0kNh", "F", "brief mime mime-type mime-encoding dereference extension raw no-pad"),
    "wl-paste": ("nlp", "t", "no-newline list-types primary type"),
    "eww": ("", "", "toggle"),
    "git": ("abilnopqrstuvwzU0123456789P", "SGL",
            "no-pager no-optional-locks stat numstat shortstat name-only name-status summary patch no-patch cached "
            "staged oneline graph decorate no-decorate all branches tags remotes format pretty abbrev-commit abbrev "
            "since until after before author committer grep max-count skip reverse follow first-parent merges "
            "no-merges date color no-color word-diff color-words unified ignore-all-space ignore-space-change "
            "ignore-blank-lines find-renames find-copies diff-filter porcelain short branch untracked-files ignored "
            "show-stash long list contains no-contains merged no-merged sort points-at show-current verbose quiet "
            "message amend no-edit update intent-to-add dry-run prune depth show-toplevel abbrev-ref verify "
            "show-prefix show-cdup is-inside-work-tree is-bare-repository always dirty match exact-match modified "
            "deleted others exclude-standard stage full-name left-right count no-ext-diff exit-code check raw text "
            "no-renames root signoff allow-empty minimal patience histogram submodule cc show-signature get-url "
            "track no-track annotate"),
}
_OPTIONS["systemctl"] = ("alqr", "ptno", "user system no-pager all type state property value lines output full failed "
                         "no-legend quiet plain")
_SHORT = {name: (set(plain), set(valued)) for name, (plain, valued, _long) in _OPTIONS.items()}
_LONG = {name: set(long.split()) for name, (_plain, _valued, long) in _OPTIONS.items()}

#: Options that may stand before the subcommand. None takes a value, or its value
#: would be read as the subcommand: `systemctl -p status stop x` stops x.
_BEFORE = {"git": {"--no-pager", "-P", "--no-optional-locks"},
           "systemctl": {"--user", "--system", "--no-pager", "-q", "--quiet"}}


def after_program(verb: str, tokens: list[str]) -> list[str]:
    """The words from the subcommand on."""
    rest = tokens[1:]
    while rest and rest[0] in _BEFORE.get(verb, ()):
        rest = rest[1:]
    return rest


def has_options(verb: str) -> bool:
    return verb in _OPTIONS or verb in ("find", "printf")


#: find spells its tests with one dash, so letters cannot be read one by one.
_FIND = set("""name iname path ipath wholename iwholename lname ilname regex iregex regextype type xtype maxdepth
    mindepth mtime mmin ctime cmin atime amin newer size empty perm user group nouser nogroup print print0 printf ls
    not o a and or prune xdev mount L H P quit follow executable readable writable links inum samefile depth daystart
    true false noleaf""".split())


def unknown_option(verb: str, tokens: list[str]) -> str | None:
    """The first option of this call that nobody has checked, or None."""
    args = tokens[1:]
    if verb == "printf":                            # -v sets a variable, PATH for one; only the first word counts
        return args[0] if args and args[0].startswith("-") and args[0] not in ("-", "--") else None
    if verb == "find":
        for word in args:
            if word.startswith("-") and not re.fullmatch(r"-\d.*|-newer[aBcmt]{2}|-", word) and word[1:] not in _FIND:
                return word
        return None
    if verb not in _OPTIONS:
        return None
    plain, valued = _SHORT[verb]
    for word in args:
        if verb in ("less", "more") and word.startswith("+"):
            return word                             # +!cmd runs it
        if word == "--":
            continue                                # it may be the value of the option before it
        if word.startswith("--"):
            if word[2:].split("=", 1)[0] not in _LONG[verb]:
                return word
        elif word.startswith("-"):
            for letter in word[1:]:
                if letter in valued:
                    if verb == "tree" and not word.endswith(letter):
                        return word                 # tree reads on: -Po FILE is -P and -o
                    break                           # the rest is its value
                if letter not in plain:
                    return word
    return None
