"""Diagrams as SVG, in a light and a dark theme, that people can read.

The kinds, chosen by "type" in the spec:

Every shape, icon, arrow, and frame is a file of diagram/assets (see diagram/assets.py),
and `python3 -m diagram assets` lists them.

- "flow" (the default): a flowchart. Steps in the standard flowchart shapes,
  arrows, and groups in frames. Format: diagram/flow.py.
- "sequence": a UML sequence diagram. Participants across the top, messages
  down the page in time order. Format: diagram/sequence.py.
- "state": a UML state machine. States, and the events that move one thing
  between them. Format: diagram/state.py.
- "c4": a C4 diagram of software architecture, at one of five levels:
  context, container, component, dynamic, or deployment. Built on the flow.
  Format: diagram/c4.py.
- "usecase": a UML use case diagram. Actors, the use cases of one system, and
  the links between them. Built on the flow. Format: diagram/usecase.py.
- "class" and "er": a UML class diagram, or an entity relationship diagram
  with crow's foot ends. Format: diagram/model.py.
- "journey": an illustrated series of stages with an optional retry path. Format: diagram/journey.py.
- "scene": an isometric picture of assets on a floor, with numbered steps between
  them. Format: diagram/scene.py.

    from diagram import draw
    svg = draw(spec, "light")      # or "dark"

    python3 -m diagram build docs/diagrams    # every spec in docs/diagrams/src/
    python3 -m diagram build docs/diagrams --check
    python3 -m diagram assets                 # every asset a spec can name
"""

import importlib

# Every kind of diagram, by its "type" in the spec: the module that draws it, and
# what the format guide calls it, in the order the guide shows them. A new kind
# needs one line here and a module with draw(spec, theme) and its format on top.
KINDS = {
    "journey": ("journey", "a journey"),
    "flow": ("flow", "a flow"),
    "sequence": ("sequence", "a sequence diagram"),
    "state": ("state", "a state machine"),
    "c4": ("c4", "a C4 diagram"),
    "usecase": ("usecase", "a use case diagram"),
    "class": ("model", "a class or ER diagram"),
    "er": ("model", "a class or ER diagram"),
    "scene": ("scene", "a scene"),
}


def module_of(kind: str):
    """The module that draws a kind, imported on first use."""
    return importlib.import_module(f"diagram.{KINDS[kind][0]}")


def draw(spec: dict, theme: str) -> str:
    kind = spec.get("type", "flow")
    if kind not in KINDS:
        names = list(KINDS)
        raise ValueError(f"no diagram type '{kind}'; use {', '.join(names[:-1])}, or {names[-1]}")
    from diagram import assets

    return module_of(kind).draw(assets.for_theme(spec, theme), theme)
