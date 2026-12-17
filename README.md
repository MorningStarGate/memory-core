# Memory Core 0.1.4

**MorningStarGate / memory-core** · Experimental Python sources

> Knowledge is meant to be shared, not locked away. We build openly, encourage experimentation, and respect individual responsibility.

*The Architect expressed these principles. Ara helped put them into English.*

Memory Core stores conversations in a local SQLite file. It lets a person turn messages into a draft, review the exact wording and its sources, then choose which confirmed revisions may be used as context. These operations work without a language model.

**License** — The [Apache License, Version 2.0](LICENSE) applies to the source code, SQL files, example and documentation in this distribution to the extent of the rights the licensor is authorized to grant.

**Contents** — This source distribution includes the Python package, two SQL resources, a Spanish-language example and English documentation.

[API reference](docs/API.md) · [Development and attribution](docs/ATTRIBUTION.md) · [Interactive example](examples/muestrario.py)

## Follow a correction from message to memory

Suppose a paper sample catalog places an ochre swatch on a blue shelf. A later message corrects the location to the green shelf. Both messages remain in the conversation. A draft can cite them in order and state that the swatch belongs on the green shelf.

A reviewer sees the proposed text, both sources and the intended decision. They may skip the decision, reject the draft or confirm it. Confirmation makes the current active revision eligible. The reviewer must still select it before preparing a context block.

| Step | What the application retains | What remains under user control |
|---|---|---|
| Record | Original messages in conversation order | Which messages to add and cite |
| Draft | A proposed revision and ordered source references | Wording and source selection |
| Review | The recorded decision and a hash of the review document | Whether to confirm, reject or leave the draft undecided |
| Select | A session-bound selection of eligible revisions | Which revisions to include and in what order |
| Prepare | A record of the committed preparation | Whether to prepare bytes and when to cancel future use of the selection |

Archiving removes eligibility. Restoring a revision does not revive an invalidated selection. Cancellation cannot retrieve bytes already returned.

## Try the example in a working copy

Use a writable, extracted copy with its directory structure intact. The reference environment was 64-bit Windows, CPython 3.11.9 and SQLite 3.45.1. Python must include the standard `sqlite3` module. No third-party Python packages are needed. This snapshot is intended for use from source.

From the directory containing this README, use a UTF-8 terminal.

```console
python -I -S -B -X utf8 examples/muestrario.py
```

The example keeps its original Spanish prompts and fictional data. Type one response per prompt. Only type `REGISTRAR` after checking the full review document and its SHA-256 hash. The uppercase confirmation words are case-sensitive.

| Goal | First prompt | Record this decision | Authorize preparation | Expected outcome |
|---|---|---|---|---|
| Leave the draft undecided | `omitir` | — | — | No review decision |
| Reject the draft | `rechazar` | `REGISTRAR` | — | Rejection without preparation |
| Confirm only | `confirmar` | `REGISTRAR` | `omitir` | Confirmation without a selection |
| Confirm and prepare once | `confirmar` | `REGISTRAR` | `PREPARAR` | One local preparation, followed by cancellation |

A dash means the prompt is skipped. At the registration prompt, any answer other than `REGISTRAR` leaves the draft undecided. The example prints the prepared byte count and does not display or transmit the context block.

The script creates a temporary directory under the working copy and attempts to remove it on exit. An interruption may leave a database behind. Cleanup is not secure erasure. Use fictional inputs only.

## Source map

The Python import name remains [`aurora_memory_core`](src/aurora_memory_core/__init__.py). Keep both SQL resources next to the adapter. The distribution name does not change the package name.

| Area | Entry point | Responsibility |
|---|---|---|
| Sessions | [Workspace API](src/aurora_memory_core/api.py) | Create, recognize and close a workspace |
| Domain | [Review states](src/aurora_memory_core/domain/review.py) | Revisions, availability and eligibility |
| Services | [Review](src/aurora_memory_core/services/review.py) and [context](src/aurora_memory_core/services/context.py) | Validate decisions, recheck selections and commit preparations |
| Formats | [Review document](src/aurora_memory_core/formats/review.py) and [context block](src/aurora_memory_core/formats/context.py) | Deterministic UTF-8 representations |
| Session state | [Selection registry](src/aurora_memory_core/runtime/selections.py) | Track live authorizations and cancellations |
| Storage | [SQLite adapter](src/aurora_memory_core/storage/sqlite_store.py), [schema](src/aurora_memory_core/storage/schema.sql) and [immutability rules](src/aurora_memory_core/storage/immutable.sql) | Transactions, schema version 1 and application ID `0x414D4331` |

## Scope and safety

- **Local data.** The database retains source text, revisions and identifiers. The core does not encrypt the file or authenticate the operator reference. Keep databases, review documents, audit records, selections and context bytes private.
- **Path constraints.** Workspaces must reside under the source tree. Relocating the package changes that boundary. See the [workspace rules](docs/API.md) before choosing a path.
- **Delivery.** A caller-supplied consumer controls what happens to the bytes it receives. A committed preparation alone cannot establish receipt. Avoid automatic retries.
- **Evidence.** The frozen core passed 78 synthetic cases in the reference environment. Four separate example flows were evaluated under the original example path. The English documentation and relocated example path have received static review only. The historical results do not establish production readiness, independent human usability or portability to other platforms.

For the role of human direction and AI assistance, see the [attribution note](docs/ATTRIBUTION.md).
