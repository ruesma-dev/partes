# tests/test_f092_fotos_cadena.py
"""F-092 · R11, eslabon sv3: la foto se archiva en SharePoint con su extension.

Mismos casos que sv1 y sv2 (`tests/fixtures/f092_fotos.json` de la raiz): el
`filename` del mensaje de `q-persistencia` (el mismo de `q-extraccion`) se
sube como `<sha8>_<nombre>` con el Content-Type de su imagen, sin `.pdf`.

Sin red: el cliente HTTP de Graph va sobre un `MockTransport` que apunta
cada peticion; el token es uno en crudo (no se pide a Entra).
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from infrastructure.storage.sharepoint_parte_storage import SharePointParteStorage
from tests.dobles import transporte_json

FIXTURE = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "f092_fotos.json"
CASOS = json.loads(FIXTURE.read_text(encoding="utf-8"))["casos"]
SHA = "abcdef0123456789"


def responder_graph(request: httpx.Request) -> httpx.Response:
    """Graph doblado: carpetas que no existen (se crean) y subida correcta."""
    if request.method == "GET" and request.url.path.endswith("/root"):
        return httpx.Response(200, json={"id": "raiz"})
    if request.method == "GET":
        return httpx.Response(200, json={"value": []})
    if request.method == "POST":
        return httpx.Response(201, json={"id": "carpeta"})
    return httpx.Response(201, json={"id": "item-1", "webUrl": "https://sp.invalid/x"})


_LLAMADAS: list[httpx.Request] = []
_ALMACEN: list[SharePointParteStorage] = []


def almacen() -> SharePointParteStorage:
    """Un solo almacen por modulo (crear los clientes HTTP cuesta ~1 s)."""
    if not _ALMACEN:
        s = SharePointParteStorage(
            graph_key="token-en-crudo-de-prueba", timeout_s=5, mode="drive_id",
            drive_id="drive-falso", folder_url=None, hostname=None,
            site_path=None, drive_name="Documentos", folder_root="partes",
            create_link=False, link_type="view", link_scope="organization")
        s._client = httpx.Client(transport=transporte_json(
            responder_graph, registro_llamadas=_LLAMADAS))
        _ALMACEN.append(s)
    return _ALMACEN[0]


def subir(nombre: str) -> tuple[str, str]:
    """(nombre final subido, Content-Type) de la subida de `nombre`."""
    _LLAMADAS.clear()
    stored = almacen().upload_parte_pdf(
        filename=nombre, file_bytes=b"bytes de prueba", source_sha256=SHA)
    [put] = [r for r in _LLAMADAS if r.method == "PUT"]
    final = put.url.path.split(":/")[1]
    assert stored.relative_path.endswith("/" + final)
    return final, put.headers["Content-Type"]


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["caso"])
def test_f092_r11_sv3_archiva_la_foto_con_su_extension(caso) -> None:
    final, tipo = subir(caso["q_extraccion"]["filename"])
    assert final == f"{SHA[:8]}_{caso['archivo']['nombre']}"
    assert tipo == caso["archivo"]["content_type"]
