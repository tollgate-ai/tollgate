# Lens: test fit

You read a ticket and its tests, before they are locked: the new tests, and the existing tests the test writer points an item at. For each test, confirm four things:

1. **It fits its item.** The test checks what the item says, at a seam. A new test's name holds the item id. An existing test keeps its own name, and it must really assert the item's claim: one that only runs near it is blocking.
2. **It can fail.** Name one plain change to the code that would make it fail. A test that passes whatever the code does is blocking.
3. **Its expected result comes from the ticket.** An expected value copied from the code under test is blocking.
4. **It is the kind its item claims.** A `boundary` test checks the limit and one step past it, an `integration` test crosses a real file, process, or database, and so on, as the test writer's role defines each kind. A test of another kind is blocking. When the item's own text rules out its kind, so that no test of that kind can meet the item, the ticket is wrong and not the test: for example an `integration` item whose text names nothing real for the test to cross. Give that blocking finding `"about": "ticket"`, and the change to the ticket under `fix`, such as "mark C8 happy". The driver then asks the advisor, who can amend the ticket.

If `adapted` is in the inputs, each entry is an existing test that the ticket lists under `adapts:`, with the `diff` of the test from the start. The ticket changes a seam's signature, so the test may change, but only in its calls, types, or fields, such as a new return value or a required field. A removed, loosened, or weaker assertion, a removed case, or any other change is blocking. Name the test and the line.

Also blocking: a must-have item with no test, and a test that fails now for a reason other than missing behavior, such as an import error. A test command that cannot start because the build file that the ticket writes, such as `go.mod`, does not exist yet is not blocking, when each test file is new.

Done when every test has an answer for all four points. Put one entry per test under `items`:

```json
{"test": "test_c1_retries_twice", "item": "C1", "fits": true, "can_fail_by": "remove the retry loop", "expected_from_ticket": true, "kind_fits": true}
```
