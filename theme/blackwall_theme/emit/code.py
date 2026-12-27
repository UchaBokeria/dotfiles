"""VS Code and Cursor, through their own settings.json.

A theme extension would need installing in each editor and a restart after every
wallpaper. Colour customisations sit on top of whatever theme is chosen and an
open window takes them at once. Only the three keys below are ours; `main`
merges them and keeps the rest of the file.

Editors draw no glass, so everything is flattened over the background.
"""

from __future__ import annotations

import json

from ..tokens import Tokens


def code(tokens: Tokens) -> str:
    t = tokens
    p = t.palette
    bg, fg, accent = t.bg, t.fg, t.accent
    muted, faint = t.muted.over(bg), t.faint.over(bg)
    raised, raised_hi = bg.mix(fg, 0.05), bg.mix(fg, 0.10)
    edge, side = bg.mix(fg, 0.14), bg.darken(0.18)
    chosen = bg.mix(accent, 0.24)

    ui = {
        "foreground": fg, "descriptionForeground": muted, "disabledForeground": faint, "icon.foreground": muted,
        "focusBorder": bg.mix(accent, 0.6), "errorForeground": t.bad, "textLink.foreground": t.link,
        "selection.background": chosen,
        "editor.background": bg, "editor.foreground": fg, "editorCursor.foreground": accent,
        "editor.selectionBackground": chosen, "editor.lineHighlightBackground": raised,
        "editor.findMatchBackground": bg.mix(accent, 0.45), "editor.findMatchHighlightBackground": bg.mix(accent, 0.2),
        "editorLineNumber.foreground": faint, "editorLineNumber.activeForeground": accent,
        "editorIndentGuide.background1": raised_hi, "editorIndentGuide.activeBackground1": edge,
        "editorGutter.addedBackground": t.good, "editorGutter.modifiedBackground": t.link, "editorGutter.deletedBackground": t.bad,
        "editorError.foreground": t.bad, "editorWarning.foreground": t.warn, "editorInfo.foreground": t.link,
        "editorWidget.background": raised, "editorWidget.border": edge, "editorHoverWidget.background": raised,
        "editorSuggestWidget.background": raised, "editorSuggestWidget.selectedBackground": chosen,
        "sideBar.background": side, "sideBar.foreground": muted, "sideBar.border": side, "sideBarTitle.foreground": fg,
        "sideBarSectionHeader.background": side, "sideBarSectionHeader.foreground": fg,
        "activityBar.background": side, "activityBar.foreground": accent, "activityBar.inactiveForeground": faint,
        "activityBar.border": side, "activityBarBadge.background": accent, "activityBarBadge.foreground": t.on_accent,
        "titleBar.activeBackground": side, "titleBar.activeForeground": fg, "titleBar.inactiveBackground": side,
        "titleBar.inactiveForeground": faint, "titleBar.border": side,
        "statusBar.background": side, "statusBar.foreground": muted, "statusBar.border": side,
        "statusBar.noFolderBackground": side, "statusBar.debuggingBackground": bg.mix(t.warn, 0.35),
        "statusBarItem.remoteBackground": chosen, "statusBarItem.remoteForeground": fg,
        "editorGroupHeader.tabsBackground": side, "editorGroupHeader.tabsBorder": side, "editorGroup.border": edge,
        "tab.activeBackground": bg, "tab.activeForeground": fg, "tab.activeBorderTop": accent,
        "tab.inactiveBackground": side, "tab.inactiveForeground": faint, "tab.border": side,
        "panel.background": side, "panel.border": edge, "panelTitle.activeForeground": fg, "panelTitle.activeBorder": accent,
        "list.activeSelectionBackground": chosen, "list.activeSelectionForeground": fg, "list.inactiveSelectionBackground": raised_hi,
        "list.hoverBackground": raised_hi, "list.highlightForeground": accent, "list.focusOutline": chosen,
        "input.background": raised, "input.foreground": fg, "input.border": edge, "input.placeholderForeground": faint,
        "dropdown.background": raised, "dropdown.border": edge, "quickInput.background": raised, "menu.background": raised,
        "menu.selectionBackground": chosen, "menu.border": edge, "notifications.background": raised,
        "button.background": accent, "button.foreground": t.on_accent, "button.hoverBackground": accent.mix(fg, 0.15),
        "badge.background": accent, "badge.foreground": t.on_accent, "progressBar.background": accent,
        "scrollbarSlider.background": raised_hi, "scrollbarSlider.hoverBackground": edge, "widget.border": edge,
        "gitDecoration.modifiedResourceForeground": t.warn, "gitDecoration.untrackedResourceForeground": t.good,
        "gitDecoration.deletedResourceForeground": t.bad, "gitDecoration.ignoredResourceForeground": faint,
        "terminal.background": side, "terminal.foreground": fg, "terminalCursor.foreground": accent,
    }
    names = ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")
    for i, name in enumerate(names):
        ui[f"terminal.ansi{name}"] = p[i]
        ui[f"terminal.ansiBright{name}"] = p[i + 8]

    def rule(scope: str, colour, style: str = "") -> dict:
        return {"scope": scope.split(", "), "settings": {"foreground": colour.hex6} | ({"fontStyle": style} if style else {})}

    code_rules = [
        rule("comment, punctuation.definition.comment", muted, "italic"),
        rule("string, string.quoted, constant.other.symbol", t.good),
        rule("constant.numeric, constant.language, constant.character, constant.character.escape, variable.other.constant, "
             "variable.other.enummember", t.warn),
        rule("keyword, keyword.control, keyword.operator.new, keyword.operator.expression, keyword.operator.logical.python, "
             "keyword.other.unit, storage, storage.type, storage.modifier, variable.language", accent),
        rule("entity.name.function, support.function, meta.function-call.generic", t.link),
        rule("entity.name.type, entity.name.class, support.type, support.class", p[14]),
        rule("entity.name.tag", accent), rule("entity.other.attribute-name", t.warn),
        rule("variable, meta.definition.variable.name, support.variable, meta.object-literal.key, keyword.operator", fg), rule("variable.parameter", bg.mix(fg, 0.85), "italic"),
        rule("invalid", t.bad), rule("markup.heading", accent, "bold"), rule("markup.underline.link", t.link),
    ]
    return json.dumps({
        "workbench.colorCustomizations": {name: colour.hex6 for name, colour in ui.items()},
        "editor.tokenColorCustomizations": {"textMateRules": code_rules},
        "editor.semanticHighlighting.enabled": False,       # or it would paint over the rules above
    }, indent=2)
