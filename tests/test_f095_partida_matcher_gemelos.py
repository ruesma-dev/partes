# tests/test_f095_partida_matcher_gemelos.py
"""Guardián del gemelo `partida_matcher.py` (F-095, D2).

El casado de una línea con su partida vive DUPLICADO en sv3 (la ingesta y
la conciliación) y en sv4 (el alta manual de líneas, `POST
/api/partes/nuevo`), en la lista cerrada de `CLAUDE.md` desde F-095. Si
divergieran, una línea «OFIC.1ª GRUISTA» creada a mano en el portal nacería
en OFICIAL y la ingesta la casaría con GRUISTA (o al revés).

La regla es la más estricta posible: las dos copias son **byte a byte
idénticas** (sin contar el final de línea, que git puede convertir). Y, como
cinturón, el empate de F-095 da lo mismo cargando cada copia.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[1]
RELATIVA = "application/services/partida_matcher.py"
SERVICIOS = ("partes-persistencia", "partes-front")
RUTAS = {s: RAIZ / "services" / s / RELATIVA for s in SERVICIOS}


def _bytes(ruta: Path) -> bytes:
    """Contenido sin la conversión de fin de línea de git."""
    return ruta.read_bytes().replace(b"\r\n", b"\n")


def test_f095_r3_las_dos_copias_existen() -> None:
    for servicio, ruta in RUTAS.items():
        assert ruta.is_file(), f"falta la copia de {servicio}: {ruta}"


def test_f095_r3_las_dos_copias_son_byte_identicas() -> None:
    sv3, sv4 = (_bytes(RUTAS[s]) for s in SERVICIOS)
    assert sv3 == sv4, (
        "partida_matcher.py de sv3 y sv4 han divergido: quien toque una "
        "copia cambia las dos en la misma feature (CLAUDE.md, F-095 D2)")


def _cargar(servicio: str) -> ModuleType:
    """Carga la copia de un servicio con SU `application.services`."""
    raiz_servicio = str(RAIZ / "services" / servicio)
    previos = {k: v for k, v in sys.modules.items()
               if k == "application" or k.startswith("application.")}
    for k in previos:
        del sys.modules[k]
    sys.path.insert(0, raiz_servicio)
    try:
        nombre = f"_f095_partida_matcher_{servicio.replace('-', '_')}"
        spec = importlib.util.spec_from_file_location(nombre, RUTAS[servicio])
        assert spec is not None and spec.loader is not None
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[nombre] = modulo
        spec.loader.exec_module(modulo)
        catalogo = importlib.import_module(
            "application.services.partida_catalog")
        modulo._PartidaNodo = catalogo.PartidaNodo
        return modulo
    finally:
        sys.path.remove(raiz_servicio)
        for k in [k for k in sys.modules
                  if k == "application" or k.startswith("application.")]:
            del sys.modules[k]
        sys.modules.update(previos)


@pytest.mark.parametrize("servicio", SERVICIOS)
@pytest.mark.parametrize("cod_oficial, cod_gruista", [
    ("CI.1.9", "CI.1.10"), ("CI.01.09", "CI.01.10"),
])
def test_f095_r3_las_dos_copias_desempatan_igual(
    servicio: str, cod_oficial: str, cod_gruista: str,
) -> None:
    mod = _cargar(servicio)
    nodo = mod._PartidaNodo
    hojas = sorted([
        nodo(ide=9, padide=None, cod=cod_oficial, res="OFICIAL", tex=None,
             categoria="CI", es_hoja=True),
        nodo(ide=10, padide=None, cod=cod_gruista, res="GRUISTA", tex=None,
             categoria="CI", es_hoja=True),
    ], key=lambda n: n.cod)
    m = mod.match_partida("OFIC.1ª GRUISTA", None, hojas)
    assert m is not None and m.partida.ide == 10


def test_f095_r3_claude_md_lo_pone_en_la_lista_cerrada() -> None:
    texto = (RAIZ / "CLAUDE.md").read_text(encoding="utf-8")
    assert "desde F-095 (D2, decisión expresa del humano el 2026-12-14)" in texto
    assert f"`{RELATIVA}`" in texto
    assert "`tests/test_f095_partida_matcher_gemelos.py`" in texto
