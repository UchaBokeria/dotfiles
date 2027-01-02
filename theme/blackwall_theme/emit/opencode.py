"""opencode/themes/blackwall.json - the palette for the opencode terminal client.

It lives in opencode's own folder for a person's themes, so an update of the program
does not touch it. Like the other terminal programs it gets flat colours only; the
background is "none", so kitty's glass shows through.
"""

from __future__ import annotations

import json

from ..tokens import Tokens


def opencode(tokens: Tokens) -> str:
    t, p = tokens, tokens.palette
    bg, fg, accent, link = t.bg, t.fg, t.accent, t.link
    muted, faint = t.muted.over(bg), t.faint.over(bg)
    raised, raised_hi, edge = bg.mix(fg, 0.05), bg.mix(fg, 0.10), bg.mix(fg, 0.16)
    added, removed = bg.mix(t.good, 0.16), bg.mix(t.bad, 0.16)
    colours = {
        "primary": accent, "secondary": link, "accent": accent,
        "error": t.bad, "warning": t.warn, "success": t.good, "info": link,
        "text": fg, "textMuted": muted,
        "backgroundPanel": raised, "backgroundElement": raised_hi,
        "border": edge, "borderActive": accent, "borderSubtle": bg.mix(fg, 0.09),
        "diffAdded": t.good, "diffRemoved": t.bad, "diffContext": muted, "diffHunkHeader": link,
        "diffHighlightAdded": t.good, "diffHighlightRemoved": t.bad,
        "diffAddedBg": added, "diffRemovedBg": removed, "diffContextBg": raised,
        "diffLineNumber": faint,
        "diffAddedLineNumberBg": added, "diffRemovedLineNumberBg": removed,
        "markdownText": fg, "markdownHeading": accent, "markdownLink": link, "markdownLinkText": link,
        "markdownCode": t.good, "markdownBlockQuote": muted, "markdownEmph": t.warn, "markdownStrong": fg,
        "markdownHorizontalRule": edge, "markdownListItem": accent, "markdownListEnumeration": link,
        "markdownImage": link, "markdownImageText": link, "markdownCodeBlock": fg,
        "syntaxComment": faint, "syntaxKeyword": p[5], "syntaxFunction": p[4], "syntaxVariable": fg,
        "syntaxString": p[2], "syntaxNumber": p[3], "syntaxType": p[6], "syntaxOperator": muted,
        "syntaxPunctuation": muted,
    }
    theme = {name: colour.hex6 for name, colour in colours.items()}
    return json.dumps({"$schema": "https://opencode.ai/theme.json",
                       "theme": {**theme, "background": "none"}}, indent=2) + "\n"
