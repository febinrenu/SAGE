# ADR-015: No user accounts; conversation history lives in the browser

Status: accepted

## Context

The assistant keeps conversations on the server so a follow-up can use earlier turns (for example a
clarifying answer). A History page is useful. But the service has no user accounts, and adding them
(sign-up, sessions, password storage, recovery) is out of scope for a support agent demo and would add
the largest security surface in the system.

## Decision

- There are no accounts. Anyone can ask questions; the API key is held by the web server (ADR-013).
- The server stores conversations by an unguessable id (a UUID). The API has no route that lists
  conversations, so one visitor can never enumerate another's questions.
- The browser keeps the ids of conversations it started, with the first question and the last outcome,
  in `localStorage` (`src/lib/storage/history.ts`). The History page reads only this list; opening an
  entry loads that conversation from the server by id. Removing an entry or clearing history forgets it
  locally only. The server copy stays until the database is rebuilt; there is no retention job for
  conversations yet (request traces, which never hold question text, are pruned after 30 days).
- Preferences (theme, motion, density, default model profile when allowed) are stored the same way.
  Every read is wrapped so that blocked or corrupt storage only forgets; it never breaks a page.

## Consequences

- History is per browser and per device; it does not follow a person to another machine.
- Anyone holding a conversation link can open that conversation. Links are not guessable, and the
  conversations contain only questions about public documentation.
- Adding accounts later means adding an owner to the conversation record and a list route behind
  authentication; nothing in the current design blocks that.
