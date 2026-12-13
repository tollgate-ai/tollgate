# Rules for this project

- Draw every diagram with the `diagram` skill (`skills/diagram/SKILL.md`): a flow in the standard flowchart shapes, a UML sequence diagram or state machine, a C4 diagram, a UML use case or class diagram, an ER diagram, or an isometric scene for the big picture. Write every word for a person: no ids, tag names, or code names in a picture, except where the reader types the name, like the asset sheet. Every shape, icon, arrow, and frame is a file of `diagram/assets`; never draw a stand-in, and ask when no file fits. Never write a Mermaid block or a picture of text. `tests/test_diagrams.py` enforces this.
- This repo draws its diagrams with `python3 docs/diagrams/build.py`, which adds the asset sheet.
- `diagram/assets/` is written by `python3 -I setup/import_assets.py <pack folder>` and is never edited by hand. Tollgate's own files, for what the pack lacks, live in `setup/own_assets/` and follow the pack's rules.
