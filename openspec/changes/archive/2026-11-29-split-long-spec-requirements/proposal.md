# Proposal

## Why

`openspec validate --specs --strict` fails for four specs because one requirement in each has a description over 500 characters: the validator wants one behavior per requirement, with examples and edge cases in scenarios. The archive guidance says to split such requirements only in a change made for that purpose. This is that change. It alters no behavior.

## What Changes

- `follower-reporting`: "What counts as first seen" keeps the definition and the no-claim rule; the baseline rule and the once-per-target rule become their own requirements.
- `follower-scanning`: "A page with no followers is not the end of the list" keeps the stop rule; the empty-page-before-any-follower rule and the empty-page-after-saved-followers rule become their own requirements; the paragraph about a target that turns private becomes a scenario.
- `request-safety`: "Signal classification and recording" keeps the list of four signal types and the recording rule; what counts as a rate limit and as a challenge move into "Rate limit signals" and "Challenge signals".
- `target-management`: "Add a target" keeps the one-request rule and the obey-cooldown rule; the no-access-check rule becomes "Adding a target does not check access to it".
- Every sentence of the old text appears once in the new text, unchanged except where noted in design.md. Existing scenarios stay where they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `follower-reporting`, `follower-scanning`, `request-safety`, `target-management`: requirements split as above, no change in behavior.

## Impact

- Specs only: `openspec/specs/*/spec.md` after sync. No code, tests, database or configuration change.
- `openspec validate --specs --strict` passes for all six specs.
