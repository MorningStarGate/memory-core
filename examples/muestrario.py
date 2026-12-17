"""Demostración interactiva con datos ficticios. No utiliza servicios externos."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

import aurora_memory_core as mc


def revisar(espacio, borrador):
    print("Propuesta de recuerdo")
    print(borrador.text)
    for mensaje in mc.get_sources(espacio, borrador.revision_id):
        print(f"Fuente {mensaje.position} · {mensaje.content}")

    intencion = input("¿Qué decisión quieres revisar? [confirmar/rechazar/omitir] ").strip().casefold()
    decision = {"confirmar": "CONFIRM", "rechazar": "REJECT"}.get(intencion)
    if decision is None:
        return None

    operador = "operador-ficticio"
    documento = mc.present_review(espacio, borrador.revision_id, operador, decision)
    print("Presentación completa para revisión local")
    print(documento.document.decode("utf-8"))
    print(f"Huella SHA-256 · {documento.sha256}")
    if input("Escribe REGISTRAR para aceptar esta decisión exacta ").strip() != "REGISTRAR":
        return None
    return mc.submit_review(espacio, borrador.revision_id, documento, operador, decision)


def muestrario(espacio):
    conversacion = mc.create_conversation(espacio, "Catálogo de pigmentos de papel")
    inicial = mc.append_message(
        espacio, conversacion, "user", "La ficha de ocre Q7 quedó en la balda azul."
    )
    correccion = mc.append_message(
        espacio, conversacion, "user", "Corrección de inventario. La ficha Q7 está en la balda verde."
    )
    borrador = mc.create_memory(
        espacio, "La ficha de ocre Q7 se guarda en la balda verde.",
        [inicial.ref, correccion.ref],
    )
    revision = revisar(espacio, borrador)
    if revision is None:
        print("El borrador queda sin decisión durante esta sesión.")
        return
    if revision.state != "CONFIRMED" or not revision.eligible:
        print("La revisión no es elegible. No se prepara contexto.")
        return

    permiso = input("Escribe PREPARAR para autorizar solo esta revisión en esta sesión ")
    if permiso.strip() != "PREPARAR":
        print("No se creó una selección.")
        return

    seleccion = mc.create_selection(espacio, [revision.revision_id])
    try:
        bloque = mc.prepare_context(espacio, seleccion, max_memories=1, max_bytes=4096)
        print(f"Preparación local completada · {len(bloque)} bytes")
    finally:
        mc.cancel_selection(espacio, seleccion)
    print("Selección cancelada. El contenido del bloque no se imprime ni se envía.")


def main():
    with TemporaryDirectory(dir=RAIZ, prefix="muestrario_") as carpeta:
        espacio = mc.create_workspace(Path(carpeta) / "catalogo.sqlite")
        try:
            muestrario(espacio)
        finally:
            mc.close_workspace(espacio)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("Sesión interrumpida. No se repetirá la operación.")
    except mc.CoreError as error:
        print(f"Operación interrumpida · {error.code.value}", file=sys.stderr)
        raise SystemExit(1) from None
