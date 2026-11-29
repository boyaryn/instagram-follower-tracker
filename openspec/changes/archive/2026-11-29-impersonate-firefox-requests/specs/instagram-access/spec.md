# Spec Delta

## ADDED Requirements

### Requirement: Requests are presented as Firefox's
Every request the tool makes to Instagram SHALL be presented as one that Firefox sends to the Instagram web app: a Firefox connection, and for the kind of request (a page load, or a fetch of the followers list) the same request headers, in the same order, that Firefox sends for it. Headers that identify a script or a library, or that no browser sends, SHALL NOT be sent. The user agent and the `Accept-Language` header SHALL be configurable, so that they can match the user's own Firefox.

#### Scenario: Follower page request
- **WHEN** the tool requests a page of a target's followers
- **THEN** the request carries the headers and header order Firefox sends when it scrolls the followers list, with the target's profile as its referrer

#### Scenario: Page load request
- **WHEN** the tool loads the home page or a profile page
- **THEN** the request carries the headers and header order Firefox sends for a page it opens

#### Scenario: Values Instagram changes between requests
- **WHEN** Instagram sets a new CSRF token cookie or sends a new claim header in a response
- **THEN** the next request uses the new value, as the web app does, and the session saved by `session import` includes the cookies as they stood

## MODIFIED Requirements

### Requirement: Session check
`session check` SHALL make exactly one lightweight authenticated request with the saved session, the one Firefox makes when it opens Instagram's home page, and report whether the session works and which account it belongs to. `session check` SHALL be allowed while a cooldown or challenge hold is active.

#### Scenario: Working session
- **WHEN** the user runs `session check` and the saved session is accepted
- **THEN** the tool reports success and the account username, having made one request

#### Scenario: Rejected session
- **WHEN** the user runs `session check` and Instagram rejects the session
- **THEN** the tool reports failure with guidance on restoring the session and exits with a non-zero status

#### Scenario: Page that does not name the account
- **WHEN** the home page loads but names no logged-in account
- **THEN** the tool reports failure, sets no cooldown, and exits with a non-zero status
