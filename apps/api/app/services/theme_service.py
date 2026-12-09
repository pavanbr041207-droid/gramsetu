"""CR#1: admin-controlled appearance of the citizen site.

Everything the admin types is validated here, on the server:
  * colours are #RRGGBB and must pass WCAG AA contrast (4.5:1) where text sits on them
  * text is plain text only: HTML tags, URLs and control characters are removed, so nothing can inject markup or script into the citizen site
  * each text block exists in Kannada, English and Hindi together, or in none
"""
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import CodedHTTPException

PRESETS = ("govt_saffron_green", "govt_blue", "earth", "high_contrast", "custom")
COLOR_FIELDS = ("color_primary", "color_accent", "color_background", "color_surface", "color_text", "color_danger")
TEXT_FIELDS = {"headline": 80, "subheadline": 160, "banner": 200, "footer": 160}
LANGS = ("kn", "en", "hi")

PRESET_COLORS: Dict[str, Dict[str, str]] = {
    "govt_saffron_green": {"color_primary": "#166534", "color_accent": "#FDBA74", "color_background": "#FFF8F0", "color_surface": "#FFFFFF", "color_text": "#1F2937", "color_danger": "#B91C1C"},
    "govt_blue": {"color_primary": "#1E3A8A", "color_accent": "#BFDBFE", "color_background": "#F5F8FF", "color_surface": "#FFFFFF", "color_text": "#111827", "color_danger": "#B91C1C"},
    "earth": {"color_primary": "#7C2D12", "color_accent": "#FCD34D", "color_background": "#FBF7F0", "color_surface": "#FFFFFF", "color_text": "#292524", "color_danger": "#B91C1C"},
    "high_contrast": {"color_primary": "#000000", "color_accent": "#FFFF00", "color_background": "#FFFFFF", "color_surface": "#FFFFFF", "color_text": "#000000", "color_danger": "#B00020"},
}

_HEX = r"^#[0-9A-Fa-f]{6}$"


class ThemeIn(BaseModel):
    """PUT body. Unknown fields are rejected (422). `version` must be the version the admin loaded."""
    model_config = ConfigDict(extra="forbid")

    version: int = Field(..., ge=0)
    preset: str = "govt_saffron_green"
    color_primary: Optional[str] = Field(None, pattern=_HEX)
    color_accent: Optional[str] = Field(None, pattern=_HEX)
    color_background: Optional[str] = Field(None, pattern=_HEX)
    color_surface: Optional[str] = Field(None, pattern=_HEX)
    color_text: Optional[str] = Field(None, pattern=_HEX)
    color_danger: Optional[str] = Field(None, pattern=_HEX)
    font_scale: int = 100
    corner_style: str = "rounded"
    home_layout: str = "mic_center"
    show_track_link: bool = True
    show_registry_link: bool = True
    show_ivr_link: bool = True
    headline_kn: str = ""
    headline_en: str = ""
    headline_hi: str = ""
    subheadline_kn: str = ""
    subheadline_en: str = ""
    subheadline_hi: str = ""
    banner_kn: str = ""
    banner_en: str = ""
    banner_hi: str = ""
    footer_kn: str = ""
    footer_en: str = ""
    footer_hi: str = ""


def default_theme() -> Dict[str, Any]:
    d: Dict[str, Any] = {"preset": "govt_saffron_green", **PRESET_COLORS["govt_saffron_green"], "font_scale": 100, "corner_style": "rounded",
                         "home_layout": "mic_center", "show_track_link": True, "show_registry_link": True, "show_ivr_link": True}
    for f in TEXT_FIELDS:
        for l in LANGS:
            d[f"{f}_{l}"] = ""
    return d


# ------------------------------------------------------------------ contrast (WCAG 2.x relative luminance)
def _lum(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


MIN_CONTRAST = 4.5
PAIRS = (("text_on_background", "color_text", "color_background"), ("text_on_surface", "color_text", "color_surface"),
         ("white_on_primary", "#FFFFFF", "color_primary"), ("text_on_accent", "color_text", "color_accent"),
         # error text is drawn in the danger colour on the page and on cards
         ("danger_on_background", "color_danger", "color_background"), ("danger_on_surface", "color_danger", "color_surface"))


def check_contrast(d: Dict[str, Any]) -> None:
    failing: List[Dict[str, Any]] = []
    for name, fg, bg in PAIRS:
        a = d[fg] if fg.startswith("color_") else fg
        ratio = contrast_ratio(a, d[bg])
        if ratio < MIN_CONTRAST:
            failing.append({"pair": name, "ratio": round(ratio, 2), "required": MIN_CONTRAST})
    if failing:
        first = failing[0]
        raise CodedHTTPException(422, f"Colours are too hard to read ({first['pair']}: {first['ratio']}:1, needs {MIN_CONTRAST}:1)",
                                 "THEME_LOW_CONTRAST", {**first, "failing": failing})


# ------------------------------------------------------------------ plain text
_TAG = re.compile(r"<[^>]*>")
_URL = re.compile(r"(?i)\b(?:https?://|ftp://|www\.)\S+")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def clean_text(value: str) -> str:
    v = _TAG.sub(" ", value or "")
    v = _URL.sub(" ", v)
    v = _CTRL.sub(" ", v).replace("<", " ").replace(">", " ")
    return re.sub(r"\s+", " ", v).strip()


def build_theme(body: ThemeIn) -> Dict[str, Any]:
    """Validate a PUT body and return the stored fields (without version)."""
    if body.preset not in PRESETS:
        raise CodedHTTPException(422, "Unknown preset", "THEME_INVALID_PRESET", {"allowed": list(PRESETS)})
    if body.font_scale not in (100, 112, 125):
        raise CodedHTTPException(422, "font_scale must be 100, 112 or 125", "THEME_INVALID_FONT_SCALE", {"allowed": [100, 112, 125]})
    if body.corner_style not in ("soft", "rounded", "sharp"):
        raise CodedHTTPException(422, "corner_style must be soft, rounded or sharp", "THEME_INVALID_CORNER", {"allowed": ["soft", "rounded", "sharp"]})
    if body.home_layout not in ("mic_center", "mic_with_leader"):
        raise CodedHTTPException(422, "home_layout must be mic_center or mic_with_leader", "THEME_INVALID_LAYOUT", {"allowed": ["mic_center", "mic_with_leader"]})
    d = default_theme()
    d.update({"preset": body.preset, "font_scale": body.font_scale, "corner_style": body.corner_style, "home_layout": body.home_layout,
              "show_track_link": body.show_track_link, "show_registry_link": body.show_registry_link, "show_ivr_link": body.show_ivr_link})
    if body.preset == "high_contrast":
        # Fixed by the server: on high_contrast ONLY font_scale and the text blocks can change (colours, corners, layout and links are not the admin's to set)
        d.update({"corner_style": "sharp", "home_layout": "mic_center", "show_track_link": True, "show_registry_link": True, "show_ivr_link": True})
    if body.preset == "custom":
        missing = [f for f in COLOR_FIELDS if getattr(body, f) is None]
        if missing:
            raise CodedHTTPException(422, "A custom theme needs all six colours", "THEME_COLORS_REQUIRED", {"missing": missing})
        for f in COLOR_FIELDS:
            d[f] = getattr(body, f).upper()
    else:   # a named preset fixes its colours on the server (high_contrast can never be altered)
        d.update(PRESET_COLORS[body.preset])
    check_contrast(d)
    for field, limit in TEXT_FIELDS.items():
        vals = {l: clean_text(getattr(body, f"{field}_{l}")) for l in LANGS}
        filled = [l for l in LANGS if vals[l]]
        if filled and len(filled) != len(LANGS):
            raise CodedHTTPException(422, f"{field}: give all three languages (Kannada, English, Hindi) or leave all empty",
                                     "THEME_LANG_INCOMPLETE", {"field": field, "missing": [l for l in LANGS if not vals[l]]})
        for l, v in vals.items():
            if len(v) > limit:
                raise CodedHTTPException(422, f"{field}_{l} is longer than {limit} characters", "THEME_TEXT_TOO_LONG", {"field": f"{field}_{l}", "max": limit})
            d[f"{field}_{l}"] = v
    return d


def changed_fields(old: Dict[str, Any], new: Dict[str, Any]) -> List[str]:
    return sorted(k for k in new if old.get(k) != new.get(k))
