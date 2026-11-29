# Design

## Context

See proposal.md. The validator's rule is on the description text between a requirement's header and its first scenario: at most 500 characters in ADDED requirements and in the main spec. `openspec validate --strict` turns the warning into a failure.

## Goals / Non-Goals

**Goals:**
- All six main specs pass `openspec validate --specs --strict`.
- No behavior is added, dropped or reworded in substance.

**Non-Goals:**
- Changing any requirement's meaning, or any code or test.
- Rewriting scenarios. Existing scenarios stay under the requirement they were under; new ones are added only where a moved sentence needs one (the validator requires at least one scenario per requirement).

## Decisions

**D1. Move sentences, do not rewrite them.** Each new description is a sentence or paragraph of the old one, word for word. The only edits are in the places named below.

**D2. Where a requirement is split.**
- `What counts as first seen`: four sentences. The first two stay. The baseline sentence and the once-per-target sentence each become an ADDED requirement with one new scenario. The existing scenarios ("Only a baseline exists", "Person seen again later", ...) stay under the modified requirement.
- `A page with no followers is not the end of the list`: four paragraphs. The first stays. The second and third become ADDED requirements, each with a scenario. The fourth (a target can turn private or stop being followed, and Instagram's answer looks the same as the end of a list) is background, not a behavior to test, so it becomes a scenario, "Access lost after the target was added". The existing five scenarios stay.
- `Signal classification and recording`: the single long sentence listing the signal types is the problem. The modified requirement now lists the four types plainly and points to two new requirements for what counts as a rate limit and as a challenge. The existing five scenarios stay, plus one scenario per new requirement.
- `Add a target`: the middle two sentences (no access check; the user follows a private profile first) become one ADDED requirement with a scenario.

**D3. Two edits that are not pure moves.** `Signal classification and recording` gains a sentence that points to the two new requirements, and its rate-limit and challenge lists are shortened to the type names. `Add a target` loses the sentence "Making sure the research account follows a private profile ... is the user's responsibility" from its own text, because the sentence lives in the new requirement beside it.

**D4. Merge into the main specs with MODIFIED and ADDED blocks.** Each MODIFIED block carries the whole requirement, scenarios included, as the schema requires.

## Risks / Trade-offs

- **[A moved sentence loses its context]** For example, "A person SHALL be reported as first seen at most once per target" now stands alone. Mitigation: each new requirement has a scenario that states the situation, and the existing scenarios still cover the original cases.
- **[Cross-references between requirements]** `request-safety` now says the definitions are in two other requirements. If one is removed later, the pointer must go too.

## Migration Plan

None. Specs only.

## Open Questions

None.
