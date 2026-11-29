# Spec Delta

## MODIFIED Requirements

### Requirement: Add a target
`target add <username>` SHALL resolve the profile with exactly one profile request and store it as a target with its numeric Instagram ID and username. The command SHALL obey the cooldown, challenge hold and block-signal handling defined by request safety.

#### Scenario: Public profile
- **WHEN** the user runs `target add` with the username of an existing public profile
- **THEN** the tool stores the target with its numeric ID and reports that it was added

#### Scenario: Private profile
- **WHEN** the user runs `target add` with the username of an existing private profile
- **THEN** the tool stores the target like any other and makes no check of whether the research account follows it

#### Scenario: Profile does not exist
- **WHEN** no profile exists with the given username
- **THEN** the tool stores nothing and exits with a non-zero status and a clear error

#### Scenario: Refused during cooldown
- **WHEN** a cooldown or challenge hold is active
- **THEN** `target add` makes no request and reports when the cooldown ends or what is needed to lift the hold

## ADDED Requirements

### Requirement: Adding a target does not check access to it
The command SHALL NOT check whether the profile is private or whether the research account follows it, because the profile page does not say. Making sure the research account follows a private profile before it is added and scanned is the user's responsibility.

#### Scenario: Private profile the research account does not follow
- **WHEN** the user runs `target add` with the username of an existing private profile that the research account does not follow
- **THEN** the tool stores the target and makes no request to find out whether the research account follows it, and following it before a scan stays the user's responsibility
