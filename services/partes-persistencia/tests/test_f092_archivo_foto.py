# tests/test_f092_archivo_foto.py
"""F-092 · R18, R19: el nombre y el Content-Type con que sv3 archiva en SharePoint.

Un nombre acabado en `.jpg`, `.jpeg`, `.png` o `.webp` (sin distinguir
mayusculas) conserva su extension, sin `.pdf`, y sube con el Content-Type de
su imagen (R18). Cualquier otro, como siempre: acabado en `.pdf` y con
`application/pdf` (R19).

Sin red: el cliente HTTP de Graph va sobre un `MockTransport` que apunta cada
peticion; el token es uno en crudo (no se pide a Entra).
"""
from __future__ import annotations

import httpx
import pytest

from infrastructure.storage.sharepoint_parte_storage import SharePointParteStorage
from tests.dobles import transporte_json

SHA = "0123456789abcdef"
CASOS = [
    # (nombre recibido, nombre archivado, Content-Type)
    ("foto.jpg", "foto.jpg", "image/jpeg"),
    ("foto.JPEG", "foto.JPEG", "image/jpeg"),
    ("foto.jpeg", "foto.jpeg", "image/jpeg"),
    ("foto.png", "foto.png", "image/png"),
    ("FOTO.PNG", "FOTO.PNG", "image/png"),
    ("foto.webp", "foto.webp", "image/webp"),
    ("obra/0404:foto.png", "obra_0404_foto.png", "image/png"),
    ("parte.pdf", "parte.pdf", "application/pdf"),
    ("PARTE.PDF", "PARTE.PDF", "application/pdf"),
    ("parte", "parte.pdf", "application/pdf"),
    ("foto.gif", "foto.gif.pdf", "application/pdf"),
    ("foto.heic", "foto.heic.pdf", "application/pdf"),
    ("png", "png.pdf", "application/pdf"),
    ("", "parte.pdf", "application/pdf"),
]


@pytest.mark.parametrize("nombre, archivado, _tipo", CASOS)
def test_f092_r18_r19_safe_filename(nombre, archivado, _tipo) -> None:
    assert SharePointParteStorage._safe_filename(nombre) == archivado


@pytest.mark.parametrize("nombre, archivado, tipo", CASOS)
def test_f092_r18_r19_content_type(nombre, archivado, tipo) -> None:
    assert SharePointParteStorage._content_type(archivado) == tipo


def _responder(request: httpx.Request) -> httpx.Response:
    if request.method == "GET" and request.url.path.endswith("/root"):
        return httpx.Response(200, json={"id": "raiz"})
    if request.method == "GET":
        return httpx.Response(200, json={"value": []})
    if request.method == "POST":
        return httpx.Response(201, json={"id": "carpeta"})
    return httpx.Response(201, json={"id": "item-1", "webUrl": "https://sp.invalid/x"})


_LLAMADAS: list[httpx.Request] = []
_ALMACEN: list[SharePointParteStorage] = []


def _almacen() -> SharePointParteStorage:
    """Un solo almacen por modulo (crear los clientes HTTP cuesta ~1 s)."""
    if not _ALMACEN:
        s = SharePointParteStorage(
            graph_key="token-en-crudo-de-prueba", timeout_s=5, mode="drive_id",
            drive_id="drive-falso", folder_url=None, hostname=None,
            site_path=None, drive_name="Documentos", folder_root="partes",
            create_link=False, link_type="view", link_scope="organization")
        s._client = httpx.Client(transport=transporte_json(
            _responder, registro_llamadas=_LLAMADAS))
        _ALMACEN.append(s)
    return _ALMACEN[0]


@pytest.mark.parametrize("nombre, archivado, tipo", CASOS)
def test_f092_r18_r19_subida_con_su_nombre_y_su_tipo(nombre, archivado, tipo) -> None:
    _LLAMADAS.clear()
    stored = _almacen().upload_parte_pdf(
        filename=nombre, file_bytes=b"bytes de prueba", source_sha256=SHA)
    [put] = [r for r in _LLAMADAS if r.method == "PUT"]
    assert put.url.path.endswith(f"/items/carpeta:/{SHA[:8]}_{archivado}:/content")
    assert put.headers["Content-Type"] == tipo
    assert put.content == b"bytes de prueba"
    assert stored.relative_path.endswith(f"/{SHA[:8]}_{archivado}")
    assert stored.item_id == "item-1"
