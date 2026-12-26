# Golden drift triage

The `golden` job is red. Work the tree top-down; stop at the first YES.

## Step 0 — get the delta
The job posted a `golden-diff` comment and a `golden-diff` artefact. Read the
comment. Do not open the JSON yet; the table names the field and the delta, and
the JSON will tempt you into a bulk regenerate.

## Step 1 — is the change intended?
Did this PR mean to alter geometry, pressure, contact, or the deck?

- **YES** → Step 5.
- **NO** → Step 2.

## Step 2 — did one field move, or many?
Count distinct fields across distinct fixtures.

- **One field, one fixture** → the fixture is probably stale or the change is
  local. Go to Step 3.
- **One field, many fixtures** → suspect a shared constant. Go to Step 4.
- **Many fields, many fixtures** → suspect a shared helper or the solver
  itself. Go to Step 4.

## Step 3 — local field
