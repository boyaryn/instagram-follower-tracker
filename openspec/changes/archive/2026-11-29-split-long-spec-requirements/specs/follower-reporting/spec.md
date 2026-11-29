# Spec Delta

## MODIFIED Requirements

### Requirement: What counts as first seen
"First seen" SHALL mean the scan in which the tool first recorded the person as a follower of the target. The tool SHALL NOT claim when a person started following: a follower first seen in a later scan may have followed recently, or may have been missed by earlier scans because Instagram's list can reorder between page requests.

#### Scenario: Only a baseline exists
- **WHEN** the target's only scan is its baseline and the user runs `first-seen`
- **THEN** no followers are shown, and the tool states that the latest scan was the baseline

#### Scenario: Person seen again later
- **WHEN** a person was first seen in scan 2 and appears again in scan 3
- **THEN** `first-seen` after scan 3 does not show them

#### Scenario: Follower missed by earlier scans
- **WHEN** an existing follower of the target was not returned by any earlier scan and appears in scan 4
- **THEN** `first-seen` after scan 4 shows them like any other follower first seen in that scan

#### Scenario: Person first seen for a second target
- **WHEN** a person already follows target A and is first seen following target B in a non-baseline scan
- **THEN** they are reported as first seen for target B

## ADDED Requirements

### Requirement: Baseline followers are never reported as first seen
A follower first seen in the target's baseline scan SHALL never be reported by `first-seen`.

#### Scenario: Follower recorded by the baseline
- **WHEN** a person is first recorded in the target's baseline scan and the user runs `first-seen` after a later scan
- **THEN** the person is not shown

### Requirement: A person is first seen once per target
A person SHALL be reported as first seen at most once per target, in the scan where they were first seen for that target.

#### Scenario: Shown only after the scan that first saw them
- **WHEN** a person is first seen for a target in scan 2 and is returned again by scans 3 and 4
- **THEN** `first-seen` shows them after scan 2 and does not show them after scan 3 or scan 4
