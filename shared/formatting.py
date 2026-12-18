"""The same closed set of message attributes is used by Qt and the server."""

FONTS = ("Segoe UI", "Arial", "Verdana", "Georgia", "Consolas", "Comic Sans MS")
SIZES = (9, 10, 11, 12, 14, 16, 18, 20)
COLORS = ("#153d63", "#111111", "#1949aa", "#85237b", "#a12222", "#146035")
FLAGS = ("bold", "italic", "underline")
DEFAULT_STYLE = dict.fromkeys(FLAGS, False) | {
    "font": FONTS[0],
    "size": 10,
    "color": COLORS[0],
}


def validate_style(value: dict) -> dict:
    if (
        not isinstance(value, dict)
        or value.keys() != DEFAULT_STYLE.keys()
        or value["font"] not in FONTS
        or type(value["size"]) is not int
        or value["size"] not in SIZES
        or value["color"] not in COLORS
        or any(type(value[key]) is not bool for key in FLAGS)
    ):
        raise ValueError("Invalid text style")
    return value
