# tests/test_f088_conflicto_real_js.py
"""F-088 · R22 con la forma REAL del conflicto que manda sv5.

`Conflicto.nueva_can` y `nueva_tot` son `@property`: `asdict` (lo que
sv5 serializa en el preflight y en `pendientes_confirmacion`) NO las
lleva. El conflicto se genera aqui desde el modelo de sv5 (subproceso
con `cwd` en sv5, como los contratos de F-046 y F-056) y se pinta con el
`conflictosHtml` de `app.js` de sv4 bajo `node`: la suma «Si añades» y el
«nueva: X h · Y €» tienen que salir de `nuevas[]`. Datos SINTETICOS, sin
red ni BBDD.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from harness.tiempos import escalar_timeout

RAIZ = Path(__file__).resolve().parents[1]
SV5 = RAIZ / "services" / "partes-transfer"
APP_JS = RAIZ / "services" / "partes-front" / "static" / "app.js"
NODE = shutil.which("node")

_SV5_CONFLICTO = """
import json
from dataclasses import asdict
from domain.models.registro_models import Conflicto, LineaSigrid

c = Conflicto(clave="501|20261015|1", recurso_ide=501, nombre="Persona Uno",
              fecha_int=20261015, ano=2026, mes=10, parte_cod="PT26/00314",
              horide=1, hora_codigo="HL01",
              lineas=[LineaSigrid(ide=9001, reside=501, fecha_int=20261015,
                                  horide=1, hora_codigo="HL01", can=6.0,
                                  tot=90.0, synckey=None)])
# Como `RegistroPipeline._conflictos` rellena `nuevas`.
for rid, can, tot in ((11, 5.0, 75.0), (12, 3.0, 45.0)):
    c.registros.append(rid)
    c.nuevas.append({"registro_id": rid, "can": can, "tot": tot,
                     "hora_codigo": "HL01", "partida_cod": None})
print(json.dumps(asdict(c)))
"""

#: Lo que `conflictosHtml` necesita de `app.js` (funciones y constante).
_FUNCIONES = ("esc", "fechaLegible", "num", "claveConGrupo",
              "conflictosHtml")


def _conflicto_sv5() -> dict:
    salida = subprocess.run([sys.executable, "-c", _SV5_CONFLICTO],
                            cwd=SV5, capture_output=True, text=True,
                            encoding="utf-8", timeout=escalar_timeout(60), check=True)
    return json.loads(salida.stdout)


def _fuente_js() -> str:
    js = APP_JS.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.search(r"\n  var SEPARADOR_CLAVE = .*?;\n", js)
    assert m, "app.js no define SEPARADOR_CLAVE"
    fuente = m.group(0)
    for nombre in _FUNCIONES:
        f = re.search(r"\n  function " + nombre + r"\(.*?\n  \}\n", js,
                      re.DOTALL)
        assert f, f"app.js no define {nombre}"
        fuente += f.group(0)
    return fuente


def _pintar(conflicto: dict) -> str:
    programa = (_fuente_js() + "\nprocess.stdout.write(JSON.stringify("
                "conflictosHtml(" + json.dumps([conflicto])
                + ", \"obr-10\")));\n")
    salida = subprocess.run([NODE, "-e", programa], capture_output=True,
                            text=True, encoding="utf-8", timeout=escalar_timeout(30),
                            check=True)
    return json.loads(salida.stdout)


def test_f088_r22_asdict_de_conflicto_no_lleva_nueva_can() -> None:
    """La premisa: el campo calculado no viaja; lo que viaja es `nuevas`."""
    c = _conflicto_sv5()
    assert "nueva_can" not in c and "nueva_tot" not in c
    assert [n["can"] for n in c["nuevas"]] == [5.0, 3.0]


@pytest.mark.skipif(NODE is None, reason="node no instalado")
def test_f088_r22_suma_y_nueva_con_el_conflicto_real_de_sv5() -> None:
    html = _pintar(_conflicto_sv5())
    # 6 h en Sigrid + 5 + 3 de las nuevas.
    assert ("Si añades: quedarán <strong>14 h</strong> de HL01 ese día en "
            "Sigrid") in html
    # F-053: el «nueva:» de la linea que se pisa (estaba vacio).
    assert "<span class='ap-new'>nueva: 8 h · 120 €</span>" in html
    assert "nueva:  h" not in html
