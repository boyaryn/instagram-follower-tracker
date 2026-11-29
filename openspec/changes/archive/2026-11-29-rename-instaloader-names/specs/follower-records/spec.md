# Spec Delta

## ADDED Requirements

### Requirement: Out-of-date schema stops Instagram commands
A command that talks to Instagram SHALL check that the database schema is at the newest version before making any request, and SHALL stop with a refusal that tells the user to run `igft db upgrade` when it is not. Commands that make no Instagram request SHALL keep working as they did.

#### Scenario: Schema not upgraded after an update
- **WHEN** the user updates igft, does not run `igft db upgrade`, and runs `scan`, `resume`, `target add` or `session check`
- **THEN** the command exits with the refused exit code, tells the user to run `igft db upgrade`, and makes no Instagram request

#### Scenario: Schema up to date
- **WHEN** the schema is at the newest version
- **THEN** Instagram commands run as before
