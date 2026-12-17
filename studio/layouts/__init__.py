"""Layout registry. A layout turns a slide's `props` (plain data from deck.json) into HTML.

Register one with @layout("name", doc="...", props={...}). The registry is what the CLI lists,
what `check` validates against, and what an agent reads to choose a layout.
"""
LAYOUTS = {}


def layout(name, doc="", props=None, kind="slide"):
    def deco(fn):
        LAYOUTS[name] = {"fn": fn, "doc": doc, "props": props or {}, "kind": kind}
        return fn
    return deco


def render(name, props, ctx):
    if name not in LAYOUTS:
        raise KeyError(f"unknown layout '{name}'. Available: {', '.join(sorted(LAYOUTS))}")
    return LAYOUTS[name]["fn"](props, ctx)


from .. import viz  # noqa: E402,F401  (registers the chart and diagram blocks)
from . import core, case_study  # noqa: E402,F401  (importing registers the layouts)
