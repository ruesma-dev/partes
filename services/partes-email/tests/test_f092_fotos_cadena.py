# tests/test_f092_fotos_cadena.py
"""F-092 · R11, eslabon sv1: una foto entra como un PDF.

Lee la fixture comun de la raiz (`tests/fixtures/f092_fotos.json`), la misma
que usan los tests de la cadena de sv2 y sv3. sv1 no cambia en F-092: este
test fija lo que ya hace (admite `.jpeg`, `.jpg` y `.png` declaren el tipo
que declaren, no las trocea y reenvia el tipo que declara Graph), que es lo
que sv2 recibe en `q-extraccion`.

Sin red: buzon y sumidero dobles (`dobles.py`), troceador real.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from dobles import (
    CARPETA_PROCESADOS,
    BuzonFalso,
    SumideroFalso,
    adjunto,
    construir_pipeline,
    ejecutar,
    mensaje,
)

FIXTURE = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "f092_fotos.json"
CASOS = json.loads(FIXTURE.read_text(encoding="utf-8"))["casos"]
BYTES = {"image/jpeg": b"\xff\xd8\xff\xe0 foto jpeg de prueba",
         "image/png": b"\x89PNG\r\n\x1a\n foto png de prueba"}


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["caso"])
def test_f092_r11_sv1_admite_y_encola_la_foto(caso) -> None:
    buzon, sumidero = BuzonFalso(), SumideroFalso()
    graph = caso["adjunto_graph"]
    datos = BYTES[caso["proveedor"]["mime_type"]]
    buzon.anadir_mensaje(mensaje("msg-1"), [(
        adjunto("att-1", name=graph["name"], content_type=graph["contentType"],
                size=len(datos)), datos)])

    ejecutar(construir_pipeline(buzon, sumidero))

    assert buzon.destino("msg-1") == CARPETA_PROCESADOS
    [encolado] = sumidero.encolados
    assert encolado.filename == caso["q_extraccion"]["filename"]
    assert encolado.mime_type == caso["q_extraccion"]["mime_type"]
    assert encolado.file_bytes == datos
    assert encolado.context["document"]["was_split"] is False


def test_f092_r11_la_fixture_cubre_jpeg_jpg_y_png_con_los_dos_tipos() -> None:
    vistos = {(c["adjunto_graph"]["name"].rsplit(".", 1)[1],
               c["adjunto_graph"]["contentType"] == "application/octet-stream")
              for c in CASOS}
    assert vistos == {(e, o) for e in ("jpeg", "jpg", "png") for o in (False, True)}
