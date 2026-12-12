# tests/test_f092_documentacion.py
"""F-092 · R43: la documentacion de la entrada de partes robusta.

- `docs/ARCHITECTURE.md`: la semantica 25 (partida leida normalizada y
  fotos) y, en «Infra y despliegue», las alertas y el script de secretos.
- `infra/README_partes.md`: el script de secretos (`-Solo`, `-SoloValidar`,
  API REST y relectura), las alertas y el archivo de fotos.

`azure-apps/partes.md` va en un commit aparte de otro repositorio: no se
comprueba aqui.
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
REGLAS = ("partes-sv1-reinicios", "partes-sv1-ciclos-fallidos",
          "partes-sv3-sin-pdf")


def _texto(ruta: str) -> str:
    return (RAIZ / ruta).read_text(encoding="utf-8")


def _seccion(texto: str, inicio: re.Pattern[str]) -> str:
    m = inicio.search(texto)
    assert m, inicio.pattern
    fin = texto.find("\n## ", m.end())
    return texto[m.start(): fin if fin != -1 else len(texto)]


def test_f092_r43_arquitectura_semantica_25() -> None:
    seccion = _seccion(_texto("docs/ARCHITECTURE.md"), re.compile(
        r"^25\. \*\*Entrada de partes robusta \(F-092", re.MULTILINE))
    for palabra in ("forma_partida", "norm_cod", "literal", "forma",
                    "congelada", "C1.8", "`CI.08`, nunca", "mime_de_imagen",
                    "application/octet-stream", ".png", "Content-Type",
                    "partes-sv3-sin-pdf"):
        assert palabra in seccion, palabra
    # Enmienda del 2026-12-12: ya no hay paso `capitulo`.
    assert "`capitulo`" not in seccion


def test_f092_r43_arquitectura_infra_alertas_y_secretos() -> None:
    seccion = _seccion(_texto("docs/ARCHITECTURE.md"),
                       re.compile(r"^## Infra y despliegue", re.MULTILINE))
    for palabra in ("add_alertas_partes.ps1", "alertas_partes.json",
                    "ag-partes-avisos", "add_secrets_partes.ps1",
                    "-SoloValidar", "-Correos") + REGLAS:
        assert palabra in seccion, palabra


def test_f092_r43_readme_secretos() -> None:
    seccion = _seccion(_texto("infra/README_partes.md"),
                       re.compile(r"^## Secretos", re.MULTILINE))
    for palabra in ("-Solo", "-SoloValidar", "lib_secretos_partes.ps1",
                    "API REST", "relee", "valor anterior", "reiniciar"):
        assert palabra in seccion, palabra
    assert "az keyvault secret set" not in seccion


def test_f092_r43_readme_alertas() -> None:
    seccion = _seccion(_texto("infra/README_partes.md"),
                       re.compile(r"^## Avisos .*\(F-092\)", re.MULTILINE))
    for palabra in ("add_alertas_partes.ps1", "alertas_partes.json",
                    "-Aplicar", "-Quitar", "$ALERTA_CORREOS",
                    "00_vars_partes.local.ps1", "what-if") + REGLAS:
        assert palabra in seccion, palabra


def test_f092_r43_readme_fotos() -> None:
    texto = _texto("infra/README_partes.md")
    seccion = _seccion(texto, re.compile(r"^## Avisos .*\(F-092\)", re.MULTILINE))
    assert ".png" in seccion and "SharePoint" in seccion
