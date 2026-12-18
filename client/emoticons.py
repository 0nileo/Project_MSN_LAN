import re

EMOTICONS = {
    ":)": ("🙂", "Sonrisa"),
    ":D": ("😄", "Risa"),
    ";)": ("😉", "Guiño"),
    ":P": ("😛", "Broma"),
    ":O": ("😮", "Sorpresa"),
    ":(": ("🙁", "Tristeza"),
    ":'(": ("😢", "Llanto"),
    ":@": ("😠", "Enojo"),
    "(H)": ("😎", "Genial"),
    "(L)": ("❤️", "Corazón"),
    "(Y)": ("👍", "De acuerdo"),
    "(F)": ("🌹", "Rosa"),
}
_SHORTCUT = re.compile(r"(?<!\S)(" + "|".join(map(re.escape, EMOTICONS)) + r")(?!\S)")


def display_text(text: str) -> str:
    return _SHORTCUT.sub(lambda match: EMOTICONS[match[0]][0], text)
