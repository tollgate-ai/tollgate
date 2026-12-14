---
name: diagram
description: Draw a diagram as an SVG file in light and dark, one that a person reads at a glance, from the plugin's asset files only: a flowchart in the standard shapes, a UML sequence diagram, a UML state machine, a C4 diagram of software architecture, a UML use case diagram, a UML class diagram, an ER diagram with crow's feet, an illustrated journey, or an isometric scene for the big picture. Every shape moves with its file's own animation. Use whenever a README, doc, plan, or report needs a diagram, a flowchart, a sequence or state diagram, a C4 or architecture picture, a use case, class, or ER diagram, or icons. Never use Mermaid or a picture of text.
---

# Draw a diagram

`TG` is the plugin root: two folders above this skill's base directory. The diagrams of a project live in one folder, `docs/diagrams/` unless the project already has another. Each diagram is a JSON spec in `<folder>/src/<name>.json`. The command draws `<name>.svg` and `<name>-dark.svg` next to it:

```sh
PYTHONPATH="$TG" python3 -P -m diagram build docs/diagrams          # draw them all
PYTHONPATH="$TG" python3 -P -m diagram build docs/diagrams --check  # 1 if one is out of date
PYTHONPATH="$TG" python3 -P -m diagram assets                       # every asset a spec can name
PYTHONPATH="$TG" python3 -P -m diagram assets --category uml        # one category
```

A bad spec ends with 2 and a plain message that names the problem.

## The assets

Every shape, icon, arrow, and frame in every diagram is one file of `$TG/diagram/assets`. The command places the files; it never draws a shape of its own. Only the words, a patch of the page behind words, and the page are drawn around them.

- `python3 -m diagram assets` lists each file with its size, its projections (flat, isometric), its accent, and what it is for. `$TG/docs/diagrams/assets.svg` shows every flat file with its name.
- A name that is not an asset is an error. When no asset fits a part, stop and ask the person. Never draw a stand-in.
- Use the same asset for the same thing in every diagram of the project.

### AWS icons

For an AWS service, use the AWS Architecture Icon, an asset whose name starts with `aws-`. List them by category:

```bash
PYTHONPATH="$TG" python3 -P -m diagram assets --category aws            # services
PYTHONPATH="$TG" python3 -P -m diagram assets --category aws-resource   # resources, such as a NAT gateway
PYTHONPATH="$TG" python3 -P -m diagram assets --category aws-group      # groups, such as a VPC or an account
PYTHONPATH="$TG" python3 -P -m diagram assets --category aws-category   # service categories
```

- Draw an AWS icon flat, as the `shape` of a node in a flow or a C4 diagram. AWS's guidelines forbid a skewed icon, so a scene and an isometric journey refuse one.
- Put the nodes of one VPC, account, or Region in a group, and name it in the `label`.
- Never change an AWS icon's color. The light and the dark theme keep it as AWS drew it.
- AWS draws some icons twice, once for a light page and once for a dark one, such as `aws-res-internet-light` and `aws-res-internet-dark`. Name either one: each theme draws the version for its page.
- The asset sheet leaves the AWS icons out. Use the commands above to find one.

What a spec can set on a box, in every kind of diagram:

| Key | Values | What it does |
|---|---|---|
| `kind` | `you`, `ai`, `server`, `check`, `advisor`, `neutral` | Who acts. Sets the accent, the icon, and the small label over the title. |
| `names` | `{"server": "Your machine"}` | Renames the small label of a kind, for the whole diagram. |
| `color` | `blue`, `purple`, `cyan`, `orange`, `pink` | Another accent, by name. |
| `icon` | an asset name | Another icon over the title. |
| `animation` | `default`, `none`, `blink`, `lift`, `spin` | The file's own motion, none, or a motion of the whole file. |
| `tag`, `step` | text, a number | Sets the small label, or adds STEP n to it. |

And on an arrow:

| Key | Values | What it does |
|---|---|---|
| `end` | `straight-pulse`, `directed`, `message`, `reply`, `association`, `inheritance`, `realization`, `dependency`, `composition`, `aggregation`, `one`, `zero-or-one`, `one-or-many`, `zero-or-many` | The connector file of the line and its head. |
| `start` | the same names | A head at the start too. |
| `tone` | `pass`, `fail` | Cyan for a pass, pink for a fail. Always with a label. |
| `loop`, `route`, `shift` | see the kind | Where the arrow goes. |

A group takes `frame`: `frame-rounded-wide` (the default), `frame-dashed-wide`, `frame-double-wide`, `frame-box-wide`, or another file whose name starts with `frame-`.

## Write for a person

The reader has never seen the project's code. Every word in the picture is for them.

- Use plain words. No ids, tag names, hashes, file paths, job names, or code names in a box. "Lock the tests", not "freeze-lock" or `tg/freeze/T-12/1`. A name from the code may appear once, small, on the last line of a box, when the reader needs it to find the code.
- Use the same word for the same thing in every diagram and in the text around it.
- Name the real thing. "Your laptop", not "the client"; "the gate", not "the checker".
- A box has a title of a few words, then at most two short lines.
- One diagram, one idea, about ten boxes at most. Split a bigger one.
- `desc` says what the picture means, in one or two sentences, for someone who cannot see it.
- Give every box the `kind` closest to its meaning, and name the kinds for the reader with `names`: "the server" alone tells a reader nothing.

## How it moves

You set nothing for motion. Each shape runs its file's dash once round its outline, one shape after another, in the order of the drawing. Each arrow runs its dash all the time, in its own direction. With "reduce motion" set, nothing moves. `"animation": "none"` keeps one box still.

## Pick the kind

Each kind has a working spec in `$TG/docs/diagrams/src`. Copy it, then change the words.

| Kind | `type` | For | Copy |
|---|---|---|---|
| flow | `flow` (the default) | a process, steps, choices | `one-ticket.json` |
| sequence | `sequence` | one scenario between parts, in time order | `one-ticket-sequence.json` |
| state machine | `state` | one thing with a lifecycle | `task-lifecycle.json` |
| C4 | `c4` | software architecture: context, container, component, dynamic, deployment | `c4-container.json` |
| use case | `usecase` | who uses a system, and for what | `usecase.json` |
| class | `class` | types and how they relate | `plan-model.json` |
| ER | `er` | stored data and the keys that link it | `store-records.json` |
| journey | `journey` | illustrate two to six steps and an optional retry | `hero.json` |
| scene | `scene` | the big picture: places, who holds what, what talks to what | `how-it-works.json` |

The full format of each kind, with every option, is at the top of its module in `$TG/diagram/`: `flow.py`, `sequence.py`, `state.py`, `c4.py`, `usecase.py`, `model.py` (class and ER), `journey.py`, and `scene.py`.

## A flow

- `nodes`: on a grid of `col` and `row`. `text` is the title, then the lines under it, split by `\n`.
- `shape`: an asset name. These shapes hold their words inside, and every node of one shape has one size:
  - `terminal`: where the flow begins and ends.
  - `process`: something is done. The default.
  - `decision`: a yes or no question; give it two arrows out, each with a label.
  - `data`: something comes in or goes out.
  - `document`: a plan, a report, a file a person reads.
  - `stored-data`: something stored: a database, locked tests.
  - `subprocess`: a step that has its own diagram.
  - `delay`: the flow waits, for a person or for time.
  - `manual-operation`: a person does it by hand. `manual`: a person types it in.
  - `display`, `preparation`, `internal-storage`, `loop-limit`, `off-page`, `hexagon-tall`, and the UML boxes `activity`, `use-case`, `component`, and `note`.
  - Any other asset, such as `actor`, `server`, or `database`, stands over its words.
- `edges`: arrows. `label` says what travels or why. `loop` (left, right, above, below) is an arrow that goes back. `route` (vhv, vh, hv) picks where it bends.
- `groups`: a frame around nodes that belong together, such as "For each ticket", with a `label` and a `type` over its top left. Groups nest.
- `heading`: a title over the top left.

## A sequence

- `participants`: the parts, in a row across the top. Each is the `lifeline` file: a head with its icon and title, over a dashed line down the page.
- `messages`: one row each, top to bottom. A call is the `message` connector. `"reply": true` is the `reply` connector, dashed. A message to the same participant is a self-message. `tone` is `pass` or `fail`.
- `activations`: the `activation` file, a bar on a lifeline while that part is busy, from one message to another, counted from 0. A bar in a bar sits a little to the right.
- `frames`: the `frame-tab-wide` file around messages. `loop` repeats them, `alt` picks one of two or more ways, `opt` happens only when its guard holds. Write each guard as a plain condition; the brackets are added.
- About ten to fourteen messages. Split a longer scenario.

## A state machine

- `states`: the `state` file on a grid of `col` and `row`, with `kind` for who acts in that state. `"initial": true` is the `initial-state` file, a filled dot. `"final": true` is the `final-state` file, a ring with a dot.
- `parent`: puts a state inside another one, one level deep. The outer state is a frame, and may have its own initial state.
- `transitions`: arrows labeled with the `event`, then the `guard` in brackets, both optional. A transition from a state to itself is a loop, such as another try. `shift` moves an arrow along a side so two arrows can share it.
- About eight to twelve states. Name each for what is true while the thing waits there, such as "At the gate", not for a function.

## A C4 diagram

- `level`: `context`, `container`, `component`, `dynamic`, or `deployment`. It titles the picture, as in "Container diagram for Tollgate", and decides which elements it may hold: a wrong one is an error.
- `elements`: each has a `type`, drawn as an asset: `person` (`actor`), `system` and `container` (`process`), `database` (`stored-data`), `queue` (`queue`), `component` (`component`), or `node` (`server`). Give it a `name`, a `tech` for a container or a component, and a `description` of a few words.
- `"external": true`: outside the thing the diagram is about. It takes the neutral accent, and says so: "[External System]".
- `boundaries`: the `frame-dashed-wide` file around the elements whose `parent` names it. One nests in another through its own `parent`. Keep the cells inside a boundary for its own elements: the drawing refuses one that sits there without being inside.
- `relations`: arrows. `label` says what happens, `tech` says how. Every relation needs a label. `"dashed": true` is the `dependency` connector.
- At the `dynamic` level the arrows are numbered 1, 2, 3 in the order you list them.
- At the `deployment` level each boundary is a node, with its `type` as a stereotype, as in "Your machine «device»". The outermost is `frame-double-wide`; a node in a node is `frame-rounded-wide`.
- `"style": "isometric"`: the same spec drawn as a scene. Each boundary is a zone, each element an asset on the floor, each relation a numbered lane. A relation with `loop`, or to its own element, is refused. To draw one spec both ways, add a file with one line: `{"from": "c4-container.json", "style": "isometric"}`.

## A use case diagram

- `system`: the name of the system. Its border, the `frame-box-wide` file, holds every use case.
- `actors`: the `actor` file, outside the border, on a grid of `col` and `row`.
- `cases`: the `use-case` file inside the border, each a goal in a few words, such as "Approve a change".
- `links`: the `association` connector from an actor to a use case. `"type": "include"` or `"extend"` joins two use cases with the `dependency` connector, labeled «include» or «extend». Put the two in one column or one row, so the label has room.

## A class diagram

- `classes`: the `class` file in three compartments: the `name`, the `fields`, the `methods`. Each compartment grows to fit its lines; a class with no methods shows that compartment empty. `stereotype` goes over the name in guillemets; `"abstract": true` sets the name in italics.
- `relations`: read each as a sentence, `from` first. `type` is `inherits` (`inheritance`), `implements` (`realization`), `owns` (`composition`, a filled diamond at `from`), `has` (`aggregation`, a hollow diamond at `from`), `association` (no head; `"arrow": true` uses `directed`), or `uses` (`dependency`).
- `ends`: the multiplicity by each end, such as `["1", "0..*"]`; `roles` a role name before it. `label` sits in the middle.
- Field and method names are names the reader types, so write them as in the code. About eight classes.

## An ER diagram

- `tables`: the `entity` file: a band for the `name`, then one row for each of the `columns`: a `name`, a `type`, and a `key` of `pk`, `fk`, or `pk fk`, shown in the key column.
- `relations`: a crow's foot end at each table. `ends` names them, the end at `from` first: `exactly one`, `zero or one`, `one or many`, `zero or many` (`one` and `many` for short). They draw the files `one`, `zero-or-one`, `one-or-many`, and `zero-or-many`.
- When the data is not in a database, such as signed files, draw the records and the keys that truly link them, and say so in `desc`.

## A journey

For a creative walkthrough use the illustrated journey template in `docs/diagrams/src/ticket-journey.json`. Choose `layout` of `auto` for five or six stages across two rows, `snake` to fold four to six, or `row` for a retry. Use the exact role assets from `python3 -m diagram assets --category tollgate`. Inspect both themes at article width. Check that arrows reach the card edge and captions stay inside each card.

Use `journey` for a short walkthrough. Give each stage an `asset`, a short `head`, and optional `sub` and `color`. The default projection is isometric. Set `projection` to `flat` for the whole journey or one stage. For a return arrow set `retry` to `{"from":3,"to":2,"label":"Revise"}`. Numbers start at one. Use a flow when several decisions branch.

## A scene
Each lane and legend entry shares a numbered badge. Use `tone` for pass or fail, `color` for an explicit accent, or `kind` for the role. For a web page, run `python3 -m diagram viewer <folder>/<name>.svg` from the plugin root after building. Serve the resulting .viewer.html beside both trusted SVGs. Check keyboard focus and both themes.

A README or a talk needs a picture that a person remembers: isometric assets on a floor, numbered lanes between them, and a legend.

- `objects`: each has an `id`, an `asset`, an `at` of `[x, y]` ground units, a `head` (its name), and a `sub` (one short line). x runs down-right on the page, y runs down-left. An asset with an isometric file stands in its own depth; a flat one lies on the floor.
- `steps`: each has a `from`, a `to`, a `text`, and a `kind`. The order of the list is the order of the numbers. A reply is its own step, the other way. `tone` is `pass` or `fail`.
- `zones`: a frame on the floor under the objects that belong together, with a `label`.
- `caption`: the big title and one line under it.
- Put objects at least 300 ground units apart, in a line along x or y where you can: a lane runs along x first and then along y. `"route": "yx"` goes along y first, to go around an object.

## Check it

1. Look at both files the way a reader will. Open them in a browser, or render them: `rsvg-convert -z 1.3 <file>.svg -o /tmp/x.png`, then read the PNG. A still render shows each moving dash where it starts, and repeats a dash on a long line; a browser shows one.
2. Fix anything that overlaps: a label on a box, an arrow through text, two labels touching. Move a node, pick another `route`, or shorten the words.
3. Keep it under about 1000 pixels wide, so the text stays readable on a code host's page.

## Put it in the markdown

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/<name>-dark.svg">
  <img alt="<the title>" src="docs/diagrams/<name>.svg">
</picture>
```

Write the paths relative to the markdown file. Commit the spec and both SVG files together.

## What every drawing already does

The command takes care of these; do not undo them by hand.

- Real text, a `title` and a `desc` a screen reader reads, and `role="img"`.
- No scripts, no gradients, and no outside files, so a browser or a code host shows it as it is.
- One copy of each file in both themes: the light theme changes the colours by rule.
- Text dark or light enough to read in both themes: 4.5 to 1 for text, 3 to 1 for lines.
- Colour means who acts, and the words say it too, so nobody needs the colour.
- Motion only shows direction and order, and stops for a reader who turns on "reduce motion".
- A full square background, so no corner shows through on a page of the other theme.
