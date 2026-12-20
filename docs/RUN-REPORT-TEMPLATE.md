# Run report — <RUN ID>

**Agent:** <name> · **Runbook:** v<version> · **Opened:** <UTC>

## Status

<COMPLETE | BLOCKED | FAILED — one line, plain>

## Stage table

| Stage | State | Evidence |
|---|---|---|
| decode | | |
| draft | | |
| run | | |
| list | | |
| design | | |
| aggregate | | |

## Evidence

- `output/runs/<id>/design/wall_marks.confirmed.json` — <n> confirmed mark(s)

- `output/runs/<id>/AGENT.json` — <agent, version>
- `output/runs/<id>/index.html` — <absolute path>
- `run_state.py status` output, pasted verbatim
- <assessment path, schedules, decks>

## Engineering result

<design_ok, FAIL/WARN counts, the FAIL member list>

## Open items and next action

<what is still open, who it waits on, the single next command>
