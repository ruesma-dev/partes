# application/services/partida_conciliador.py
"""Conciliacion automatica de PARTIDAS para TODOS los partes (sv3).

Se lanza al persistir un parte: recorre todos los registros de partes
ACTIVOS, los agrupa por obra, lee las partidas del presupuesto de cada obra
(``obrparpar`` via ``sigrid-api``, cacheadas con TTL), y casa cada linea con
la PARTIDA segun la categoria del trabajador y, si aparece, su nombre.

Con la plantilla J.310 rev. 1 la partida PUEDE venir escrita en el parte
(``partida`` leida por sv2, repartida por el normalizador). Prioridad:

1. Registro CON partida leida: se casa por CODIGO contra TODAS las hojas
   del presupuesto de la obra (CI y CD), ``metodo='parte'``. Si el codigo
   no existe en el presupuesto -> blanco (``'sin'``) + warning: se ve en
   el front como '⚠ ... no encontrada' y se corrige a mano.
2. Registro SIN partida leida: eleccion automatica por categoria/nombre,
   SOLO capitulo CI (costes indirectos); si no casa, queda en blanco.

Reglas:
- La automatica solo busca en CI. Si nada casa -> ``metodo='sin'``.
- Se PRESERVAN los casados manuales (``metodo='manual'``): no se tocan.
- F-072 (R20): tampoco se tocan las lineas con marca de ENTRADA
  (``postventa``/``var``: la partida es la de la entrada); y las lineas SIN
  marca de una obra agrupada quedan en ``'sin'`` sin casado por categoria
  ni por partida leida: una obra agrupada solo imputa con su entrada.
- Best-effort: si Sigrid falla para una obra, esos registros NO se tocan
  (se reintentan en la siguiente persistencia); nunca rompe el persist.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict
from collections.abc import Callable

from application.services.obras_agrupadas import MARCAS_ENTRADA
from application.services.partida_catalog import (
    PartidaNodo,
    build_arbol_partidas,
    partidas_hoja,
)
from application.services.partida_matcher import (
    UMBRAL_ROL,
    match_partida,
)

logger = logging.getLogger(__name__)


def norm_cod(cod: str | None) -> tuple[str, ...]:
    """Normaliza un codigo de partida a grupos comparables.

    '03.09' -> ('3','9'); '05.04.01' -> ('5','4','1'); tolera espacios,
    guiones y ceros a la izquierda. Grupos no numericos en mayusculas.
    """
    grupos = re.split(r"[^0-9A-Za-z]+", (cod or "").strip())
    out: list[str] = []
    for g in grupos:
        if not g:
            continue
        out.append(g.lstrip("0") or "0" if g.isdigit() else g.upper())
    return tuple(out)


def forma_partida(cod: str | None) -> tuple[str, ...]:
    """F-092 (R2): la forma normalizada de un codigo, leido o de hoja.

    En mayusculas; un ``|`` pegado a la ``C`` inicial vale por ``I``; grupos
    como ``norm_cod``; si el primer grupo es ``C`` mas una de ``I``, ``L``,
    ``1``, ``J``, ``T`` y detras no hay nada o empieza por cifra, pasa a
    ``CI`` y lo de detras es otro grupo ('CI1.9' -> CI, 1, 9); cada grupo
    pierde los ceros de la izquierda, tambien los mixtos ('03A' -> '3A').
    Solo se usa si la busqueda literal no ve ningun candidato.
    """
    texto = re.sub(r"^C\|", "CI", (cod or "").strip().upper())
    grupos = [g for g in re.split(r"[^0-9A-Z]+", texto) if g]
    if grupos:
        m = _CAPITULO_CI.match(grupos[0])
        if m:
            grupos[:1] = ["CI"] + ([m.group(1)] if m.group(1) else [])
    return tuple(re.sub(r"^0+(?=.)", "", g) for g in grupos)


# Primer grupo que se lee como el capitulo CI: C + (I, L, 1, J o T) y, si
# hay mas, empieza por cifra.
_CAPITULO_CI = re.compile(r"^C[IL1JT](\d.*)?$")


def _buscar(
    objetivo: tuple[str, ...], hojas: list[PartidaNodo],
    clave: Callable[[str | None], tuple[str, ...]],
) -> tuple[PartidaNodo | None, int]:
    """La busqueda de siempre con ``clave(h.cod)``: igualdad con una sola
    hoja y, si no hay iguales, prefijo de una sola hoja. Devuelve ademas
    cuantos candidatos vio (iguales o, sin iguales, con ese prefijo)."""
    if not objetivo:
        return None, 0
    exactas = [h for h in hojas if clave(h.cod) == objetivo]
    if exactas:
        return (exactas[0] if len(exactas) == 1 else None), len(exactas)
    prefijo = [h for h in hojas if clave(h.cod)[: len(objetivo)] == objetivo]
    return (prefijo[0] if len(prefijo) == 1 else None), len(prefijo)


def _capitulo_uno(leida: str) -> tuple[str, ...] | None:
    """F-092 (R5, R6, D1): «C1.8» -> ('CI', '1', '8'). Solo si lo LEIDO
    (no su forma) es el grupo ``C1`` y un unico grupo numerico."""
    grupos = norm_cod(leida)
    if len(grupos) == 2 and grupos[0] == "C1" and grupos[1].isdigit():
        return ("CI", "1", grupos[1])
    return None


def _match_codigo_leido(
    leida: str, hojas: list[PartidaNodo], *,
    congelada: bool = False, partida_actual: int | None = None,
) -> tuple[PartidaNodo | None, str | None]:
    """Casa el codigo LEIDO del parte contra las hojas del presupuesto.

    Devuelve ``(hoja, regla)`` o ``(None, None)``. Cada paso, solo si el
    anterior no vio NINGUN candidato (uno ambiguo para ahi, R1, R4):

    1. ``'literal'``: igualdad de ``norm_cod`` y, si no, prefijo unico (el
       encargado escribe '03.09' y la hoja es '03.09.01').
    2. ``'forma'``: lo mismo con ``forma_partida`` en los dos lados (R2).
    3. ``'capitulo'``: «C1.<n>» contra la forma de las hojas (R5, D1).

    F-092 (R9): con la linea congelada, los pasos 2 y 3 solo valen si dan
    la partida que ya tiene (``partida_actual``).
    """
    nodo, vistos = _buscar(norm_cod(leida), hojas, norm_cod)
    if vistos:
        return (nodo, "literal") if nodo is not None else (None, None)
    nodo, vistos = _buscar(forma_partida(leida), hojas, forma_partida)
    regla = "forma"
    if not vistos:
        capitulo = _capitulo_uno(leida)
        if capitulo is None:
            return None, None
        nodo, _ = _buscar(capitulo, hojas, forma_partida)
        regla = "capitulo"
    if nodo is None:
        return None, None
    if congelada and nodo.ide != partida_actual:
        return None, None
    return nodo, regla


def _sin(registro_id: int) -> dict:
    return {
        "registro_id": registro_id,
        "partida_ide": None, "partida_cod": None, "partida_res": None,
        "partida_capitulo": None, "partida_match_method": "sin",
        "partida_match_score": None,
    }


class PartidaConciliador:
    def __init__(
        self, *, repository, lookup,
        umbral: float = UMBRAL_ROL, ttl_seconds: int = 600,
        ajustes=None,
    ) -> None:
        self._repository = repository
        # F-072: `obras_agrupadas.Ajustes` (None = como antes de F-072).
        self._ajustes = ajustes
        self._lookup = lookup
        self._umbral = float(umbral)
        self._ttl = int(ttl_seconds)
        self._lock = threading.RLock()
        # obra_ide -> (timestamp, {'CI': [...], 'CD': [...]})
        self._cache: dict[int, tuple[float, dict[str, list[PartidaNodo]]]] = {}

    def _partidas_obra(self, obra_ide: int) -> dict[str, list[PartidaNodo]] | None:
        """Partidas hoja por capitulo {'CI': [...], 'CD': [...]} (cacheado).
        ``None`` si Sigrid falla (no se cachea el fallo)."""
        now = time.time()
        with self._lock:
            hit = self._cache.get(obra_ide)
            if hit is not None and (now - hit[0]) < self._ttl:
                return hit[1]
        try:
            filas = self._lookup.fetch_partidas_obra(obra_ide)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[partida-concil] fallo leyendo partidas obra=%s: %r",
                obra_ide, exc,
            )
            return None
        nodos = build_arbol_partidas(filas)
        cat = {
            "CI": partidas_hoja(nodos, categoria="CI"),
            "CD": partidas_hoja(nodos, categoria="CD"),
        }
        with self._lock:
            self._cache[obra_ide] = (now, cat)
        logger.info(
            "[partida-concil] obra=%s partidas=%s CI=%s CD=%s",
            obra_ide, len(nodos), len(cat["CI"]), len(cat["CD"]),
        )
        return cat

    def conciliar_todos(self) -> dict:
        registros = self._repository.fetch_registros_para_partida()
        updates = self.casar(registros)
        casados = sum(1 for u in updates if u["partida_ide"] is not None)
        actualizados = self._repository.apply_partida_matches(updates)
        logger.info(
            "[partida-concil] registros=%s actualizados=%s casados=%s",
            len(registros), actualizados, casados,
        )
        return {
            "registros": len(registros),
            "actualizados": actualizados,
            "casados": casados,
        }

    def casar(self, registros: list[dict]) -> list[dict]:
        """F-080: el casado de partida de `registros` (forma de
        `fetch_registros_para_partida`), sin escribir nada. Los que no se
        tocan (manual, entrada, Sigrid caido) no salen en la lista."""
        por_obra: dict[int | None, list[dict]] = defaultdict(list)
        updates: list[dict] = []
        for r in registros:
            metodo = r.get("partida_match_method") or ""
            if metodo == "manual" or metodo in MARCAS_ENTRADA:
                continue
            if (self._ajustes is not None
                    and self._ajustes.tipo_de(r.get("obra_codigo"))):
                updates.append(_sin(r["registro_id"]))   # R20
                continue
            por_obra[r.get("obra_ide")].append(r)

        for obra_ide, regs in por_obra.items():
            if not obra_ide:
                updates.extend(_sin(r["registro_id"]) for r in regs)
                continue
            cat = self._partidas_obra(obra_ide)
            if cat is None:
                continue  # Sigrid fallo: no tocar, se reintenta luego
            for r in regs:
                # 1) Partida LEIDA del parte: prioridad, casa por codigo
                #    contra TODAS las hojas (CI y CD).
                leida = (r.get("partida_leida") or "").strip()
                if leida:
                    nodo, regla = _match_codigo_leido(
                        leida, list(cat["CI"]) + list(cat["CD"]),
                        congelada=bool(r.get("congelada")),
                        partida_actual=r.get("partida_ide"),
                    )
                    if nodo is not None and regla != "literal":
                        logger.info(
                            "[partida-concil] registro=%s obra=%s: partida "
                            "leida %r casada por %s con %s",
                            r["registro_id"], obra_ide, leida, regla, nodo.cod,
                        )
                    if nodo is None:
                        logger.warning(
                            "[partida-concil] registro=%s obra=%s: partida "
                            "leida %r NO encontrada (o ambigua) en el "
                            "presupuesto: queda en blanco, asignar a mano",
                            r["registro_id"], obra_ide, leida,
                        )
                        updates.append(_sin(r["registro_id"]))
                    else:
                        updates.append({
                            "registro_id": r["registro_id"],
                            "partida_ide": nodo.ide,
                            "partida_cod": nodo.cod,
                            "partida_res": nodo.res,
                            "partida_capitulo": nodo.categoria,
                            "partida_match_method": "parte",
                            "partida_match_score": 1.0,
                        })
                    continue

                # 2) Eleccion automatica: SOLO capitulo CI. Si no casa en CI,
                #    la linea queda en blanco (no se cae a CD).
                candidatas = list(cat["CI"])
                m = match_partida(
                    r.get("categoria"), r.get("nombre"), candidatas,
                    umbral=self._umbral,
                )
                if m is None:
                    updates.append(_sin(r["registro_id"]))
                else:
                    updates.append({
                        "registro_id": r["registro_id"],
                        "partida_ide": m.partida.ide,
                        "partida_cod": m.partida.cod,
                        "partida_res": m.partida.res,
                        "partida_capitulo": m.partida.categoria,
                        "partida_match_method": m.metodo,
                        "partida_match_score": m.score,
                    })

        return updates
