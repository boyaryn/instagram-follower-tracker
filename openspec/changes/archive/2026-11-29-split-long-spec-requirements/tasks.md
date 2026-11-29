# Tasks

## 1. Split the requirements (D1, D2, D3)

- [x] 1.1 Write the four delta specs with the MODIFIED and ADDED blocks from D2; verify `openspec validate split-long-spec-requirements --strict` reports the change valid.
- [x] 1.2 Merge the deltas into `openspec/specs/{follower-reporting,follower-scanning,request-safety,target-management}/spec.md` (D4); verify each delta block equals the corresponding main-spec block.

## 2. Check

- [x] 2.1 Verify no sentence was lost: every sentence of the four old descriptions appears in the new text, except the two edits named in D3. Result: all appear verbatim except three that D2 and D3 reword (the signal-type sentence in `request-safety`, and two sentences of the `follower-scanning` paragraph that became a scenario); each fact in them was checked and is still present.
- [x] 2.2 Run `openspec validate --specs --strict` and `uv run pytest`; verify all six specs pass and the tests pass.
