# interface_adapters/resultado_json.py
"""Serializacion del ResultadoRegistro al JSON publico de sv5.

Fuente UNICA del contrato: lo usan el endpoint HTTP
`POST /api/registro/ejecutar` y el consumidor de `q-transfer`, que publica
exactamente el mismo JSON en `q-transfer-result`. Tenerlo en un solo sitio
es lo que impide que los dos canales se separen con el tiempo.
"""
from __future__ import annotations

from dataclasses import asdict

from domain.models.registro_models import ResultadoRegistro


def resultado_a_dict(r: ResultadoRegistro) -> dict:
    return {
        "ok": r.ok,
        "obra_destino": asdict(r.obra_destino),
        "forzada_pruebas": r.forzada_pruebas,
        "partes": [asdict(x) for x in r.partes],
        "escritas": r.escritas,
        "omitidas": r.omitidas,
        "ya_registradas": r.ya_registradas,
        "pisadas": r.pisadas,
        # F-088 (R13): claves anadidas; sus escritas llevan `junto_a` y
        # `motivo` dentro (solo esas).
        "anadidas": r.anadidas,
        # F-053 (DA7): pisadas puestas a 0 (antes `borradas`).
        "anuladas": r.anuladas,
        "pendientes_confirmacion": [asdict(c)
                                    for c in r.pendientes_confirmacion],
        # F-019 (R8): {registro_id, recurso_ide, codigo_mes} por linea.
        "dedicacion": r.dedicacion,
    }
