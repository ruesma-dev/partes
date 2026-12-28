# infrastructure/persistencia/recalculo_publisher.py
"""Peticion de recalculo de extras a sv3 por `q-persistencia` (F-042).

El reparto ordinaria/extra lo calcula SOLO sv3 (`conciliar_todos`), y
solo cuando le llega un mensaje por `q-persistencia`. Cambiar la fecha de
un parte en el portal dejaba el reparto del dia viejo hasta la siguiente
ingesta, y en esa ventana alguien podia aprobarlo y congelarlo. sv4 no
recalcula nada: solo PIDE la pasada de siempre.

Mensaje (`mensaje_recalculo`):

    {"tipo": "recalcular", "motivo": "cambio_fecha" | "deshacer_cambio_fecha",
     "document_id": "<uuid>", "solicitado_por": "<actor o null>",
     "solicitado_at_utc": "<ISO 8601 UTC>"}

El mensaje de sv2 por la misma cola no lleva `tipo`: ese es el
discriminante. Contrato de transporte, no logica: su gemelo en sv3 es
`interface_adapters/workers/mensajes.py` y los ata el test de la raiz
`tests/test_f042_contrato_recalculo.py`, que carga este modulo por ruta.
Por eso **solo importa la biblioteca estandar**.

Publicar es best-effort para el portal: la fecha ya esta guardada cuando
se pide el recalculo, y un fallo de la cola no puede deshacerla. Por eso
`pedir_recalculo` nunca lanza y devuelve el estado que pinta la pantalla.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

logger = logging.getLogger(__name__)

#: Valor de `tipo` que sv3 reconoce como recalculo.
TIPO_RECALCULAR = "recalcular"

#: Motivos (solo traza: sv3 hace la misma pasada para los dos).
MOTIVO_CAMBIO_FECHA = "cambio_fecha"
MOTIVO_DESHACER_FECHA = "deshacer_cambio_fecha"
#: F-046 (R33, R35): tras «Aplicar» o «Mantener lo registrado» un reparto.
MOTIVO_REAJUSTE = "reajuste_reparto"
#: F-049 (R23, R27): tras guardar (o deshacer) una celda de la matriz.
MOTIVO_EDICION_CELDA = "edicion_celda"
MOTIVO_DESHACER_CELDA = "deshacer_edicion_celda"
#: F-052 (R23, DA15): tras «Traer de Sigrid» horas a lineas congeladas.
MOTIVO_SINCRONIZAR = "sincronizar"
#: F-068 (R1, R17, R19): tras casar en Conciliar, reasignar el trabajador
#: o deshacer cualquiera de los dos.
MOTIVO_CASADO_CONCILIACION = "casado_conciliacion"
MOTIVO_REASIGNACION = "reasignacion_trabajador"
MOTIVO_DESHACER_TRABAJADOR = "deshacer_trabajador"
#: F-084 (R18, R23): tras recuperar un parte sustituido o deshacerlo.
MOTIVO_RECUPERAR_PARTE = "recuperar_parte"
MOTIVO_DESHACER_RECUPERAR = "deshacer_recuperar_parte"
#: F-085 (R11): tras un cambio de clase por el codigo de hora (una linea
#: que pasa a incidencia o vuelve a horas) o al deshacerlo.
MOTIVO_CODIGO_INCIDENCIA = "codigo_incidencia"
MOTIVO_DESHACER_CODIGO_INCIDENCIA = "deshacer_codigo_incidencia"
#: F-089 (R16, R17, R24, R29): rutas que antes no pedian recalculo (para
#: que sv3 junte lo guardado) y deshacer que restaura lineas o separa
#: juntas. Ninguno junta «todo lo activo» (R28): sv3 junta solo en el
#: parte del mensaje y en los de su pedido.
MOTIVO_CAMBIO_PARTIDA = "cambio_partida"
MOTIVO_CAMBIO_CODIGO_HORA = "cambio_codigo_hora"
MOTIVO_EDICION_LINEA = "edicion_linea"
MOTIVO_CAMBIO_OBRA = "cambio_obra"
MOTIVO_ALTA_MANUAL = "alta_manual"
MOTIVO_NUEVA_EXTRA = "nueva_extra"
MOTIVO_RESTAURAR_PAPELERA = "restaurar_papelera"
MOTIVO_DESHACER_EDICION = "deshacer_edicion"
MOTIVO_DESHACER_JUNTA = "deshacer_junta"
#: F-096 (R10): sacar una linea del grupo anulo su reparto pendiente; el
#: recalculo deja que sv3 proponga otro si procede. Solo de traza.
MOTIVO_ANULA_REPARTO = "anula_reparto"

#: Estado del recalculo en la respuesta del portal (`recalculo`).
ESTADO_PEDIDO = "pedido"
ESTADO_FALLO = "fallo"
ESTADO_SIN_COLA = "sin_cola"

#: Del peor al mejor: con varios recalculos, la pantalla avisa del peor.
_GRAVEDAD = (ESTADO_FALLO, ESTADO_SIN_COLA, ESTADO_PEDIDO)


def _ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def mensaje_recalculo(*, document_id: str, motivo: str,
                      solicitado_por: str | None,
                      ahora: datetime) -> dict:
    """El mensaje del contrato (funcion pura)."""
    return {
        "tipo": TIPO_RECALCULAR,
        "motivo": motivo,
        "document_id": document_id,
        "solicitado_por": solicitado_por,
        "solicitado_at_utc": ahora.astimezone(timezone.utc).isoformat(),
    }


class RecalculoPublisher:
    """Publica el mensaje de recalculo con el cliente de cola del portal."""

    def __init__(self, *, cola: Any, cola_persistencia: str,
                 reloj: Callable[[], datetime] = _ahora_utc) -> None:
        self._cola = cola
        self._cola_persistencia = cola_persistencia
        self._reloj = reloj

    def pedir(self, *, document_id: str, motivo: str,
              solicitado_por: str | None) -> None:
        """Encola el recalculo. LANZA si la cola falla."""
        mensaje = mensaje_recalculo(
            document_id=document_id, motivo=motivo,
            solicitado_por=solicitado_por, ahora=self._reloj())
        self._cola.enviar(self._cola_persistencia, mensaje)
        logger.info("[recalculo] pedido a %s motivo=%s document_id=%s por=%s",
                    self._cola_persistencia, motivo, document_id,
                    solicitado_por)


def pedir_recalculo(publisher: RecalculoPublisher | None, *,
                    document_id: str, motivo: str,
                    solicitado_por: str | None) -> str:
    """`pedido`, `fallo` o `sin_cola`. Nunca lanza (R3, R4)."""
    if publisher is None:
        return ESTADO_SIN_COLA
    try:
        publisher.pedir(document_id=document_id, motivo=motivo,
                        solicitado_por=solicitado_por)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "[recalculo] no se pudo pedir el recalculo de extras "
            "document_id=%s (%s); la fecha SI esta guardada.",
            document_id, type(exc).__name__)
        return ESTADO_FALLO
    return ESTADO_PEDIDO


def peor_estado(estados: Iterable[str]) -> str:
    """El estado mas grave de varios: `fallo` > `sin_cola` > `pedido`.

    Lo usa deshacer, que podria pedir mas de un recalculo (uno por
    documento de la entrada; en la practica, uno).
    """
    return min(estados, key=_GRAVEDAD.index)
