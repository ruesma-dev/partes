# tests/test_f092_mime_imagen.py
"""F-092 · R12–R17: el MIME de la imagen que sv2 manda al proveedor.

`mime_de_imagen(declarado, filename)`: el declarado (en minusculas) si es una
imagen admitida; si no, el de la extension (sin distinguir mayusculas); si
tampoco, `image/jpeg`. Nunca otro (R15). Un PDF sigue yendo como PDF aunque
llegue como `application/octet-stream` (R16), y `meta.source_mime_type` del
sobre lleva el MIME enviado sin cambiar el mensaje de `q-persistencia` (R17).

Sin red ni IA: el cliente del proveedor es un doble.
"""
from __future__ import annotations

import inspect
import itertools
import re
from pathlib import Path

import pytest
from application.pipelines import extract_parte_pipeline as modulo
from application.pipelines.extract_parte_pipeline import (
    ExtractPartePipeline,
    ExtractParteRequest,
    mime_de_imagen,
)
from application.services.parte_extraction_service import (
    ParteExtractionService,
    ProviderClientSpec,
)
from application.services.schema_registry import SchemaRegistry
from domain.models.llm_attachment import LlmAttachment
from domain.ports.llm_client import LlmVisionClient
from infrastructure.prompts.yaml_prompt_repository import YamlPromptRepository

RAIZ_SERVICIO = Path(__file__).resolve().parents[1]
RUTA_PROMPTS = RAIZ_SERVICIO / "config" / "prompts.yaml"
ADMITIDAS = {"image/jpeg", "image/png", "image/webp"}


# --------------------------------------------------------- R12–R14 -------

@pytest.mark.parametrize("declarado, nombre, esperado", [
    # R12: el declarado manda si es una imagen admitida.
    ("image/jpeg", "foto.jpg", "image/jpeg"),
    ("image/png", "foto.jpg", "image/png"),
    ("image/webp", "foto", "image/webp"),
    ("IMAGE/PNG", "foto", "image/png"),
    (" image/png ", "foto", "image/png"),
    # R13: si no, la extension, sin distinguir mayusculas.
    ("application/octet-stream", "foto.jpg", "image/jpeg"),
    ("application/octet-stream", "foto.jpeg", "image/jpeg"),
    ("application/octet-stream", "foto.JPEG", "image/jpeg"),
    ("application/octet-stream", "foto.png", "image/png"),
    ("application/octet-stream", "FOTO.PNG", "image/png"),
    ("application/octet-stream", "foto.webp", "image/webp"),
    ("image/jpg", "foto.png", "image/png"),
    ("image/jpg", "foto.jpg", "image/jpeg"),
    ("", "foto.png", "image/png"),
    ("text/plain", "foto.webp", "image/webp"),
    ("application/octet-stream", "parte.semana.png", "image/png"),
    # R14: ni declarado ni extension -> image/jpeg, como hoy.
    ("image/jpg", "foto", "image/jpeg"),
    ("application/octet-stream", "foto", "image/jpeg"),
    ("", "", "image/jpeg"),
    ("application/octet-stream", "foto.heic", "image/jpeg"),
    ("image/gif", "foto.gif", "image/jpeg"),
    ("application/octet-stream", "png", "image/jpeg"),
])
def test_f092_r12_r13_r14_mime_de_imagen(declarado, nombre, esperado) -> None:
    assert mime_de_imagen(declarado, nombre) == esperado


def test_f092_r14_declarado_none_es_como_vacio() -> None:
    assert mime_de_imagen(None, "foto.png") == "image/png"   # type: ignore[arg-type]
    assert mime_de_imagen(None, None) == "image/jpeg"        # type: ignore[arg-type]


_DECLARADOS = ["", "image/jpeg", "image/JPG", "image/png", "image/webp",
               "image/gif", "image/heic", "application/octet-stream",
               "application/pdf", "text/plain", "IMAGE/WEBP"]
_NOMBRES = ["", "foto", "foto.jpg", "foto.JPEG", "foto.png", "foto.webp",
            "foto.gif", "foto.heic", "foto.bmp", "foto.", ".png"]


def test_f092_r15_nunca_otro_mime() -> None:
    for declarado, nombre in itertools.product(_DECLARADOS, _NOMBRES):
        assert mime_de_imagen(declarado, nombre) in ADMITIDAS, (declarado, nombre)


def test_f092_r13_sin_mimetypes() -> None:
    """La tabla de `mimetypes` depende del sistema: se usa una propia."""
    fuente = inspect.getsource(modulo)
    assert not re.search(r"^\s*import mimetypes\b", fuente, re.MULTILINE)
    assert "mimetypes." not in fuente


# ------------------------------------------------- _build_attachment ------

@pytest.mark.parametrize("nombre, declarado", [
    ("foto.jpg", "application/octet-stream"),
    ("foto.JPEG", "application/octet-stream"),
    ("foto.jpg", "image/jpg"),
])
def test_f092_r13_adjunto_de_imagen_con_tipo_de_extension(nombre, declarado) -> None:
    a = ExtractPartePipeline._build_attachment(nombre, declarado, b"x")
    assert (a.kind, a.mime_type, a.filename) == ("image", "image/jpeg", nombre)


def test_f092_r12_adjunto_de_imagen_con_el_tipo_declarado() -> None:
    a = ExtractPartePipeline._build_attachment("foto.jpg", "image/png", b"x")
    assert (a.kind, a.mime_type) == ("image", "image/png")


@pytest.mark.parametrize("nombre, declarado", [
    ("parte.pdf", "application/octet-stream"),
    ("PARTE.PDF", "application/octet-stream"),
    ("parte.pdf", ""),
    ("parte", "application/pdf"),
    ("parte.jpg", "application/pdf"),
])
def test_f092_r16_un_pdf_sigue_siendo_pdf(nombre, declarado) -> None:
    a = ExtractPartePipeline._build_attachment(nombre, declarado, b"%PDF")
    assert (a.kind, a.mime_type) == ("pdf", "application/pdf")


def test_f092_r16_sin_nombre_usa_document_bin() -> None:
    a = ExtractPartePipeline._build_attachment("", "", b"x")
    assert (a.kind, a.mime_type, a.filename) == ("image", "image/jpeg",
                                                 "document.bin")


# -------------------------------------------------------------- R17 -------

class ClienteFalso(LlmVisionClient):
    def __init__(self) -> None:
        self.adjuntos: list[LlmAttachment] = []

    def extract_document(self, *, model, instructions, user_text, attachment,
                         response_model):
        self.adjuntos.append(attachment)
        return response_model.model_validate(
            {"cabecera": {}, "firma": {"firmado": False}, "empleados": []})


def test_f092_r17_el_sobre_lleva_el_mime_enviado() -> None:
    cliente = ClienteFalso()
    servicio = ParteExtractionService(
        providers=[ProviderClientSpec(provider="gemini",
                                      model_name="modelo-falso", client=cliente)],
        prompt_repo=YamlPromptRepository(str(RUTA_PROMPTS)),
        schema_registry=SchemaRegistry())
    pipeline = ExtractPartePipeline(
        extraction_service=servicio, max_file_mb=25, service_version="test",
        provider="gemini", prompt_key="parte_trabajo_es")
    sobre = pipeline.run(ExtractParteRequest(
        filename="foto.png", mime_type="application/octet-stream",
        file_bytes=b"\x89PNG foto"))
    assert cliente.adjuntos[0].mime_type == "image/png"
    assert sobre["meta"]["source_mime_type"] == "image/png"
    assert sobre["meta"]["adjunto_ia"]["mime_type"] == "image/png"


def test_f092_r17_el_mensaje_de_q_persistencia_no_cambia() -> None:
    """El worker reenvia el `filename`, el `mime_type` y el `context` que
    recibio de `q-extraccion`, no los del sobre."""
    fuente = (RAIZ_SERVICIO / "main_worker.py").read_text(encoding="utf-8")
    assert re.search(
        r'cola\.enviar\(COLA_SALIDA, \{\s*"document_id": document_id, '
        r'"filename": filename,\s*"mime_type": mime, "context": '
        r'payload\.get\("context", \{\}\),\s*\}\)', fuente)
    assert 'mime = payload.get("mime_type", "application/pdf")' in fuente
