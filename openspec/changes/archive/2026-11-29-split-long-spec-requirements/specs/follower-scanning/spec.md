# Spec Delta

## MODIFIED Requirements

### Requirement: A page with no followers is not the end of the list
A page that contains no followers SHALL NOT be treated as the end of the follower list, whether it is the first page or a later one, and whether the scan is a baseline or not. When a page contains no followers, the scan SHALL stop, stay unfinished with its saved cursor, and record the stop reason `list_unavailable`. A target that really has no followers therefore cannot be scanned.

#### Scenario: Private target the research account does not follow
- **WHEN** the first page of a baseline scan comes back successfully with no followers and no next cursor
- **THEN** the scan is not recorded as complete, it stays unfinished with the stop reason `list_unavailable`, nothing is stored for it, and the tool exits with a non-zero status and tells the user to check that the research account follows the target

#### Scenario: Access lost during a scan
- **WHEN** a scan has saved five pages and the sixth comes back with no followers
- **THEN** the five saved pages remain stored, the scan stays unfinished with its cursor and the stop reason `list_unavailable`, the signal is recorded as a rate limit, a cooldown is set, and the tool tells the user that Instagram is withholding the follower list and to wait before running `resume`

#### Scenario: Empty page at the start of a resumed run
- **WHEN** a scan that saved 200 pages in an earlier run is resumed and its first page in the new run comes back with no followers
- **THEN** it is handled as an empty page after saved pages, with a cooldown

#### Scenario: Cooldown applies after a withheld list
- **WHEN** a scan stopped with the stop reason `list_unavailable` after saved pages and the user runs `scan`, `resume` or `target add` during the cooldown
- **THEN** the tool makes no request and reports when the cooldown ends

#### Scenario: No cooldown
- **WHEN** a scan stops with the stop reason `list_unavailable` and it has saved no followers
- **THEN** no cooldown or hold is set, and `scan`, `resume` and `target add` are not refused because of it

#### Scenario: Access lost after the target was added
- **WHEN** a target turns private, or stops being followed by the research account, after it was added, and Instagram answers a follower request with a normal success and an empty list
- **THEN** the scan treats the page as one with no followers, because by its shape that answer cannot be told apart from the end of a list or from a restriction of the research account

## ADDED Requirements

### Requirement: No cooldown for an empty page before any follower is saved
If the scan has not yet saved any followers (in this run or an earlier one), the tool SHALL NOT set a cooldown. It SHALL tell the user that the follower list came back empty and that, if the target is private, the research account must follow it.

#### Scenario: Nothing saved in an earlier run either
- **WHEN** a scan whose earlier runs saved no followers is resumed and its first page comes back with no followers
- **THEN** no cooldown is set, and the tool tells the user that the follower list came back empty and that, if the target is private, the research account must follow it

### Requirement: An empty page after saved followers is a withheld list
If the scan has already saved followers, the empty page means the research account has most likely been restricted, and the tool SHALL treat it as a withheld follower list, a block signal defined by request safety: it SHALL set a cooldown and tell the user as for any withheld list, while the stop reason stays `list_unavailable`.

#### Scenario: Stop reason stays list_unavailable
- **WHEN** a page with no followers comes back after the scan has saved followers
- **THEN** a cooldown is set, the tool tells the user as for any withheld list, and the scan's stop reason is `list_unavailable`, not `block_signal`
