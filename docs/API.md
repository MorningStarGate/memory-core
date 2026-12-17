# API reference

[Memory Core 0.1.4](../README.md) · [Example](../examples/muestrario.py) · [Public exports](../src/aurora_memory_core/__init__.py)

The package `aurora_memory_core` exports 26 functions and 15 types. The tables show call signatures, including defaults and keyword-only parameters. Each function links to its definition.

## Calling conventions

- Treat `handle` as an opaque workspace session. `Workspace` is internal. Close the session in a `finally` block.
- Pass `location` as a string or `Path`. Use an absolute local path ending in `.sqlite` under the source tree root. Each component below that root starts with an ASCII letter, digit or underscore. Subsequent characters may also include a hyphen or period. Avoid trailing periods, reserved names, redirected paths and multiply linked files. The adapter rejects existing transaction sidecar files.
- Keep the IDs returned by the API. Conversation, message, memory and revision IDs are distinct. Supply nonblank UTF-8 text.
- Use a nonempty list or tuple of `SourceRef` objects for `sources`. `Message.ref` provides the workspace and message IDs. Record a correction as another message.

## Workspaces and sessions

| Call | Returns | Behavior |
|---|---|---|
| [`create_workspace(location)`](../src/aurora_memory_core/api.py#L9) | `Workspace` | Create a new file and return an open session. The parent directory must exist. |
| [`open_workspace(location)`](../src/aurora_memory_core/api.py#L13) | `Workspace` | Open a compatible file in a fresh session. Pending presentations and selections do not carry over. |
| [`get_workspace_info(handle)`](../src/aurora_memory_core/api.py#L17) | `WorkspaceInfo` | Read the workspace identifier, schema version and creation time. |
| [`close_workspace(handle)`](../src/aurora_memory_core/api.py#L21) | `None` | Close the session and discard pending presentations and selections. The database remains on disk. |

## Conversations and original messages

| Call | Returns | Behavior |
|---|---|---|
| [`create_conversation(handle, title=None)`](../src/aurora_memory_core/services/conversations.py#L10) | `str` | Create a conversation and return its ID. The title is optional. |
| [`list_conversations(handle)`](../src/aurora_memory_core/services/conversations.py#L18) | `tuple[Conversation, ...]` | List the conversations in the open workspace. |
| [`append_message(handle, conversation_id, role, content)`](../src/aurora_memory_core/services/conversations.py#L23) | `Message` | Append the literal content at the next position. Supported roles are `user`, `assistant` and `system`. |
| [`get_message(handle, message_id)`](../src/aurora_memory_core/services/conversations.py#L36) | `Message` | Read an original message by ID. |
| [`list_messages(handle, conversation_id)`](../src/aurora_memory_core/services/conversations.py#L44) | `tuple[Message, ...]` | Read messages in conversation order. |

## Sources and revisions

| Call | Returns | Behavior |
|---|---|---|
| [`validate_sources(handle, sources)`](../src/aurora_memory_core/services/provenance.py#L14) | `tuple[SourceRef, ...]` | Validate source references in the given order. Each must be unique and belong to the same workspace. |
| [`get_sources(handle, revision_id)`](../src/aurora_memory_core/services/provenance.py#L19) | `tuple[Message, ...]` | Read the messages cited by a revision in source order. |
| [`create_memory(handle, text, sources)`](../src/aurora_memory_core/services/memories.py#L10) | `Draft` | Create a memory and its first draft revision with the supplied sources. |
| [`get_memory(handle, memory_id)`](../src/aurora_memory_core/services/review.py#L13) | `Memory` | Look up the current revision and availability. A memory may have no current revision. |
| [`get_revision(handle, revision_id)`](../src/aurora_memory_core/services/review.py#L18) | `Revision` | Read the revision, its base, decision, sources and eligibility. |
| [`list_revisions(handle, memory_id)`](../src/aurora_memory_core/services/review.py#L23) | `tuple[Revision, ...]` | Read the revision history. A higher revision number alone does not imply that a revision is current. |
| [`propose_revision(handle, memory_id, text, sources, expected_current_revision_id)`](../src/aurora_memory_core/services/review.py#L28) | `Revision` | Propose a new draft. The expected current ID must match, including `None`. Approval is never inherited. |

## Human review and availability

| Call | Returns | Behavior |
|---|---|---|
| [`present_review(handle, revision_id, operator_ref, decision)`](../src/aurora_memory_core/services/review.py#L48) | `Presentation` | Generate a review document for one revision, operator and intended decision, `CONFIRM` or `REJECT`. |
| [`submit_review(handle, revision_id, presentation, operator_ref, decision)`](../src/aurora_memory_core/services/review.py#L58) | `Revision` | Validate the presentation and record the decision. Use the same session, document, operator and intent. |
| [`reconstruct_review(handle, revision_id)`](../src/aurora_memory_core/services/review.py#L80) | `Presentation` | Reconstruct the historical presentation to verify its hash. This operation does not authorize a decision. |
| [`archive_revision(handle, revision_id)`](../src/aurora_memory_core/services/review.py#L92) | `Revision` | Archive the active, confirmed current revision. Source references and decisions remain available. |
| [`restore_revision(handle, revision_id)`](../src/aurora_memory_core/services/review.py#L96) | `Revision` | Restore an archived current revision. A superseded revision cannot be restored this way. |

### Review workflow

1. Identify the exact revision, the operator reference and the intended decision. The application must handle authentication separately.
2. Display the full MC-REVIEW-1 document and its hash. Ask the operator to verify the exact decision before calling `submit_review`. Skipping submission leaves the draft undecided.
3. If the session closes or the current revision changes, check the current state and present it again before requesting another decision. Never reuse a consumed presentation.
4. Read the decision (`DRAFT`, `CONFIRMED` or `REJECTED`) separately from availability (`ACTIVE`, `ARCHIVED`, `SUPERSEDED` or `None`). Check `is_current`, `stale` and `eligible` before selection. A confirmed revision still needs a separate session selection.

## Selection and preparation

| Call | Returns | Behavior |
|---|---|---|
| [`create_selection(handle, revision_ids)`](../src/aurora_memory_core/services/context.py#L12) | `Selection` | Select eligible revision IDs in order using a list or tuple. Empty selections are allowed. Duplicates are rejected. |
| [`cancel_selection(handle, selection)`](../src/aurora_memory_core/services/context.py#L28) | `Cancellation` | Revoke the selection and return the number of preparations already committed for it. |
| [`prepare_context(handle, selection, max_memories=None, max_bytes=None)`](../src/aurora_memory_core/services/context.py#L78) | `bytes` | Revalidate the selection, enforce limits, record the preparation and return the complete UTF-8 bytes. |
| [`deliver_context(handle, selection, consumer, *, max_memories, max_bytes)`](../src/aurora_memory_core/services/context.py#L82) | `DeliveryReceipt` | Prepare and commit, then call the consumer once with the bytes. The receipt carries the operation ID and acknowledgment status. |

### Limits and receipt handling

Both limits must be nonnegative integers. Booleans and the `None` defaults shown for `prepare_context` are invalid. `max_memories` counts revisions. `max_bytes` covers the entire MC-CONTEXT-1 representation, including its 27-byte empty form. Preparation rejects an over-limit block without truncation.

Keep the original selection object and session. A token alone cannot reconstruct a valid selection. A generation change can invalidate it even if the same revision becomes active again. The block follows selection order and contains revision text and source message IDs. Handle the bytes as sensitive data.

Choose a single preparation route. `deliver_context` performs its own preparation and takes both limits by keyword. Only an exact `True` from the callable consumer yields `ACKNOWLEDGED`. Another return value or an ordinary consumer exception yields `UNKNOWN` after commit. Check the operation ID before taking further action. Never resend automatically.

## Audit history

| Call | Returns | Behavior |
|---|---|---|
| [`list_audit_events(handle, *, after_sequence=0, limit=100, operation_type=None)`](../src/aurora_memory_core/services/audit.py#L5) | `tuple[AuditEvent, ...]` | Read a page in ascending audit sequence, excluding the cursor. The operation type filter is optional. |

Use an integer cursor from 0 through 2⁶³ − 1 and a page size from 1 through 1,000. Continue from the last returned audit sequence. Metadata can contain linkable identifiers. An audit row for preparation does not establish receipt.

## Types and fields

Fields appear in declaration order. Collection results are tuples.

| Type | Fields or purpose |
|---|---|
| `AuditEvent` | `audit_sequence`, `operation_id`, `operation_type`, `entity_ref`, `outcome`, `metadata`, `occurred_at` |
| `Cancellation` | `token`, `committed_preparations` |
| `Conversation` | `conversation_id`, `workspace_id`, `title`, `created_at` |
| `CoreError` | Domain exception. Inspect `code` and `code.value`. |
| `DeliveryReceipt` | `operation_id`, `committed`, `reception` |
| `Draft` | `workspace_id`, `memory_id`, `revision_id`, `text`, `sources`, `created_at`, `revision_number`, `state` |
| `ErrorCode` | Enumeration of the domain errors listed below. |
| `Memory` | `memory_id`, `current_revision_id`, `generation`, `availability` |
| `Message` | `workspace_id`, `message_id`, `conversation_id`, `position`, `role`, `content`, `created_at` |
| `Presentation` | `presentation_id`, `revision_id`, `operator_ref`, `decision`, `document`, `sha256` |
| `Revision` | `memory_id`, `revision_id`, `revision_number`, `base_revision_id`, `text`, `sources`, `state`, `availability`, `generation`, `is_current`, `stale`, `eligible`, `selected` |
| `Selected` | `workspace_id`, `memory_id`, `revision_id`, `generation`, `position` |
| `Selection` | `token`, `entries` |
| `SourceRef` | `workspace_id`, `message_id` |
| `WorkspaceInfo` | `workspace_id`, `schema_version`, `created_at` |

## Handling errors

Catch `CoreError` and inspect `error.code`. Do not log complete messages or review documents.

| Error codes | Suggested response |
|---|---|
| `WORKSPACE_INVALID`, `SCHEMA_UNSUPPORTED`, `WORKSPACE_MISMATCH` | Check the path, schema and workspace identity. Preserve the existing file. |
| `CONVERSATION_NOT_FOUND`, `MESSAGE_NOT_FOUND` | Verify the identifier and originating workspace. |
| `SOURCE_REQUIRED`, `SOURCE_INVALID`, `SOURCE_DUPLICATE` | Check membership, order and uniqueness of the source references. |
| `REVISION_CONFLICT`, `REVIEW_REQUIRED`, `DECISION_CONFLICT`, `MEMORY_ARCHIVED`, `MEMORY_SUPERSEDED` | Recheck the current revision, decision and availability before seeking a new decision. |
| `PRESENTATION_REQUIRED`, `PRESENTATION_MISMATCH`, `PRESENTATION_INVALIDATED` | Stop submission and review the document with the operator again. |
| `SELECTION_INVALID`, `SELECTION_INVALIDATED` | Discard the selection and request fresh authorization if needed. |
| `SERIALIZATION_INVALID`, `CAPACITY_EXCEEDED`, `PREPARATION_CONFLICT` | Check encoding, capacity and validity. Do not return fragments. |
| `INTEGRITY_FAILURE`, `PERSISTENCE_FAILURE` | Stop and retain available evidence. Inspect persisted state before deciding how to proceed. |

Invalid audit pagination parameters can raise `ValueError`. A non-callable consumer raises `TypeError`. If the caller is interrupted after commit, the operation can remain recorded even though the caller receives no response. Do not infer rollback from a missing response.

[Back to the overview](../README.md)
