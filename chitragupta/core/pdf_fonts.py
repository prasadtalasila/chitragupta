"""The fonts chitragupta's own pdf renders use, in one place.

Imports only `programs`, so `doctor.py` can check them without loading the render stage or its
config. Code stays Latin Modern Mono so `style/_typeset.py`'s 79-column width holds.
"""

import subprocess

from chitragupta.core import programs

MAIN_FONT = "STIX Two Text"
MATH_FONT = "STIX Two Math"
MONO_FONT = "Latin Modern Mono"
# Pandoc's default `Scale=MatchLowercase` breaks the 79-column limit.
MONO_OPTIONS = "Scale=1"

# Main font fallbacks, in order (luaotfload `<family>:<features>`);
# tests/core/draft/test_render_output_fonts.py holds what they must cover. A character none has
# stops the build by name.
FONT_FALLBACKS = (
    "STIX Two Math:mode=node",
    "Noto Serif:mode=node",
    "DejaVu Sans:mode=node",
    "Noto Sans Symbols 2:mode=node",
    "Noto Serif Telugu:mode=harf;script=telu",
    "Noto Serif Devanagari:mode=harf;script=dev2",
    "Noto Serif CJK SC:mode=harf",
    "Unifont:mode=node",
    "Unifont Upper:mode=node",
)
# DejaVu Sans Mono first, so a fallback glyph in code stays monospaced.
MONO_FALLBACKS = ("DejaVu Sans Mono:mode=node", *FONT_FALLBACKS)


# Without any one of these every pdf render fails inside fontspec.
REQUIRED_FONTS = (MAIN_FONT, MATH_FONT, MONO_FONT)


def font_installed(name: str) -> bool | None:
    """None when there is no `luaotfload-tool` on PATH. The tool exits 0 either way; only its
    message tells them apart.
    """
    luaotfload = programs.resolve_program("luaotfload-tool")
    if luaotfload is None:
        return None
    probe = subprocess.run(
        [luaotfload, f"--find={name}"], capture_output=True, text=True, check=False
    )
    return f'Font "{name}" found!' in probe.stdout + probe.stderr


_FALLBACK = "chitraguptafallback"
_MONO_FALLBACK = "chitraguptamonofallback"


def _lua_list(specs) -> str:
    return ", ".join(f'"{spec}"' for spec in specs)


def latex_fonts() -> str:
    """Not pandoc's `mainfontfallback` variables, which pandoc 3.1.3 silently drops. These lines
    come after the template's own font setup and override it.
    """
    return (
        f'\\directlua{{luaotfload.add_fallback("{_FALLBACK}", {{{_lua_list(FONT_FALLBACKS)}}})}}\n'
        f'\\directlua{{luaotfload.add_fallback("{_MONO_FALLBACK}", '
        f"{{{_lua_list(MONO_FALLBACKS)}}})}}\n"
        f"\\setmainfont{{{MAIN_FONT}}}[Ligatures=TeX,Scale=1,RawFeature={{fallback={_FALLBACK}}}]\n"
        f"\\setmathfont{{{MATH_FONT}}}\n"
        f"\\setmonofont{{{MONO_FONT}}}[{MONO_OPTIONS},RawFeature={{fallback={_MONO_FALLBACK}}}]\n"
    )


def family(spec: str) -> str:
    return spec.split(":", 1)[0]


def all_families() -> tuple[str, ...]:
    names = [MAIN_FONT, MATH_FONT, MONO_FONT, *map(family, MONO_FALLBACKS)]
    return tuple(dict.fromkeys(names))
