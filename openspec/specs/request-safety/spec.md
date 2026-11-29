# request-safety Specification

## Purpose

Keeps the research account's Instagram traffic slow, bounded and quick to back off, so that block and challenge signals stop work at once and lead to a recorded cooldown or hold with clear next steps.

## Requirements

### Requirement: Randomised delay between pages
Between consecutive follower-page requests within a run, the tool SHALL wait a random time between 15 and 45 seconds. The minimum and maximum SHALL be configurable.

#### Scenario: Consecutive pages
- **WHEN** a scan fetches one page and then the next
- **THEN** the time between the two requests is at least the configured minimum and at most the configured maximum

#### Scenario: Invalid delay configuration
- **WHEN** the configured minimum delay is greater than the maximum, or either is negative
- **THEN** the tool exits with a configuration error before making any Instagram request

### Requirement: Page cap per run
A single `scan` or `resume` run SHALL fetch at most 300 pages. The cap SHALL be configurable. When the cap is reached, the scan SHALL stop, stay unfinished with its cursor saved, and the tool SHALL tell the user to resume it later.

#### Scenario: Cap reached
- **WHEN** a run fetches its 300th page and the follower list continues
- **THEN** the run stops without fetching another page, and the scan can be continued with `resume`

### Requirement: Stop immediately on a block signal
When any Instagram request returns a block or challenge signal, the tool SHALL stop the run at once and SHALL NOT retry the request. Pages saved before the signal SHALL be kept, and the scan SHALL stay resumable.

#### Scenario: Signal mid-scan
- **WHEN** Instagram returns a rate-limit response on the tenth page of a scan
- **THEN** no further request is made in that run, including no retry of the tenth page, and pages one to nine remain stored

### Requirement: Signal classification and recording
The tool SHALL classify every block signal as one of: rate limit, challenge or checkpoint, action block (`feedback_required`), or session rejected. The signal type and Instagram's raw message SHALL be recorded on the scan, when there is one, and on any cooldown it causes. The tool SHALL tell the user which signal occurred and what to do next. What counts as a rate limit, and as a challenge or checkpoint, is defined by the requirements "Rate limit signals" and "Challenge signals".

#### Scenario: Action block
- **WHEN** Instagram responds with `feedback_required`
- **THEN** the scan records the signal as an action block with Instagram's message, and the tool shows the type, the message, and when scanning can resume

#### Scenario: Challenge guidance
- **WHEN** Instagram responds with a challenge or checkpoint
- **THEN** the tool tells the user to verify the account by hand (for example in Firefox), restore the session if needed, and then run `session check`

#### Scenario: Redirect to the verification page
- **WHEN** Instagram answers a follower-page request with a redirect to its verification page (`/auth_platform/`)
- **THEN** the scan records the signal as a challenge with the redirect as Instagram's message, no further request is made, a cooldown and a challenge hold are set, and the tool gives the challenge guidance

#### Scenario: Redirect to the home page
- **WHEN** Instagram answers a follower-page request with a redirect to its home page
- **THEN** the scan records the signal as a rate limit with the redirect as Instagram's message, no further request is made and the request is not retried, a cooldown is set, and the scan stays unfinished with its cursor

#### Scenario: Withheld list guidance
- **WHEN** a scan stops because the follower list is being withheld from the research account
- **THEN** the tool says that Instagram is withholding the follower list from the account, shows when the cooldown ends, and tells the user to wait, to check in Firefox that a followers list opens before resuming, and not to restart the scan from page 1 to get past it

### Requirement: Rate limit signals
A block signal SHALL be classified as a rate limit when Instagram answers with HTTP 429 or a "please wait" message, or when it withholds the follower list from the research account, which Instagram signals by answering a follower-page request with a redirect to its home page or, after followers were already saved, with an empty page.

#### Scenario: Too many requests
- **WHEN** Instagram answers a request with HTTP 429
- **THEN** the signal is recorded as a rate limit with Instagram's message

#### Scenario: Please wait message
- **WHEN** Instagram answers a request with a message asking the user to wait
- **THEN** the signal is recorded as a rate limit with Instagram's message

#### Scenario: Empty page after saved followers
- **WHEN** a follower page comes back with no followers after the scan has saved followers
- **THEN** the signal is recorded as a rate limit

### Requirement: Challenge signals
A block signal SHALL be classified as a challenge or checkpoint when Instagram answers with one, including a redirect to Instagram's verification page, which may ask for nothing more than a confirmation that the user is human.

#### Scenario: Verification page that asks only for a human confirmation
- **WHEN** Instagram redirects a request to its verification page and that page asks for nothing more than a confirmation that the user is human
- **THEN** the signal is still recorded as a challenge

### Requirement: Errors that are not block signals
Any other failure of an Instagram request, such as a network error or an unrecognised response, SHALL stop the run without retrying and without setting a cooldown. Its raw message SHALL be recorded on the scan, and the scan SHALL stay resumable. A redirect to Instagram's home page in answer to a follower-page request is not such a failure; it is a block signal.

#### Scenario: Network failure
- **WHEN** a page request fails because the network is unavailable
- **THEN** the run stops, the error is recorded, no cooldown is set, and `resume` can continue the scan

#### Scenario: Follower list not visible
- **WHEN** a page request succeeds but returns no followers, as it does for a private target the research account does not follow, and the scan has saved no followers yet
- **THEN** the run stops as defined by follower scanning, no cooldown is set, and the scan stays resumable

#### Scenario: Other redirect
- **WHEN** Instagram answers a follower-page request with a redirect to a page that is not its verification, login, checkpoint or home page
- **THEN** the run stops, the redirect is recorded as the error, no cooldown is set, and the scan stays resumable

### Requirement: Cooldown after rate limit or action block
After a rate limit or an action block, the tool SHALL set a cooldown for the research account lasting 24 hours, or as long as Instagram states if that is longer. The default duration SHALL be configurable. The cooldown SHALL apply to the research account as a whole and SHALL persist across runs. While it is active, `scan`, `resume` and `target add` SHALL make no Instagram request and SHALL report when the cooldown ends. Commands that make no Instagram request SHALL keep working.

#### Scenario: Scan during cooldown
- **WHEN** a cooldown set 3 hours ago is active and the user runs `scan`
- **THEN** the tool makes no request and reports the time the cooldown ends

#### Scenario: Instagram states a longer wait
- **WHEN** a rate-limit message states that the account must wait 48 hours
- **THEN** the cooldown lasts 48 hours

#### Scenario: Instagram states a shorter wait
- **WHEN** a rate-limit message states a wait of 1 hour
- **THEN** the cooldown still lasts the configured 24 hours

#### Scenario: Cooldown over
- **WHEN** the cooldown has ended
- **THEN** `scan`, `resume` and `target add` are allowed again

### Requirement: Challenge hold
After a challenge or checkpoint, the tool SHALL set the same cooldown and SHALL also hold the research account. The hold SHALL lift only when the cooldown has ended and a `session check` has succeeded after the challenge was recorded. While the hold is active, `scan`, `resume` and `target add` SHALL make no Instagram request and SHALL state which of the two conditions is still missing.

#### Scenario: Cooldown ended but no session check
- **WHEN** 24 hours have passed since a challenge and no successful `session check` has run since
- **THEN** `scan` is refused and the tool tells the user to verify the account and run `session check`

#### Scenario: Session check during cooldown
- **WHEN** the user runs a successful `session check` 2 hours after a challenge
- **THEN** the check is recorded, and scanning is still refused until the cooldown ends

#### Scenario: Both conditions met
- **WHEN** the cooldown has ended and a successful `session check` ran after the challenge
- **THEN** the hold is lifted and `scan` is allowed

#### Scenario: Failed session check
- **WHEN** `session check` fails after a challenge
- **THEN** the hold stays in place

### Requirement: No cooldown for a rejected session
After a session rejected signal, the tool SHALL NOT set a cooldown. It SHALL stop and tell the user to log in to Instagram in Firefox and run `session import` again. Once the session is restored, `resume` SHALL be allowed straight away.

#### Scenario: Resume after restoring the session
- **WHEN** a scan stopped with a session rejected signal and the user has re-imported the session
- **THEN** `resume` is allowed immediately and continues the scan

### Requirement: Block signals from any command
The classification, recording, cooldown and hold rules SHALL apply to block signals raised by any command that talks to Instagram, including `target add` and `session check`, not only to scans.

#### Scenario: Rate limit on target add
- **WHEN** `target add` receives a rate-limit response
- **THEN** the target is not stored and a cooldown is set as for a scan
