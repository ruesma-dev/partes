# application/services/conversion_clase.py
"""F-085 · qué clase toma una línea al elegirle un código de hora (sv4).

Hasta F-085, elegir un código de incidencia (CIA, CIV...) en una línea de
horas solo guardaba el código: la línea seguía `normal` con sus horas y sv5
escribía un HL* (caso 0678, 18/11/2026). Desde F-085, `decidir` dice qué
hace `set_registro_hora` con la clase de la línea:

  1. `CIZ` (el fin) no se elige: lo pone el sistema al cerrar la racha
     (`MOTIVO_CIZ_NO_SE_ELIGE`, R5).
  2. Un código de incidencia sin letra en la tabla de F-025
     (`config/incidencias.yaml`) no se sabe convertir (`motivo_sin_letra`,
     R6).
  3. Con letra: la forma canónica de la ingesta y del alta a mano
     (`es_incidencia`, `tipo_hora` = `incidencia_codigo` = letra, horas
     vacías). Es un cambio de clase si no era incidencia o la letra
     difiere (R2, R3; revoca F-066 R14).
  4. Una incidencia con un código de horas (F-066 le da clase) vuelve a
     ser una línea de horas, con las horas vacías (R4, D3).
  5. Si no, la regla de F-066 tal cual (R7): el código da `extra` o
     `normal`; sin código, o en una incidencia sin código, nada cambia.

Puro, sin E/S: lo llaman el endpoint (para el 400 antes de tocar nada) y
el repositorio (con el estado de la línea, dentro de su transacción).

F-086: `incoherencia` dice si una línea YA guardada no casa con su código
(cinco casos) y si se corrige sola (`TIPOS_CONVERTIBLES`, D2); la
corrección es `decidir` con el mismo código.
"""
from __future__ import annotations

from dataclasses import dataclass

from application.services.clase_hora import (
    es_codigo_fin,
    es_codigo_incidencia,
    tipo_hora_de_codigo,
)
from application.services.incidencias_horas import (
    TablaIncidencias,
    normalizar_codigo,
)

#: R5: el fin de la racha no se elige en el desplegable.
MOTIVO_CIZ_NO_SE_ELIGE = (
    "El fin de incidencia (CIZ) lo pone el sistema al cerrar la racha: "
    "elige el código de la incidencia")


def motivo_sin_letra(codigo: str | None) -> str:
    """R6: el código de incidencia no está en la tabla del portal."""
    return (f"El código {normalizar_codigo(codigo)} no está en la tabla de "
            "incidencias del portal")


@dataclass(frozen=True)
class ClaseNueva:
    """La clase que toma la línea. Con `error`, no se toca nada."""

    es_incidencia: bool
    tipo_hora: str | None
    incidencia_codigo: str | None
    vaciar_horas: bool = False   # `horas` y `horas_orig` a nulo
    cambia: bool = False         # cambio de clase (deshacer y recálculo)
    error: str | None = None


def error_de_codigo(codigo: str | None,
                    tabla: TablaIncidencias | None) -> str | None:
    """Pasos 1 y 2: por qué ese código no se puede guardar, o None."""
    if es_codigo_fin(codigo):
        return MOTIVO_CIZ_NO_SE_ELIGE
    if es_codigo_incidencia(codigo) and _letra(codigo, tabla) is None:
        return motivo_sin_letra(codigo)
    return None


def _letra(codigo: str | None, tabla: TablaIncidencias | None) -> str | None:
    if tabla is None:
        return None
    clase = tabla.por_sigrid.get(normalizar_codigo(codigo))
    return clase.letra if clase is not None else None


def decidir(*, es_incidencia: bool, incidencia_codigo: str | None,
            tipo_hora: str | None, codigo: str | None,
            tabla: TablaIncidencias | None) -> ClaseNueva:
    """R2-R7: la clase de la línea tras elegir `codigo` (design §2)."""
    actual = ClaseNueva(es_incidencia=bool(es_incidencia),
                        tipo_hora=tipo_hora,
                        incidencia_codigo=incidencia_codigo)
    error = error_de_codigo(codigo, tabla)
    if error is not None:
        return ClaseNueva(es_incidencia=actual.es_incidencia,
                          tipo_hora=tipo_hora,
                          incidencia_codigo=incidencia_codigo, error=error)
    if es_codigo_incidencia(codigo):
        letra = _letra(codigo, tabla)
        cambia = (not es_incidencia
                  or normalizar_codigo(incidencia_codigo) != letra)
        if not cambia:
            return actual
        return ClaseNueva(es_incidencia=True, tipo_hora=letra,
                          incidencia_codigo=letra, vaciar_horas=True,
                          cambia=True)
    tipo = tipo_hora_de_codigo(codigo)
    if tipo is None:
        return actual
    if es_incidencia:
        return ClaseNueva(es_incidencia=False, tipo_hora=tipo,
                          incidencia_codigo=None, vaciar_horas=True,
                          cambia=True)
    return ClaseNueva(es_incidencia=False, tipo_hora=tipo,
                      incidencia_codigo=incidencia_codigo)


# ------------------------------------------------------------------ #
# F-086 (R1, R2): una línea YA guardada que no casa con su código.
# ------------------------------------------------------------------ #

#: D2 (a): solo la línea de horas con un CI* con letra se corrige sola
#: (sv5 la omite siempre); las demás incoherencias solo avisan.
TIPOS_CONVERTIBLES: tuple[str, ...] = ("a_incidencia",)


@dataclass(frozen=True)
class Incoherencia:
    """Por qué la clase de la línea no casa con su código (sin nombres ni
    DNIs: el texto sale en la vista y en las respuestas)."""

    tipo: str
    convertible: bool
    texto: str


def _incoherencia(tipo: str, texto: str) -> Incoherencia:
    return Incoherencia(tipo=tipo, convertible=tipo in TIPOS_CONVERTIBLES,
                        texto=texto)


def incoherencia(*, es_incidencia: bool, incidencia_codigo: str | None,
                 tipo_hora: str | None, hora_codigo: str | None,
                 tabla: TablaIncidencias | None) -> Incoherencia | None:
    """F-086 (R1): los cinco casos en que la clase de la línea no casa con
    su `hora_codigo`, o None si es coherente (sin código o cualquier otra
    combinación). «Es CI*» y «es CIZ» los decide `clase_hora.py` (F-085
    R1). Con un caso convertible, `decidir(codigo=hora_codigo)` deja la
    línea coherente (R2: punto fijo). `tipo_hora` no decide nada (la
    letra de una incidencia es `incidencia_codigo`, como en `decidir`):
    va en la firma para que quien llama pase el estado entero."""
    del tipo_hora
    cod = normalizar_codigo(hora_codigo)
    if not cod:
        return None
    if not es_incidencia:
        if es_codigo_fin(cod):
            return _incoherencia("fin", MOTIVO_CIZ_NO_SE_ELIGE)
        if not es_codigo_incidencia(cod):
            return None
        letra = _letra(cod, tabla)
        if letra is None:
            return _incoherencia("sin_letra", motivo_sin_letra(cod))
        return _incoherencia(
            "a_incidencia",
            f"Código de incidencia ({cod}) en una línea de horas: pasa a "
            f"incidencia {letra}")
    if es_codigo_fin(cod):
        return None             # el fin de la racha lo pone el sistema
    if es_codigo_incidencia(cod):
        letra = _letra(cod, tabla)
        # La misma comparación que `decidir` (paso 3): lo que aquí es
        # `otra_letra`, allí es un cambio de letra.
        actual = normalizar_codigo(incidencia_codigo)
        if letra is None or letra == actual:
            return None
        return _incoherencia(
            "otra_letra",
            f"El código {cod} es de la incidencia {letra}, no de "
            f"{actual or '—'}: elige el código")
    # Un código no vacío que no es CI* ni CIZ tiene clase de F-066.
    return _incoherencia(
        "horas_en_incidencia",
        f"Incidencia con un código de horas ({cod}): elige el código")
