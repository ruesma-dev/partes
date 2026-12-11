# tests/test_f092_fotos_cadena.py
"""F-092 · R11, eslabon sv2: la foto llega al proveedor como imagen con su tipo.

Mismos casos que sv1 y sv3 (`tests/fixtures/f092_fotos.json` de la raiz):
el mensaje de `q-extraccion` que deja sv1, pasado al pipeline, tiene que
llegar al cliente del proveedor como `kind='image'` con el MIME de la
imagen, aunque el correo la declarase `application/octet-stream`.

Sin red ni IA: el cliente del proveedor es un doble que captura el adjunto.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from application.pipelines.extract_parte_pipeline import (
    ExtractPartePipeline,
    ExtractParteRequest,
)
from application.services.parte_extraction_service import (
    ParteExtractionService,
    ProviderClientSpec,
)
from application.services.schema_registry import SchemaRegistry
from domain.models.llm_attachment import LlmAttachment
from domain.ports.llm_client import LlmVisionClient
from infrastructure.prompts.yaml_prompt_repository import YamlPromptRepository

FIXTURE = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "f092_fotos.json"
CASOS = json.loads(FIXTURE.read_text(encoding="utf-8"))["casos"]
RUTA_PROMPTS = Path(__file__).resolve().parents[1] / "config" / "prompts.yaml"
BYTES = {"image/jpeg": b"\xff\xd8\xff\xe0 foto jpeg de prueba",
         "image/png": b"\x89PNG\r\n\x1a\n foto png de prueba"}


class ClienteFalso(LlmVisionClient):
    """Cliente del proveedor que solo apunta el adjunto recibido."""

    def __init__(self) -> None:
        self.adjuntos: list[LlmAttachment] = []

    def extract_document(self, *, model, instructions, user_text, attachment,
                         response_model):
        self.adjuntos.append(attachment)
        return response_model.model_validate(
            {"cabecera": {}, "firma": {"firmado": False}, "empleados": []})


def _pipeline() -> tuple[ExtractPartePipeline, ClienteFalso]:
    cliente = ClienteFalso()
    servicio = ParteExtractionService(
        providers=[ProviderClientSpec(
            provider="gemini", model_name="modelo-falso", client=cliente)],
        prompt_repo=YamlPromptRepository(str(RUTA_PROMPTS)),
        schema_registry=SchemaRegistry(),
    )
    return ExtractPartePipeline(
        extraction_service=servicio, max_file_mb=25, service_version="test",
        provider="gemini", prompt_key="parte_trabajo_es"), cliente


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["caso"])
def test_f092_r11_sv2_manda_la_foto_como_imagen_con_su_tipo(caso) -> None:
    pipeline, cliente = _pipeline()
    datos = BYTES[caso["proveedor"]["mime_type"]]
    envelope = pipeline.run(ExtractParteRequest(
        filename=caso["q_extraccion"]["filename"],
        mime_type=caso["q_extraccion"]["mime_type"], file_bytes=datos))

    [enviado] = cliente.adjuntos
    assert enviado.kind == caso["proveedor"]["kind"]
    assert enviado.mime_type == caso["proveedor"]["mime_type"]
    assert enviado.data == datos
    assert envelope["meta"]["source_mime_type"] == caso["proveedor"]["mime_type"]
    assert envelope["meta"]["source_filename"] == caso["q_extraccion"]["filename"]
