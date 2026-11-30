---
name: inbox
description: List every Tollgate question that waits for you, across all projects of a home or the current project, and record your answer. Use when the user runs /tollgate:inbox, asks what waits for them, or answers a question.
---

# Show the inbox

`TG` is the plugin root: two folders above this skill's base directory. Words: a **question** is one the driver asks when it is stuck, kept by the store in the state folder.

1. In a home, run `PYTHONPATH="$TG" python3 -P -m setup.inbox`. In a single project, run it with `--project .`.
2. Show each line: the project, the number of the question, its title, and its options.
3. Ask the user which option they pick for each question, and an optional hint for the role that reads it.
4. Record each answer with their words: `PYTHONPATH="$TG" python3 -P -m setup.inbox --project <project> answer <n> <decision> [hint]`. The decision must be one of the options.

5. A parked ticket waits for no question. When the user asks to go on with one, run `PYTHONPATH="$TG" python3 -P -m setup.inbox --project <project> resume <ticket> [hint]` with their hint. The ticket goes on from where it stopped the next time its task runs, with the hint for its next role, and the count of tries or rejected tests that parked it starts again. A cost stop still holds.

6. When the user says they merged a parked ticket's work on main by hand, run `PYTHONPATH="$TG" python3 -P -m setup.inbox --project <project> done <ticket> <commit> [hint]` with the commit on main that they name, and their hint. The command refuses a commit that is not on main. The next time its task runs, the ticket counts as merged, and the tickets after it start from main. Never run it unless the user said so.

Done when each answer prints `answered question <n>`, each resume prints `resumed ticket <ticket>`, each done prints `ticket <ticket> is done by a hand merge`, or the user has no answer yet.

Never pick an option for the user. Record only what they said.
