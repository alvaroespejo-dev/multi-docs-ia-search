# Feature Specification: Editable Chat Welcome Screen

**Feature**: `002-chat-welcome-config`
**Status**: Draft
**Input**: User description: "Make the chat welcome screen configurable from the database: badge, title, description and suggested questions, editable by admins only."

## User Scenarios & Testing

### User Story 1 - Members see the configured welcome screen (Priority: P1)
A signed-in user opens the chat with no messages in the current conversation. They see the welcome badge, title, description and suggested questions that the admin has configured.

**Why this priority**: This is the visible result of the feature. Without it, nothing else matters.

**Independent Test**: Sign in as a member, open the chat, and confirm the displayed text matches the stored configuration.

**Acceptance Scenarios**
1. **Given** a stored welcome configuration, **When** a member opens the chat with no messages, **Then** the badge, title, description and suggested questions shown match the stored values.
2. **Given** a stored welcome configuration, **When** a suggested question is clicked, **Then** it is placed in the message box, as it is today.
3. **Given** the admin changed the configuration, **When** the member reloads the chat page, **Then** the new text is shown without rebuilding or redeploying the application.

### User Story 2 - Admin edits the welcome screen (Priority: P1)
An admin changes the badge, title, description or suggested questions from the application and saves them.

**Why this priority**: This is the reason for the feature: the institution owner must change the text without a developer.

**Independent Test**: Sign in as admin, edit the title, save, reload the chat page and confirm the new title is shown.

**Acceptance Scenarios**
1. **Given** an admin is signed in, **When** they open the welcome settings, **Then** the current values are pre-filled in an editable form.
2. **Given** an admin edits the values, **When** they save, **Then** the new values are stored and returned on the next read.
3. **Given** an admin enters an empty title or no suggested questions, **When** they save, **Then** the save is rejected with a clear message and nothing changes.
4. **Given** an admin enters more than the allowed length in any field, **When** they save, **Then** the save is rejected with a clear message and nothing changes.
5. **Given** a member is signed in, **When** they try to save a change, **Then** the change is rejected (the API returns 403) and the form is not shown to them.

### User Story 3 - Safe fallback when settings are unavailable (Priority: P2)
If the stored configuration cannot be loaded, the chat still works and shows the default welcome text.

**Why this priority**: The chat must not break because of a settings problem.

**Independent Test**: Make the settings read fail and confirm the chat page shows the default text and still allows questions.

**Acceptance Scenarios**
1. **Given** the settings cannot be read, **When** a member opens the chat, **Then** no welcome text is shown, no error blocks the page, and questions can still be asked.
2. **Given** no configuration has been stored yet, **When** the application starts, **Then** an empty configuration is stored, so the admin can fill it in.

### User Story 4 - Text is shown safely (Priority: P2)
Configured text is never interpreted as markup or code.

**Acceptance Scenarios**
1. **Given** an admin enters text containing HTML tags or script, **When** a member views the welcome screen, **Then** the text appears literally and no markup is executed.

### Edge Cases
- What happens when the stored configuration is malformed? The default text is used and the problem is logged.
- What happens when two admins save at the same time? The last save wins; no partial update is stored.
- What happens when the suggested questions list is too long? Saving more than 6 is rejected (see FR-008), so the screen never shows more than 6.

## Requirements

### Functional Requirements
- **FR-001**: The system MUST store the welcome configuration in the database as four values: badge, title, description and a list of suggested questions.
- **FR-002**: Any signed-in user MUST be able to read the welcome configuration.
- **FR-003**: Only admins MUST be able to change the welcome configuration; other users MUST receive a 403 response when they try.
- **FR-004**: The system MUST insert the default configuration when no stored configuration exists, so the first read always returns values.
- **FR-005**: The frontend MUST read the configuration when the chat page loads and display it on the welcome screen.
- **FR-006**: If reading the configuration fails, the frontend MUST display the default text and keep the chat usable.
- **FR-007**: The admin form MUST appear only to admins and MUST pre-fill the current values.
- **FR-008**: Saving MUST validate: badge and title are required; description is required; suggested questions contain 1 to 6 non-empty entries.
- **FR-009**: Length limits MUST be enforced on save: badge 40 characters, title 120 characters, description 500 characters, each suggested question 200 characters.
- **FR-010**: All configured text MUST be displayed as plain text, never as HTML.
- **FR-011**: Changes MUST take effect on the next page load for every user, without rebuilding or restarting the application.

### Key Entities
- **Welcome Configuration**: the single stored set of welcome values: badge, title, description, suggested questions, and the time it was last updated.

### Assumptions
- There is exactly one welcome configuration for the whole installation, not one per user or per conversation.
- The database is the only source of the welcome text. A fresh install seeds an empty row; the admin writes the text from the settings page. No welcome text is stored in code or in a JSON file.
- Language is not localised: the stored text is used as entered.
- Edits are not versioned and there is no change history in this feature.
- The admin form lives on a settings area reachable from the application; its exact placement is left to the implementation plan.
- Admin-only editing is final for this feature; member editing is out of scope.

## Success Criteria

### Measurable Outcomes
- **SC-001**: An admin can change the welcome title and see it on the chat page in under 1 minute, without a developer or a rebuild.
- **SC-002**: 100% of members who open the chat after a saved change see the new text on their next page load.
- **SC-003**: When the configuration cannot be read, 100% of chat page loads still show default text and allow a question to be asked.
- **SC-004**: 100% of attempts by non-admin users to change the configuration are refused.
- **SC-005**: Text containing markup is displayed literally in 100% of cases.
