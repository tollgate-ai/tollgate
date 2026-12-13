# Diagrams

Every diagram in this repo is SVG, drawn by code here, in a light and a dark file. The `diagram` skill (`skills/diagram/SKILL.md`) says how to draw one. `python3 docs/diagrams/build.py` draws them all; `--check` fails when one is out of date.

- `src/*.json`: one spec per diagram: a flow, a sequence, a state machine, a C4 diagram, a use case diagram, a class or ER diagram, a journey, or a scene.
- `build.py`: draws them all, and the sheet of every asset.
- The engine ships with the plugin, in `diagram/`: `flow.py` (flows and the colors), `sequence.py` (sequence diagrams), `state.py` (state machines), `c4.py` (C4 diagrams), `usecase.py` (use case diagrams), `model.py` (class and ER diagrams), `journey.py` (illustrated steps), `scene.py` (scenes), `look.py` (the colours, the type, and the words of a box), and `assets.py` (the only way a file of `diagram/assets/` reaches a drawing). Any project with the plugin draws its own diagrams with `python3 -m diagram build <folder>`.

## Shapes

A flow uses the standard flowchart shapes. Each step takes the shape of what it is.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="shapes-dark.svg">
  <img alt="The flowchart shapes" src="shapes.svg">
</picture>

## Sequence and state machine

A sequence diagram shows one scenario between parts, in time order, down the page. This one is one ticket, from the driver to the store.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="one-ticket-sequence-dark.svg">
  <img alt="One ticket, from the driver to the store" src="one-ticket-sequence.svg">
</picture>

A state machine shows the states one thing is in, and the events that move it between them. This one is a task's lifecycle.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="task-lifecycle-dark.svg">
  <img alt="A task's lifecycle" src="task-lifecycle.svg">
</picture>

## C4 diagrams

A C4 diagram shows the architecture of a system at one level. These five draw Tollgate. The context: who uses Tollgate, and what it works with.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-context-dark.svg">
  <img alt="Tollgate in its context: you, your Claude Code session, the model, and GitHub" src="c4-context.svg">
</picture>

The containers: the parts Tollgate runs as, and what each one does.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-container-dark.svg">
  <img alt="Inside Tollgate: the hooks, the driver, the gate, the store, and the state folder" src="c4-container.svg">
</picture>

The components of one container, the driver.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-component-dark.svg">
  <img alt="Inside the driver: the step commands, the task loop, the ticket loop, the stop rules, the role caller, and asking the advisor" src="c4-component.svg">
</picture>

A dynamic diagram: one scenario as numbered steps. This one is one ticket in background mode.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-dynamic-dark.svg">
  <img alt="One ticket in background mode, in eight numbered steps" src="c4-dynamic.svg">
</picture>

A deployment diagram: where each part runs, in session mode and in background mode.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-deployment-dark.svg">
  <img alt="Where Tollgate runs: your session, Python, and Docker on your machine, and the model outside it" src="c4-deployment.svg">
</picture>

The same specs, drawn in three dimensions with `"style": "isometric"`, for the big picture. Each of these files is one line, `{"from": "c4-container.json", "style": "isometric"}`, so it follows every change to the flat one. The containers:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-container-isometric-dark.svg">
  <img alt="Inside Tollgate, drawn in three dimensions: the hooks, the driver, the gate, the store, and the state folder on Tollgate's ground" src="c4-container-isometric.svg">
</picture>

One ticket in background mode, as eight numbered lanes:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-dynamic-isometric-dark.svg">
  <img alt="One ticket in background mode, drawn in three dimensions, in eight numbered steps" src="c4-dynamic-isometric.svg">
</picture>

Where each part runs: Claude Code, Python, and Docker stand on your machine, one level up:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="c4-deployment-isometric-dark.svg">
  <img alt="Where Tollgate runs, drawn in three dimensions: Claude Code, Python, and Docker as platforms on your machine, and the model in the cloud beside it" src="c4-deployment-isometric.svg">
</picture>

## Use case diagram

A use case diagram shows who uses a system, and for what.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="usecase-dark.svg">
  <img alt="Who does what with Tollgate: the owner, the advisor, and the roles" src="usecase.svg">

## Class and ER diagrams

A class diagram shows types and how they relate. This one is the plan and its tickets, and the signed records that lock them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plan-model-dark.svg">
  <img alt="The plan and its tickets, and the records that lock them" src="plan-model.svg">
</picture>

An ER diagram shows what is stored and the keys that link it. The store keeps signed files, not a database; this one draws its records as tables.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="store-records-dark.svg">
  <img alt="The signed records the store keeps, and the keys that link them" src="store-records.svg">
</picture>

## Assets

Every shape, icon, arrow, and frame of every diagram is one of these files. Use them by name in a spec (`"icon": "lock"`, `"shape": "decision"`, `"asset": "server"`). `python3 -m diagram assets` lists them with their sizes, projections, and accents.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets-dark.svg">
  <img alt="The assets" src="assets.svg">
</picture>

## Create a walkthrough

Copy [the overview](src/hero.json) into the `src` subdirectory of a new folder. Run
`python3 -m diagram build <folder>` from the repository root. Open the resulting
SVG directly to see the animation. For a short flat version, start with this file.

```json
{
  "type": "journey",
  "projection": "flat",
  "title": "Review a ticket",
  "desc": "Build in a working copy and revise it if review fails.",
  "stages": [
    {"asset": "ticket", "head": "Choose a ticket"},
    {"asset": "worktree", "head": "Build"},
    {"asset": "review-code", "head": "Review", "color": "orange"}
  ],
  "retry": {"from": 3, "to": 2, "label": "Revise"}
}
```

Use two to six stages. Add a short `sub` for detail. Override `projection` on
one stage to mix views. Remove `retry` for a straight path. Use a flowchart
for multiple branches. Colors select the outline and the tinted background
together. Use blue, purple, orange, cyan or pink. The SVG contains its own
CSS and needs no script. Use the picture markup below to follow the viewer's theme.

## Isometric reference

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets-isometric-dark.svg">
  <img alt="Isometric assets by category" src="assets-isometric.svg">
</picture>

Use [the asset index](../../diagram/assets/index.json) for names, dimensions,
purposes and keywords. For a project symbol, edit the originals under
`setup/own_assets` and their index. Run `python3 -I setup/import_assets.py <pack>`
with the complete external pack, then `python3 docs/diagrams/build.py`.
Run the same build with `--check` to catch stale drawings.

## Reuse individual SVGs

Run `python3 -m diagram export my-icons` in the project root. Use a dedicated
output directory because this writes a README and replaces matching SVGs.
The generated catalog links each design to its available projections.
Embed the files with `<img src="my-icons/isometric/worktree.svg" alt="Working copy">`.
The canvas is transparent. Colors follow the browser's preferred theme.
If your page has a manual theme switch, set the surrounding CSS `color-scheme`
to match it. The source fragments under `diagram/assets` depend on the renderer
for their animation rules.

### Original artwork and project additions

The export command restores the original standalone SVGs from
`diagram/assets/originals.json`, including gradients and motion. The diagrams
combine many assets in one document. They use the same paths with solid
theme fills, adjusted stroke weights and coordinated animation. This avoids
gradient ID collisions and keeps the diagrams compatible with the project's
SVG checks. Flat UML and ER endpoints remain flat.

The 18 workflow illustrations have both flat and isometric versions. Find
them with `python3 -m diagram assets --category tollgate`. For example, use
`quality-gate` for the decision, `test-lock` for frozen tests, `state-store`
for stored results, and `human-approval` for the person who approves a merge.
The combined pack can be reimported from its extracted root. Local sources
in `setup/own_assets` take precedence for the Tollgate additions.

## A six-stage walkthrough

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="ticket-journey-dark.svg">
  <img alt="Follow one ticket from the driver through the gate to its pass record" src="ticket-journey.svg">
</picture>

Copy [the editable example](src/ticket-journey.json) to `my-diagrams/src/ticket.json`.
Run `python3 -m diagram build my-diagrams` and open the two SVG files.
The default `auto` layout folds five or six stages across two rows.
Choose `snake` to fold four to six stages, or `row` to keep a single line.
A retry uses one row. Read across the top, down the right edge and back
along the bottom. Numbers show the order even with motion turned off.

## Match an arrow to its step

Each scene and isometric C4 diagram repeats a numbered circle on the arrow and
beside its explanation. The border follows the arrow. A pass or fail
`tone` wins over `color`, then `kind`. The number stays readable without colour.
Open the SVG directly and hover over a step or use Tab to highlight both ends.
Markdown images show the same badges without the focus controls.

For a website, run `python3 -m diagram viewer docs/diagrams/how-it-works.svg`.
Serve `how-it-works.viewer.html` beside the two SVGs over HTTP. The page lets
readers change the diagram theme, enlarge it, or open it separately. Run the
command again after changing the title. Use the same command on the light SVG
in any project. Only embed trusted SVGs as objects.
