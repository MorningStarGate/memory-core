"""Bilingual catalog example V1.1 for Memory Core 0.1.4, using fictional data."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import aurora_memory_core as mc


TEXT = {
    "en": {
        "title": "Paper pigment catalog",
        "first": "The Q7 ochre swatch was on the blue shelf.",
        "correction": "Inventory correction. The Q7 swatch is on the green shelf.",
        "draft": "The Q7 ochre swatch is stored on the green shelf.",
        "operator": "fictional-operator",
        "proposal": "Proposed memory",
        "source": "Source",
        "confirm": "confirm",
        "reject": "reject",
        "skip": "skip",
        "intent": "Which decision would you like to review?",
        "document": "Full document for local review",
        "hash": "SHA-256 digest",
        "register": "REGISTER",
        "record_prompt": "Type {register} to record this exact decision",
        "undecided": "The draft remains undecided for this session.",
        "rejected": "Revision rejected. No context was prepared.",
        "ineligible": "The revision is not eligible. No context was prepared.",
        "prepare": "PREPARE",
        "context_prompt": "Revision confirmed. Type {prepare} to authorize only this revision for this session",
        "unselected": "No selection was created.",
        "prepared": "Local preparation complete · {size} bytes",
        "cancelled": "Selection cancelled. The context block was neither printed nor sent.",
        "interrupted": "Session interrupted. The operation will not be repeated.",
        "error": "Operation stopped",
    },
    "es": {
        "title": "Catálogo de pigmentos de papel",
        "first": "La ficha de ocre Q7 quedó en la balda azul.",
        "correction": "Corrección de inventario. La ficha Q7 está en la balda verde.",
        "draft": "La ficha de ocre Q7 se guarda en la balda verde.",
        "operator": "operador-ficticio",
        "proposal": "Propuesta de recuerdo",
        "source": "Fuente",
        "confirm": "confirmar",
        "reject": "rechazar",
        "skip": "omitir",
        "intent": "¿Qué decisión quieres revisar?",
        "document": "Presentación completa para revisión local",
        "hash": "Huella SHA-256",
        "register": "REGISTRAR",
        "record_prompt": "Escribe {register} para registrar esta decisión exacta",
        "undecided": "El borrador queda sin decisión durante esta sesión.",
        "rejected": "Revisión rechazada. No se preparó contexto.",
        "ineligible": "La revisión no es elegible. No se preparó contexto.",
        "prepare": "PREPARAR",
        "context_prompt": "Revisión confirmada. Escribe {prepare} para autorizar solo esta revisión en esta sesión",
        "unselected": "No se creó una selección.",
        "prepared": "Preparación local completada · {size} bytes",
        "cancelled": "Selección cancelada. El contenido del bloque no se imprime ni se envía.",
        "interrupted": "Sesión interrumpida. No se repetirá la operación.",
        "error": "Operación interrumpida",
    },
}


def language():
    parser = argparse.ArgumentParser(
        description="Review a fictional memory. / Revisa un recuerdo ficticio.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--lang", choices=tuple(TEXT), default="en",
        help="English (default) or Spanish. / Inglés (por defecto) o español.",
    )
    return parser.parse_args().lang


def review(workspace, draft, ui):
    print(ui["proposal"])
    print(draft.text)
    for message in mc.get_sources(workspace, draft.revision_id):
        print(f"{ui['source']} {message.position} · {message.content}")

    options = "/".join(ui[key] for key in ("confirm", "reject", "skip"))
    intent = input(f"{ui['intent']} [{options}] ").strip().casefold()
    decision = {ui["confirm"]: "CONFIRM", ui["reject"]: "REJECT"}.get(intent)
    if decision is None:
        return None

    operator = ui["operator"]
    presentation = mc.present_review(workspace, draft.revision_id, operator, decision)
    print(ui["document"])
    # Keep the exact MC-REVIEW-1 bytes behind the displayed digest.
    print(presentation.document.decode("utf-8"))
    print(f"{ui['hash']} · {presentation.sha256}")
    if input(ui["record_prompt"].format(**ui) + " ").strip() != ui["register"]:
        return None
    return mc.submit_review(workspace, draft.revision_id, presentation, operator, decision)


def catalog(workspace, ui):
    conversation = mc.create_conversation(workspace, ui["title"])
    first = mc.append_message(workspace, conversation, "user", ui["first"])
    correction = mc.append_message(workspace, conversation, "user", ui["correction"])
    draft = mc.create_memory(workspace, ui["draft"], [first.ref, correction.ref])
    revision = review(workspace, draft, ui)
    if revision is None:
        print(ui["undecided"])
        return
    if revision.state == "REJECTED":
        print(ui["rejected"])
        return
    if revision.state != "CONFIRMED" or not revision.eligible:
        print(ui["ineligible"])
        return

    if input(ui["context_prompt"].format(**ui) + " ").strip() != ui["prepare"]:
        print(ui["unselected"])
        return

    selection = mc.create_selection(workspace, [revision.revision_id])
    try:
        block = mc.prepare_context(workspace, selection, max_memories=1, max_bytes=4096)
        print(ui["prepared"].format(size=len(block)))
    finally:
        mc.cancel_selection(workspace, selection)
    print(ui["cancelled"])


def main():
    ui = TEXT[language()]
    try:
        with TemporaryDirectory(dir=ROOT, prefix="muestrario_") as folder:
            workspace = mc.create_workspace(Path(folder) / "catalogo.sqlite")
            try:
                catalog(workspace, ui)
            finally:
                mc.close_workspace(workspace)
    except (EOFError, KeyboardInterrupt):
        print(ui["interrupted"])
    except mc.CoreError as error:
        print(f"{ui['error']} · {error.code.value}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
