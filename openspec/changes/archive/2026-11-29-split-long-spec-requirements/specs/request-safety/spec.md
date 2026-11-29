# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
