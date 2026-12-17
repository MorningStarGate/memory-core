# Memory Core 0.1.4

**MorningStarGate / memory-core** · Experimental Python sources

> Knowledge is meant to be shared, not locked away. We build openly, encourage experimentation, and respect individual responsibility.

*The Architect expressed these principles. Ara helped put them into English.*

Memory Core stores conversations in a local SQLite file. It lets a person turn messages into a draft, review the exact wording and its sources, then choose which confirmed revisions may be used as context. These operations work without a language model.

**License** — The [Apache License, Version 2.0](LICENSE) applies to the source code, SQL files, example and documentation in this distribution to the extent of the rights the licensor is authorized to grant.

**Contents** — This source distribution includes the Python package, two SQL resources, a bilingual example and English documentation.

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

## Bilingual example V1.1 · Ejemplo bilingüe V1.1

### English (default)

Use a UTF-8 terminal at the root of a writable, extracted copy. Keep the directory structure intact. The reference environment is 64-bit Windows, CPython 3.11.9 and SQLite 3.45.1. Python must include the standard `sqlite3` module. No third-party packages are needed.

```console
python -I -S -B -X utf8 examples/muestrario.py
```

Use `--lang en` to select English explicitly. Only `en` and `es` are accepted. An unsupported language stops the example before it creates a workspace.

| Goal | Choose an action | Record decision | Authorize context |
|---|---|---|---|
| Leave the draft undecided | `skip` | — | — |
| Reject the draft | `reject` | `REGISTER` | — |
| Confirm only | `confirm` | `REGISTER` | `skip` |
| Prepare once and cancel the selection | `confirm` | `REGISTER` | `PREPARE` |

Enter one answer per prompt. A dash means there is no prompt. Check the full review document and its SHA-256 digest before typing `REGISTER`. Both uppercase words are case-sensitive. Any other answer at registration leaves the draft undecided. Only `PREPARE` at the separate authorization prompt creates a selection. The example shows the byte count and cancels the selection without printing or sending the block.

### Español

Abre una terminal UTF-8 en la raíz de una copia descomprimida con permiso de escritura. Conserva la estructura de carpetas. El entorno de referencia es Windows de 64 bits con CPython 3.11.9 y SQLite 3.45.1. Se necesita el módulo estándar `sqlite3`. No hace falta instalar paquetes externos.

```console
python -I -S -B -X utf8 examples/muestrario.py --lang es
```

Sin `--lang` se usa el inglés. También se admite `--lang en`. Los demás idiomas se rechazan antes de crear el espacio de trabajo.

| Objetivo | Elegir acción | Registrar decisión | Autorizar contexto |
|---|---|---|---|
| Dejar el borrador sin decisión | `omitir` | — | — |
| Rechazar el borrador | `rechazar` | `REGISTRAR` | — |
| Solo confirmar | `confirmar` | `REGISTRAR` | `omitir` |
| Preparar una vez y cancelar la selección | `confirmar` | `REGISTRAR` | `PREPARAR` |

Escribe una respuesta por pregunta. El guion indica que ese paso se omite. Revisa el documento completo y su huella SHA-256 antes de escribir `REGISTRAR`. Escribe las dos palabras de autorización exactamente en mayúsculas. Cualquier otra respuesta al registrar deja el borrador sin decisión. Solo `PREPARAR` en la pregunta posterior crea una selección. El ejemplo muestra el número de bytes y cancela la selección sin imprimir ni enviar el bloque.

### Data and privacy · Datos y privacidad

The prompts and fictional data use the selected language. The review document stays in its original serialized form, including technical keys and decision codes. Use fictional inputs only. The example attempts to remove its temporary directory on exit. An interruption may leave a database behind. Cleanup is not secure erasure.

Las preguntas y los datos ficticios usan el idioma elegido. El documento de revisión conserva su representación exacta, incluidas las claves técnicas y los códigos de decisión. Usa solo datos ficticios. El ejemplo intenta retirar su carpeta temporal al salir. Una interrupción puede dejar una base de datos. La limpieza no garantiza un borrado seguro.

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
- **Evidence.** The frozen core passed 78 synthetic cases in the reference environment. Four separate flows covered the earlier Spanish example. The bilingual example V1.1 has its own evaluation, independent of the 78 core cases. The historical results do not establish production readiness, independent human usability or portability to other platforms.

For the role of human direction and AI assistance, see the [attribution note](docs/ATTRIBUTION.md).
