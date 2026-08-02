"""CUT T2 — glyphs as a shape source.

A glyph enters this engine the way a wedge motif does: as a point array, at
construction, and then the object it came from is thrown away. **No ``Text``
mobject is alive at render time and no frame contains a readable word.** If a
viewer can read it, it has stopped being this engine's kind of piece.

That is not a stylistic preference, it is what makes the restore safe. Cut T1
brought back the Pango path only — ``Text`` and ``MarkupText`` — and the reason
the thirteen forced casualties stayed deleted is that they are machinery for
*labelling*. A label is a thing you read. This module exists so that the glyph
capability can come back without the labelling capability coming back with it.

Three properties the rest of the fork depends on:

**Outlines, counters and all.** A glyph is not one closed curve. ``o`` is two,
``A`` is two, a Hangul syllable or a Han character is many, and the counters are
the interesting part — they are the holes the fold will replicate. Everything
here is subpath-preserving; nothing is filled in or simplified away.

**Stroke, never fill.** Stroked outlines at partial opacity *interfere* — two
overlapping images add up and the overlap reads as a third thing. That
interference is the moire property that made the fold worth building at all. A
filled glyph occludes instead: the front image simply hides the back one and the
information in the overlap is destroyed. :func:`as_vmobject` therefore sets fill
opacity to zero and will not take a fill colour.

**Normalised, so scripts are comparable.** A Latin ``l`` is a thin tall stroke
and a Han character is a dense square; at the same font size they are not the
same *mark*, and a ladder run across scripts would be measuring the type
designer rather than the dial. Both are re-centred on their own point centroid
and scaled to unit RMS radius, so they carry comparable visual weight about the
point they will be rotated around.
"""

from __future__ import annotations

import subprocess

import numpy as np

__all__ = [
    "glyph_points", "flatten", "as_vmobject", "survey", "SCRIPTS",
    "has_coverage", "fonts_for",
]

TAU = 2.0 * np.pi


# ---------------------------------------------------------------------------
# What is actually installed
# ---------------------------------------------------------------------------
# One representative codepoint per script. Chosen to be a *common* letter in
# each, not an exotic one, so coverage here means the script is usable rather
# than that one rare sign happens to be present.
SCRIPTS = {
    "Latin":        ("A", 0x0041), "Greek":      ("Λ", 0x039B),
    "Cyrillic":     ("Ж", 0x0416), "Armenian":   ("Ձ", 0x0541),
    "Georgian":     ("ჶ", 0x10F6), "Hebrew":     ("א", 0x05D0),
    "Arabic":       ("ﻉ", 0x0639), "Syriac":     ("ܐ", 0x0710),
    "Thaana":       ("ހ", 0x0780), "NKo":        ("ߊ", 0x07CA),
    "Devanagari":   ("अ", 0x0905), "Bengali":    ("অ", 0x0985),
    "Gurmukhi":     ("ਅ", 0x0A05), "Gujarati":   ("અ", 0x0A85),
    "Oriya":        ("ଅ", 0x0B05), "Tamil":      ("அ", 0x0B85),
    "Telugu":       ("అ", 0x0C05), "Kannada":    ("ಅ", 0x0C85),
    "Malayalam":    ("അ", 0x0D05), "Sinhala":    ("අ", 0x0D85),
    "Thai":         ("ก", 0x0E01), "Lao":        ("ກ", 0x0E81),
    "Tibetan":      ("ཀ", 0x0F40), "Myanmar":    ("က", 0x1000),
    "Ethiopic":     ("ሀ", 0x1200), "Cherokee":   ("Ꭰ", 0x13A0),
    "Khmer":        ("ក", 0x1780), "Mongolian":  ("ᠠ", 0x1820),
    "Hiragana":     ("あ", 0x3042), "Katakana":   ("ア", 0x30A2),
    "Han":          ("永", 0x6C38), "Hangul":     ("한", 0xD55C),
    "Yi":           ("ꀀ", 0xA000), "Vai":        ("ꔀ", 0xA500),
    "Bamum":        ("ꚠ", 0xA6A0), "Balinese":   ("ᬅ", 0x1B05),
    "Javanese":     ("ꦄ", 0xA984), "Sundanese":  ("ᮃ", 0x1B83),
    "TaiTham":      ("ᨠ", 0x1A20), "Lisu":       ("ꓐ", 0xA4D0),
    "Adlam":        ("𞤀", 0x1E900), "Tifinagh":  ("ⵀ", 0x2D40),
    "Coptic":       ("Ⲁ", 0x2C80), "Glagolitic": ("Ⰰ", 0x2C00),
    "Gothic":       ("𐌰", 0x10330), "Runic":     ("ᚠ", 0x16A0),
    "Ogham":        ("ᚁ", 0x1681), "OldItalic":  ("𐌀", 0x10300),
    "Phoenician":   ("𐤀", 0x10900), "Deseret":   ("𐐀", 0x10400),
    "Osage":        ("𐒰", 0x104B0), "Brahmi":    ("𑀅", 0x11005),
    "Cuneiform":    ("𒀀", 0x12000), "EgyptianHiero": ("𓀀", 0x13000),
    "AnatolianHiero": ("𔐀", 0x14400), "LinearB":  ("𐀀", 0x10000),
    "Cypriot":      ("𐠀", 0x10800), "Carian":    ("𐊠", 0x102A0),
    "Avestan":      ("𐬀", 0x10B00), "Mandaic":   ("ࡀ", 0x0840),
    "Samaritan":    ("ࠀ", 0x0800), "Bopomofo":   ("ㄅ", 0x3105),
}


def _pango_families() -> frozenset[str]:
    """The family names Pango will actually honour.

    This is NOT the same set fontconfig prints. A font carries several family
    names in its name table and ``fc-list : family`` prints all of them, so it
    happily offers ``Noto Sans EgyptHiero`` — which Pango does not know. Ask for
    it and manim logs a warning and silently renders DejaVu, so the run claims
    to be Egyptian Hieroglyphs and is actually Latin fallback with the requested
    codepoint missing. Caught exactly that way; hence this filter.
    """
    try:
        import manimpango

        return frozenset(manimpango.list_fonts())
    except Exception:
        return frozenset()


def fonts_for(codepoint: int, pango_only: bool = True) -> list[str]:
    """Families whose charset contains ``codepoint``, straight from fontconfig.

    This is a real coverage answer rather than a guess from a family name: it
    asks fontconfig what is in each font's charset. With ``pango_only`` (the
    default) the answer is then intersected with what Pango will accept, so a
    name returned here is a name :func:`glyph_points` can actually be given.
    """
    try:
        out = subprocess.run(
            ["fc-list", f":charset={codepoint:04x}", "family"],
            capture_output=True, text=True, timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    fams = set()
    for line in out.splitlines():
        for part in line.split(","):
            part = part.strip()
            if part:
                fams.add(part)
    if pango_only:
        known = _pango_families()
        if known:
            fams &= known
    return sorted(fams)


def has_coverage(codepoint: int) -> bool:
    return bool(fonts_for(codepoint))


def survey(verbose: bool = True) -> dict:
    """Which scripts this machine can actually draw, and in what.

    Returns ``{script: {"char", "cp", "n_fonts", "fonts", "noto"}}``.
    """
    result = {}
    for name, (ch, cp) in SCRIPTS.items():
        fams = fonts_for(cp)
        noto = [f for f in fams if f.lower().startswith("noto")]
        result[name] = {
            "char": ch, "cp": cp, "n_fonts": len(fams),
            "fonts": fams[:6], "noto": noto[:3],
        }
    if verbose:
        have = [k for k, v in result.items() if v["n_fonts"]]
        miss = [k for k, v in result.items() if not v["n_fonts"]]
        print(f"{len(have)}/{len(SCRIPTS)} scripts covered")
        for k in sorted(have):
            v = result[k]
            pick = (v["noto"] or v["fonts"])[:1]
            print(f"  {k:16s} {v['char']}  U+{v['cp']:04X}  "
                  f"{v['n_fonts']:3d} fonts   {pick[0] if pick else ''}")
        if miss:
            print(f"NO COVERAGE ({len(miss)}): {', '.join(sorted(miss))}")
    return result


# ---------------------------------------------------------------------------
# Glyph -> points
# ---------------------------------------------------------------------------
def glyph_points(
    char: str,
    font: str | None = None,
    norm: str = "rms",
    centre: str = "points",
    font_size: int = 288,
) -> np.ndarray:
    """One character's outlines as an ``(n, 3)`` cubic-Bezier point array.

    The array is exactly what a :class:`~.VMobject` keeps in ``.points``, so it
    can be handed straight to ``Kaleidoscope.refold`` or ``VMobject.set_points``
    — subpath structure is carried by anchor discontinuity and survives any
    affine map, which is why counters come through the fold intact.

    ``font_size`` is large on purpose: Pango rasterises to an SVG at this size
    and the curve fit is taken from that, so a small size quantises the outline
    before it is ever normalised. It has no effect on the returned scale.

    Parameters
    ----------
    norm
        ``"rms"`` scales so the RMS radius about the centre is 1 — the default,
        because it gives a Latin ``l`` and a Han character comparable visual
        weight. ``"max"`` scales so the furthest point is at radius 1.
        ``"none"`` leaves Pango's own units.
    centre
        ``"points"`` re-centres on the mean of the outline points; ``"bbox"``
        on the bounding-box centre. This is the point the mark will be rotated
        about, so it is the origin of every symmetry claim made about it.

    The ``Text`` object is constructed, read, and dropped before returning. It
    is never added to a scene.
    """
    from manim import Text  # local: keeps this module importable without manim

    kwargs = {"font_size": font_size}
    if font:
        kwargs["font"] = font
    if font:
        # Refuse rather than fall back. Pango substitutes silently, so a typo'd
        # or non-canonical family name yields a perfectly valid point array of
        # the WRONG script and nothing downstream can tell.
        known = _pango_families()
        if known and font not in known:
            raise ValueError(
                f"Pango does not know the family {font!r}; it would silently "
                f"substitute a fallback. Use glyphs.fonts_for(ord(ch)) to get a "
                f"name Pango accepts."
            )
    t = Text(char, **kwargs)
    if not len(t.submobjects):
        raise ValueError(f"no glyph produced for {char!r} in font {font!r}")
    pts = np.concatenate([m.points for m in t.submobjects if len(m.points)])
    del t                                   # the object's whole job is done

    pts = np.asarray(pts, dtype=np.float64).copy()
    if centre == "bbox":
        c = 0.5 * (pts[:, :2].min(0) + pts[:, :2].max(0))
    elif centre == "points":
        c = pts[:, :2].mean(0)
    else:
        raise ValueError("centre must be 'points' or 'bbox'")
    pts[:, :2] -= c
    pts[:, 2] = 0.0

    r = np.hypot(pts[:, 0], pts[:, 1])
    if norm == "rms":
        s = np.sqrt((r ** 2).mean())
    elif norm == "max":
        s = r.max()
    elif norm == "none":
        s = 1.0
    else:
        raise ValueError("norm must be 'rms', 'max' or 'none'")
    if s > 0:
        pts[:, :2] /= s
    return pts


def flatten(points: np.ndarray, per_curve: int = 6) -> list[np.ndarray]:
    """Cubic subpaths -> polylines, for the ``set_points_as_corners`` path.

    ``mathmusic26.pack_subpaths`` and friends eat corner arrays, not Beziers.
    This samples each cubic at ``per_curve`` points and returns one ``(k, 2)``
    array per subpath, so counters stay separate subpaths rather than being
    joined by a chord across the glyph.
    """
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 4:
        return []
    n = len(pts) // 4 * 4
    quads = pts[:n].reshape(-1, 4, 3)

    # A new subpath starts wherever a curve does not begin where the last ended.
    starts = [0]
    for i in range(1, len(quads)):
        if not np.allclose(quads[i, 0], quads[i - 1, 3], atol=1e-8):
            starts.append(i)
    starts.append(len(quads))

    t = np.linspace(0.0, 1.0, per_curve)[:, None]
    out = []
    for a, b in zip(starts, starts[1:]):
        poly = []
        for q in quads[a:b]:
            p0, p1, p2, p3 = q[:, :2]
            seg = ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1
                   + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)
            poly.append(seg if not poly else seg[1:])
        if poly:
            out.append(np.concatenate(poly))
    return out


def as_vmobject(points: np.ndarray, colour, width: float = 2.0,
                opacity: float = 0.85):
    """Wrap a glyph point array as a stroked, unfilled VMobject.

    There is no fill parameter and that is deliberate — see the module
    docstring. Filled glyphs occlude; stroked ones at partial opacity
    interfere, and the interference is the point.
    """
    from manim import VMobject

    m = VMobject(stroke_color=colour, stroke_width=width,
                 stroke_opacity=opacity)
    m.set_fill(opacity=0.0)
    m.set_points(np.asarray(points, dtype=np.float64))
    return m


if __name__ == "__main__":
    survey()
