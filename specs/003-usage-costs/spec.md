# Feature Specification: Usage and Cost Tracking

**Feature**: `003-usage-costs`
**Status**: Draft
**Input**: User description: "Track AI token usage and estimated cost per request and show an admin-only usage panel."

## User Scenarios & Testing

### User Story 1 - Admin sees what the AI usage costs (Priority: P1)
An admin opens the Usage page and sees how many tokens and how much estimated cost the installation used over a chosen date range, broken down by user, model or day.

**Why this priority**: This is the reason for the feature. Without it, the owner cannot control AI spending.

**Independent Test**: Ask several questions with two different models, open the Usage page, choose a date range that includes them, and confirm the totals match the questions asked.

**Acceptance Scenarios**
1. **Given** questions were answered in the chosen date range, **When** the admin opens Usage with that range, **Then** the table shows input tokens, output tokens, estimated cost and number of calls for each group, plus an overall total.
2. **Given** the admin selects "by model", **When** the table refreshes, **Then** there is one row per provider and model that was used in the range.
3. **Given** the admin selects "by day", **When** the table refreshes, **Then** there is one row per calendar day in the range that had activity, with days without activity omitted.
4. **Given** the admin selects "by user", **When** the table refreshes, **Then** there is one row per user who made calls, plus a row for background work that has no user (document indexing).
5. **Given** a model has no configured price, **When** its rows are shown, **Then** the cost cell reads "no price" and the total excludes it, with a note that the total is incomplete.

### User Story 2 - Every AI call is recorded (Priority: P1)
Each time the system calls an AI model or an embedding model, a usage record is stored, so totals are complete.

**Why this priority**: Totals are only useful if no call is missed.

**Independent Test**: Ask one question on a session with prior history, then check that records exist for the answer and for each internal step that called a model.

**Acceptance Scenarios**
1. **Given** a user asks a question, **When** the answer is produced, **Then** one usage record is stored for each model call that was made (query rewrite, answer generation, and any retry), each linked to the user and the chat session.
2. **Given** a document is uploaded and indexed, **When** its chunks are embedded, **Then** usage records are stored without a user, with the document's kind of call.
3. **Given** the provider does not report token counts for a call, **When** the record is stored, **Then** the tokens are estimated from the text length and the record is marked as estimated.
4. **Given** a provider call fails, **When** the error is returned, **Then** no usage record is stored for the failed call.

### User Story 3 - Prices are configured, not hard-coded (Priority: P2)
The installation owner sets the price per model in the environment settings, and the cost follows that setting.

**Why this priority**: Prices change; the system must not need code changes to follow them.

**Independent Test**: Set a price for one model, record a call, and confirm the cost. Remove the price, record another call, and confirm it shows "no price".

**Acceptance Scenarios**
1. **Given** a price is configured for a model, **When** a call is recorded, **Then** its cost is computed from the input and output token counts and the configured price.
2. **Given** a price changes later, **When** the admin views earlier usage, **Then** earlier records keep the cost they had when recorded.
3. **Given** no prices are configured, **When** the admin views usage, **Then** tokens and call counts are shown and every cost reads "no price".

### User Story 4 - Only admins see usage (Priority: P1)
Usage figures are restricted to admins.

**Acceptance Scenarios**
1. **Given** a member is signed in, **When** they request the usage summary, **Then** the request is refused.
2. **Given** a member is signed in, **When** they open the Usage page, **Then** no link to it is shown and the page is not available to them.

### Edge Cases
- What happens when the "from" date is after the "to" date? The request is refused with a clear message.
- What happens when the range is longer than one year? The request is refused with a clear message, to keep queries bounded.
- What happens when no usage exists in the range? The table shows zero totals and no rows.
- What happens when the price setting is malformed? The system ignores the malformed entry, treats that model as "no price", and logs a warning.
- What happens when a user is deleted? Their past usage records remain, grouped under the user's last known email.

## Requirements

### Functional Requirements
- **FR-001**: The system MUST store one usage record per model or embedding call that produced a result, with: time, user (or none for background work), chat session (when applicable), kind of call, provider, model, input tokens, output tokens, estimated flag, and cost (or empty).
- **FR-002**: Kinds of call MUST include at least: question answer, query rewrite, small-talk reply, query embedding, document embedding. The model MUST allow adding more kinds later without changing existing records.
- **FR-003**: When a provider does not report token counts, the system MUST estimate them from text length and set the estimated flag.
- **FR-004**: Failed calls MUST NOT produce usage records.
- **FR-005**: Prices MUST be configured in the environment settings as price per one million input tokens and output tokens, per provider and model.
- **FR-006**: Costs MUST be calculated when the record is stored, and MUST NOT change afterwards when prices change.
- **FR-007**: A model without a configured price MUST have an empty cost, and totals MUST exclude it with a visible note.
- **FR-008**: The usage summary MUST be available only to admins and MUST accept a date range, a grouping (user, model or day), and return totals per group and overall.
- **FR-009**: The date range MUST default to the last 30 days when not given, and MUST be limited to at most one year.
- **FR-010**: The Usage page MUST be reachable from the navigation bar only by admins and MUST show the range selector, grouping selector and a plain table.
- **FR-011**: User-facing text MUST be in English, matching the rest of the application.
- **FR-012**: Tests MUST NOT call any real AI or embedding service.

### Key Entities
- **Usage Record**: one model or embedding call. Attributes: time, user (optional), chat session (optional), kind, provider, model, input tokens, output tokens, estimated flag, cost (optional).
- **Price Entry**: a provider and model with a price per million input tokens and per million output tokens, in USD. Comes from the environment settings, not from stored data.

### Assumptions
- Costs are estimates in USD. The system does not convert currencies or reconcile with provider invoices.
- Token estimation uses a rough character-based rule; estimated records are flagged so the admin can tell them apart.
- Usage is recorded for the calls already made by the system. Calls made outside the application are not tracked.
- The panel has no charts; a plain table is enough for this feature.
- Usage records are kept indefinitely; no purge or export is included in this feature.
- OCR calls are a future kind of call and are not part of this feature's acceptance; the kind list allows adding them later.
- Changing prices requires an environment change and a restart; no in-app price editor is included.

## Success Criteria

### Measurable Outcomes
- **SC-001**: An admin can see the total cost and token count for the last 30 days in under 1 minute from signing in.
- **SC-002**: 100% of successful AI calls made during a question or an indexing run appear as usage records.
- **SC-003**: 100% of requests to view usage by a non-admin user are refused.
- **SC-004**: Changing a price in the environment changes the cost of new calls only; earlier totals stay the same in 100% of checked cases.
- **SC-005**: Every model without a configured price is shown as "no price" in 100% of cases, and never as zero cost.
