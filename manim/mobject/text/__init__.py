"""Mobjects used to display Text using Pango.

Restored by cut T1, and deliberately narrower than the module it replaces: the
original docstring listed ``code_mobject``, ``numbers``, ``tex_mobject`` and
``text_mobject``. Only the last comes back.

**The LaTeX path is not restored and must not be.** ``tex_mobject`` (Tex,
MathTex), ``numbers`` (DecimalNumber, Integer, Variable) and ``code_mobject``
stay deleted, along with every one of the thirteen forced casualties from the
text cut. Those are explainer machinery; this fork restores glyphs as a *shape
source*, not as a way to label things.

Modules
=======

.. autosummary::
    :toctree: ../reference

    ~text_mobject
"""
