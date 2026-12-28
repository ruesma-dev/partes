# infrastructure/database/sqlalchemy_parte_repository.py
from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select, text, update

from domain.models.parte_records import (
    EntradaPartida,
    ExistingParte,
    ParteDocumento,
)
from infrastructure.database.entrada_junta import (
    estado_superviviente,
    fila_completa,
    nueva_entrada,
)
from infrastructure.database.orm_models import (
    REPARTO_APLICADO,
    REPARTO_APLICANDO,
    REPARTO_MANTENIDO,
    REPARTO_MATERIALIZADO,
    REPARTO_OBSOLETO,
    REPARTO_PENDIENTE,
    REPARTO_RECHAZADO,
    Base,
    EmpleadoAliasOrm,
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
    ddl_complementario,
)
from infrastructure.database.session_factory import SessionFactory
from application.services import text_match as tm
from application.services.juntar_lineas import (
    Junta,
    PeticionJuntar,
    planificar_juntas,
)
from application.services.pareja_extra import (
    FilaPareja,
    LecturaPasada,
    PlanRevert,
    clave_pareja,
    claves_congeladas,
    emparejar_extras,
    es_miembro,
    huellas_por_clave,
    plan_revert,
    vista_revertida,
)
from application.services.reajuste_reparto import (
    cambios_a_json,
    json_a_cambios,
)
from application.services.recurso_conciliador import esta_congelado

logger = logging.getLogger(__name__)

#: F-046 (R18, DA15): clave del candado consultivo de PostgreSQL que
#: serializa las pasadas de `conciliar_todos` entre replicas de sv3. Es de
#: SESION y PostgreSQL la etiqueta con la base (`partes`): no ve a los
#: otros proyectos del servidor compartido ni toca nada de servidor.
CLAVE_CANDADO_CONCILIAR = 460460001

#: F-069: tamano de lote de las consultas `IN (...)` de `escribir_pasada`.
LOTE_IN = 1000

#: Reloj y espera del candado (sustituibles en los tests).
_reloj = time.monotonic
_dormir = time.sleep


def _fila_pareja(*, registro_id: int, document_id, line_index,
                 empleado_line_no, fecha_int, extra_auto, tipo_hora,
                 sigrid_estado, aprobado) -> FilaPareja:
    """F-037: una fila de `parte_registros` tal como la ve `pareja_extra`.

    La congelacion por linea sale de `esta_congelado`, la regla compartida
    de siempre: la pareja solo la extiende.
    """
    return FilaPareja(
        registro_id=registro_id,
        clave=clave_pareja({
            "document_id": document_id, "line_index": line_index,
            "empleado_line_no": empleado_line_no, "fecha_int": fecha_int,
        }),
        extra_auto=bool(extra_auto),
        miembro=es_miembro(extra_auto=bool(extra_auto), tipo_hora=tipo_hora),
        congelada=esta_congelado(sigrid_estado, aprobado),
    )


@dataclass(frozen=True)
class ResumenEscritura:
    """F-069: lo que hizo `escribir_pasada` (design §4.2, paso 7).

    `actualizados`: casados de recurso escritos. `aplicados`: splits
    aplicados (`nuevas` + `reutilizadas`, R6). `borradas`: `extra_auto`
    borradas (duplicadas de F-037 y las que su pareja ya no necesita).
    `parejas_cambiadas`: parejas que sv4 cambio entre la lectura y la
    escritura y que esta pasada no toca (R13).

    F-089: `juntas` aplicadas y lineas `absorbidas` (borradas) por ellas.
    """

    actualizados: int = 0
    aplicados: int = 0
    nuevas: int = 0
    reutilizadas: int = 0
    borradas: int = 0
    parejas_cambiadas: int = 0
    juntas: int = 0
    absorbidas: int = 0


def _lotes(valores: list, n: int = LOTE_IN):
    for i in range(0, len(valores), n):
        yield valores[i:i + n]


def _fila_huella(reg: ParteRegistroOrm, aprobado, activo) -> dict:
    """F-069: una fila bloqueada con lo que piden la huella y la pareja."""
    return {
        "registro_id": reg.id, "document_id": reg.document_id,
        "line_index": reg.line_index,
        "empleado_line_no": reg.empleado_line_no,
        "fecha_int": reg.fecha_int, "horas": reg.horas,
        "horas_orig": reg.horas_orig, "tipo_hora": reg.tipo_hora,
        "extra_auto": bool(reg.extra_auto),
        "sigrid_estado": reg.sigrid_estado,
        "deleted_at_utc": reg.deleted_at_utc,
        "doc_approved": bool(aprobado), "doc_activo": bool(activo),
    }


def _fila_junta(reg: ParteRegistroOrm, aprobado, activo) -> dict:
    """F-089 (R10): una fila bloqueada con lo que piden la huella, la
    pareja y `planificar_juntas` (la forma de `fetch_registros_para_recurso`
    mas `doc_activo`)."""
    fila = _fila_huella(reg, aprobado, activo)
    fila.update({
        "recurso_ide": reg.recurso_ide,
        "empleado_reside": reg.empleado_reside,
        "obra_ide": reg.obra_ide, "hora_ide": reg.hora_ide,
        "es_incidencia": bool(reg.es_incidencia),
        "partida_ide": reg.partida_ide, "partida_leida": reg.partida,
        "partida_match_method": reg.partida_match_method,
        "hora_match_method": reg.hora_match_method,
        "horas_extra_leidas": reg.horas_extra_leidas,
    })
    return fila


def _vista_de(crudas: list[dict], plan: PlanRevert) -> list[dict]:
    """F-069/F-089: `vista_revertida` con `congelada_por_pareja` recalculada
    sobre lo que queda, como `leer_pasada`."""
    borrar = set(plan.borrar)
    vista = vista_revertida(crudas, plan)
    quedan = [_pareja_de_fila(f) for f in crudas
              if f["registro_id"] not in borrar]
    congeladas = claves_congeladas(quedan)
    for fila, pareja in zip(vista, quedan, strict=True):
        fila["congelada_por_pareja"] = (
            pareja.miembro and pareja.clave in congeladas
            and not pareja.congelada
        )
    return vista


def _parejas_cambiadas(lectura: LecturaPasada | None,
                       crudas: list[dict]) -> set:
    """F-069 (R13, R14): claves cuya huella ya no es la de la lectura.

    Solo se comparan las claves de los partes bloqueados que la lectura
    vio (o las que tenia y ahora no tienen miembros): una pareja con una
    fila cambiada, borrada o nueva, o que ahora tiene un miembro congelado
    (cambio `sigrid_estado` o la aprobacion), difiere. Sin `lectura`, nada.
    WARNING por clave, sin nombres ni DNI.
    """
    if lectura is None:
        return set()
    actuales = huellas_por_clave(crudas)
    bloqueados = {f["document_id"] for f in crudas}
    leidos = {k[0] for k in lectura.huellas}
    claves = {k for k in set(lectura.huellas) | set(actuales)
              if k[0] in bloqueados and k[0] in leidos}
    cambiadas = {k for k in claves
                 if lectura.huellas.get(k) != actuales.get(k)}
    for document_id, line_index, _eln, fecha_int in sorted(cambiadas,
                                                            key=str):
        logger.warning(
            "[repo] pareja cambiada durante la pasada: documento=%s "
            "linea=%s fecha=%s; se recalcula en la siguiente (F-069).",
            document_id, line_index, fecha_int,
        )
    return cambiadas


def _pareja_de_fila(fila: dict) -> FilaPareja:
    """F-069: la `FilaPareja` de una fila de `fetch_registros_para_recurso`."""
    return _fila_pareja(
        registro_id=fila["registro_id"], document_id=fila["document_id"],
        line_index=fila["line_index"],
        empleado_line_no=fila["empleado_line_no"],
        fecha_int=fila["fecha_int"], extra_auto=fila["extra_auto"],
        tipo_hora=fila["tipo_hora"], sigrid_estado=fila["sigrid_estado"],
        aprobado=fila["doc_approved"],
    )


def _log_plan_revert(plan: PlanRevert) -> None:
    """Los avisos de `revert_extras_auto` (F-015 R31; F-037 R6-R8).

    Sin nombres ni DNIs: ids de registro y claves de parte.
    """
    if plan.congeladas:
        logger.info(
            "[repo] revert de extras: %s linea(s) CONGELADAS respetadas "
            "(ya registradas/encoladas en Sigrid o en un parte aprobado).",
            plan.congeladas,
        )
    if plan.protegidas:
        logger.info(
            "[repo] revert de extras: %s linea(s) protegidas por su pareja "
            "congelada (F-037).",
            plan.protegidas,
        )
    if plan.duplicadas:
        logger.warning(
            "[repo] revert de extras: %s extra(s) automatica(s) "
            "DUPLICADA(S) borrada(s): su pareja ya tiene la extra congelada "
            "en Sigrid (F-037); ids: %s",
            len(plan.duplicadas),
            ", ".join(str(i) for i in plan.duplicadas[:10]),
        )
    for (document_id, line_index, _eln, _fecha), n in plan.dobles:
        logger.warning(
            "[repo] revert de extras: la pareja document_id=%s "
            "line_index=%s tiene %s extras automaticas CONGELADAS; no se "
            "borra ninguna, revisar a mano en Sigrid (F-037).",
            document_id, line_index, n,
        )


def _norm_txt(s: str | None) -> str:
    return " ".join((s or "").strip().lower().split())


def _norm_dni(s: str | None) -> str:
    return "".join(ch for ch in (s or "").upper() if ch.isalnum())


def _emp_signals(
    ide, dni, nombre_leido, nombre_emp
) -> set:
    """Senales que identifican a un trabajador: ide casado, DNI normalizado
    y/o nombre normalizado. Dos partes 'son del mismo trabajador' si comparten
    alguna senal."""
    sig: set = set()
    if ide is not None:
        sig.add(("ide", int(ide)))
    d = _norm_dni(dni)
    if d:
        sig.add(("dni", d))
    n = _norm_txt(nombre_leido) or _norm_txt(nombre_emp)
    if n:
        sig.add(("nom", n))
    return sig


class SqlAlchemyParteRepository:
    def __init__(self, session_factory: SessionFactory, *,
                 candado_espera_s: float = 300.0) -> None:
        self._session_factory = session_factory
        #: F-046 (R18): espera maxima por el candado de la pasada.
        self.candado_espera_s = float(candado_espera_s)

    def initialize(self) -> None:
        """Crea lo que falte del esquema y lo completa (idempotente).

        `create_all` no anade columnas ni indices a una tabla que ya
        existe: eso lo hace `ddl_complementario()`, GENERADO del ORM. Antes
        habia aqui una lista de ALTER escrita a mano que se quedo
        incompleta y distinta de la de sv4 (F-010).
        """
        engine = self._session_factory.engine
        Base.metadata.create_all(engine)
        sentencias = ddl_complementario()
        with engine.begin() as connection:
            for ddl in sentencias:
                connection.execute(text(ddl))
        logger.info(
            "[parte-repo] esquema inicializado (%s sentencias complementarias).",
            len(sentencias),
        )

    # ----------------------------------------------------------------- #
    # Conciliacion de PARTIDAS (la lanza sv3 al persistir; sv4 solo lee).
    # ----------------------------------------------------------------- #
    def fetch_registros_para_partida(self) -> list[dict]:
        """Registros de partes ACTIVOS con su obra/categoria/nombre, para
        casarlos contra las partidas del presupuesto. Devuelve dicts ligeros
        (no ORM, para no arrastrar sesiones).

        F-092 (R9): cada uno lleva ``congelada`` (`esta_congelado` con su
        ``sigrid_estado`` y el ``approved`` del parte) y su ``partida_ide``
        actual, para que el casado normalizado no de a una linea congelada
        una partida que no tenga."""
        with self._session_factory.create_session() as session:
            stmt = (
                select(
                    ParteRegistroOrm.id,
                    ParteRegistroOrm.obra_ide,
                    ParteRegistroOrm.obra_codigo,
                    ParteRegistroOrm.categoria,
                    ParteRegistroOrm.empleado_nombre,
                    ParteRegistroOrm.trabajador_nombre_leido,
                    ParteRegistroOrm.partida_match_method,
                    ParteRegistroOrm.partida,
                    ParteRegistroOrm.sigrid_estado,
                    ParteRegistroOrm.partida_ide,
                    ParteDocumentOrm.approved,
                )
                .join(
                    ParteDocumentOrm,
                    ParteRegistroOrm.document_id == ParteDocumentOrm.id,
                )
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            out: list[dict] = []
            for (rid, obra_ide, obra_codigo, cat, emp_nom, leido, metodo,
                 partida_leida, sigrid_estado, partida_ide,
                 aprobado) in session.execute(stmt).all():
                out.append({
                    "registro_id": rid,
                    "obra_ide": obra_ide,
                    # F-072 (R20): para saber si la obra es agrupada.
                    "obra_codigo": obra_codigo,
                    "categoria": cat,
                    "nombre": emp_nom or leido,
                    "partida_match_method": metodo,
                    "partida_leida": partida_leida,
                    "congelada": esta_congelado(sigrid_estado, aprobado),
                    "partida_ide": partida_ide,
                })
            return out

    def apply_partida_matches(self, updates: list[dict]) -> int:
        """Escribe el casado de partida por registro. Cada update:
        {registro_id, partida_ide, partida_cod, partida_res,
         partida_capitulo, partida_match_method, partida_match_score}.
        Devuelve el nº de registros actualizados."""
        if not updates:
            return 0
        n = 0
        with self._session_factory.create_session() as session:
            for u in updates:
                reg = session.get(ParteRegistroOrm, u.get("registro_id"))
                if reg is None:
                    continue
                reg.partida_ide = u.get("partida_ide")
                reg.partida_cod = u.get("partida_cod")
                reg.partida_res = u.get("partida_res")
                reg.partida_capitulo = u.get("partida_capitulo")
                reg.partida_match_method = u.get("partida_match_method")
                reg.partida_match_score = u.get("partida_match_score")
                n += 1
            session.commit()
        return n

    # ----------------------------------------------------------------- #
    # Conciliacion de RECURSO / parte de trabajo (Sigrid res + hmo).
    # ----------------------------------------------------------------- #
    def fetch_registros_para_recurso(self) -> list[dict]:
        """Registros de partes ACTIVOS con lo necesario para localizar el
        recurso y su parte de trabajo (empleado conciliado, obra y fecha) y
        para que el recurso pise categoria/hora: el tipo de hora de la linea
        y el codigo de hora/categoria ya resueltos (para detectar cambios).

        Desde F-015 trae ademas lo que hace falta para saber si la linea
        esta CONGELADA (R32): su `sigrid_estado` y si el parte del que sale
        esta aprobado. Esas lineas cuentan en el total del dia pero no se
        pueden recortar.

        F-037 (R9): cada fila lleva `congelada_por_pareja`, True si no esta
        congelada por si misma pero otro miembro de su pareja (base y
        extras automaticas de la misma clave) si. Se calcula sobre TODAS
        las filas leidas; el conciliador la trata como congelada.

        F-045 (R27): cada fila lleva ademas `horas_orig` (lo trabajado por
        la base de una pareja ya partida), `extra_auto`, `deleted_at_utc`
        (las de la papelera no entran en el reparto del dia, pero si en el
        casado de recurso) y la clave de pareja (`line_index`,
        `empleado_line_no`) para medir el reparto ideal de lo congelado.

        F-085 (R17): y `hora_match_method`, para que el casado de recurso
        no pise el codigo de hora elegido a mano (`manual`).

        F-089 (R1-R6): y `es_incidencia`, la partida (`partida_ide`, la
        leida como `partida_leida` y su `partida_match_method`) y
        `horas_extra_leidas`, para juntar lo guardado."""
        with self._session_factory.create_session() as session:
            stmt = (
                select(
                    ParteRegistroOrm.id,
                    # F-003: el parte del que sale cada registro, para poder
                    # marcarlo si su computo se hizo con calendario dudoso.
                    ParteRegistroOrm.document_id,
                    ParteRegistroOrm.obra_ide,
                    ParteRegistroOrm.empleado_ide,
                    ParteRegistroOrm.empleado_reside,
                    ParteRegistroOrm.empleado_dni,
                    ParteRegistroOrm.fecha_int,
                    ParteRegistroOrm.tipo_hora,
                    ParteRegistroOrm.hora_ide,
                    ParteRegistroOrm.hora_codigo,
                    ParteRegistroOrm.categoria,
                    ParteRegistroOrm.horas,
                    # F-015 (R32): lo que congela una linea.
                    ParteRegistroOrm.sigrid_estado,
                    ParteDocumentOrm.approved,
                    # F-023: el recurso actual (una congelada lo conserva y
                    # cuenta con el en el dia, R30) y la empresa del parte
                    # (la de una linea sin obra, R25).
                    ParteRegistroOrm.recurso_ide,
                    ParteDocumentOrm.empresa,
                    # F-037: la clave de pareja (con document_id y
                    # fecha_int) y si la fila es una extra automatica.
                    ParteRegistroOrm.line_index,
                    ParteRegistroOrm.empleado_line_no,
                    ParteRegistroOrm.extra_auto,
                    # F-045: lo trabajado y la papelera.
                    ParteRegistroOrm.horas_orig,
                    ParteRegistroOrm.deleted_at_utc,
                    # F-085 (R17): el codigo de hora puesto a mano.
                    ParteRegistroOrm.hora_match_method,
                    # F-089 (R1-R6): lo que decide la junta de lo guardado.
                    ParteRegistroOrm.es_incidencia,
                    ParteRegistroOrm.partida_ide,
                    ParteRegistroOrm.partida,
                    ParteRegistroOrm.partida_match_method,
                    ParteRegistroOrm.horas_extra_leidas,
                )
                .join(
                    ParteDocumentOrm,
                    ParteRegistroOrm.document_id == ParteDocumentOrm.id,
                )
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            out: list[dict] = []
            parejas: list[FilaPareja] = []
            for (rid, doc_id, obra_ide, emp_ide, reside, dni, fint, tipo_hora,
                 hora_ide, hora_codigo, categoria, horas, sigrid_estado,
                 aprobado, recurso_ide, empresa, line_index, eln,
                 extra_auto, horas_orig, borrada, hora_metodo,
                 es_incidencia, partida_ide, partida_leida, partida_metodo,
                 extra_leidas) in session.execute(stmt).all():
                parejas.append(_fila_pareja(
                    registro_id=rid, document_id=doc_id,
                    line_index=line_index, empleado_line_no=eln,
                    fecha_int=fint, extra_auto=extra_auto,
                    tipo_hora=tipo_hora, sigrid_estado=sigrid_estado,
                    aprobado=aprobado,
                ))
                out.append({
                    "registro_id": rid,
                    "document_id": doc_id,
                    "obra_ide": obra_ide,
                    "empleado_ide": emp_ide,
                    "empleado_reside": reside,
                    "empleado_dni": dni,
                    "fecha_int": fint,
                    "tipo_hora": tipo_hora,
                    "hora_ide": hora_ide,
                    "hora_codigo": hora_codigo,
                    "categoria": categoria,
                    "horas": horas,
                    "sigrid_estado": sigrid_estado,
                    "doc_approved": bool(aprobado),
                    "recurso_ide": recurso_ide,
                    "parte_empresa": empresa,
                    "horas_orig": horas_orig,
                    "extra_auto": bool(extra_auto),
                    "deleted_at_utc": borrada,
                    "line_index": line_index,
                    "empleado_line_no": eln,
                    "hora_match_method": hora_metodo,
                    "es_incidencia": bool(es_incidencia),
                    "partida_ide": partida_ide,
                    "partida_leida": partida_leida,
                    "partida_match_method": partida_metodo,
                    "horas_extra_leidas": extra_leidas,
                })
            congeladas = claves_congeladas(parejas)
            for fila, pareja in zip(out, parejas):
                fila["congelada_por_pareja"] = (
                    pareja.miembro and pareja.clave in congeladas
                    and not pareja.congelada
                )
            return out

    def leer_pasada(self) -> LecturaPasada:
        """F-069 (R7, R11): la lectura de la pasada. NO escribe.

        Las filas de `fetch_registros_para_recurso` con el revert de F-037
        aplicado en memoria (`vista_revertida`) y el MISMO plan que haria
        `revert_extras_auto`: `plan_revert` sobre las filas que consulta el
        revert (`extra_auto` o `horas_orig` no nulo); por clave de pareja
        no depende de los partes inactivos. `congelada_por_pareja` se
        recalcula sobre la vista, como la lectura de despues del revert.
        Devuelve esa vista y las huellas del estado CRUDO (R13); todas sus
        filas son de partes activos (`doc_activo` True en la huella).

        F-089 (R7): y los (recurso, fecha) con un reparto en `aplicando`,
        haya o no reajuste.
        """
        crudas = self.fetch_registros_para_recurso()
        parejas = [_pareja_de_fila(f) for f in crudas]
        plan = plan_revert(
            p for p, f in zip(parejas, crudas)
            if f["extra_auto"] or f["horas_orig"] is not None
        )
        huellas = huellas_por_clave(dict(f, doc_activo=True) for f in crudas)
        with self._session_factory.create_session() as session:
            aplicando = self._aplicando(session)
        return LecturaPasada(registros=_vista_de(crudas, plan),
                             huellas=huellas, aplicando=aplicando)

    @staticmethod
    def _aplicando(session) -> frozenset:
        """F-089 (R7): (recurso, fecha) con un reparto en `aplicando`."""
        return frozenset(
            (r, f) for r, f in session.execute(
                select(RepartoPendienteOrm.recurso_ide,
                       RepartoPendienteOrm.fecha_int)
                .where(RepartoPendienteOrm.estado == REPARTO_APLICANDO)
            ).all())

    def marcar_review_required(self, document_ids) -> int:
        """Sube `review_required` a True en esos partes; nunca lo baja.

        La usa el conciliador cuando el computo de extras evaluo algun
        dia con el calendario degradado (F-003, R26): el parte se guarda
        igual —sv3 es best-effort— pero queda senalado para que alguien
        lo mire en el portal. Solo SUBE el flag: un parte marcado por
        otro motivo no se desmarca por esta via.
        """
        ids = sorted({str(d) for d in (document_ids or []) if d})
        if not ids:
            return 0
        n = 0
        with self._session_factory.create_session() as session:
            for doc_id in ids:
                doc = session.get(ParteDocumentOrm, doc_id)
                if doc is None or doc.review_required:
                    continue
                doc.review_required = True
                n += 1
            session.commit()
        if n:
            logger.warning(
                "[repo] %s parte(s) marcados para revision de %s solicitados.",
                n, len(ids),
            )
        return n

    # ----- extras por jornada (revert + split) ----- #
    def revert_extras_auto(self) -> int:
        """Deshace las extras por jornada de pasadas anteriores para poder
        recalcular el dia desde el estado original del parte: borra los
        registros extra_auto y restaura las horas originales de los normales
        recortados. Idempotente.

        NO toca lo CONGELADO (F-015, R31; decision D7 de F-012): una linea
        con `sigrid_estado` en {encolado, registrado} o cuyo parte esta
        `approved` ya viajo al ERP y alli no se va a recalcular. Borrarla y
        recrearla aqui la dejaria descuadrada respecto a Sigrid. El
        contador devuelto sigue siendo el de extras automaticas realmente
        borradas.

        F-037: la base y sus extras automaticas (misma clave de pareja) se
        congelan JUNTAS. Si un miembro esta congelado, la base no se
        restaura y sus extras no se borran (R4, R5): restaurar la base de
        una extra ya registrada hacia que el calculo la volviera a partir
        y creara otra extra en cada pasada. Las extras automaticas NO
        congeladas de una pareja cuya extra ya esta congelada son esos
        duplicados y se borran, con WARNING (R6). El plan lo decide
        `pareja_extra.plan_revert`.

        F-069 (R18): envoltorio de `escribir_pasada` sin lectura ni splits.
        Sin splits todas las extras candidatas sobran: borra y restaura
        exactamente lo de siempre, en una transaccion.
        """
        return self.escribir_pasada(None, [], []).borradas

    #: Lo que el casado de recurso pisa solo si viene en el update.
    _PISA = (
        "categoria", "hora_ide", "hora_codigo", "hora_descripcion",
        "hora_ext", "hora_candef", "recurso_precio_hora",
        "hora_match_method",
    )

    def escribir_pasada(self, lectura: LecturaPasada | None,
                        updates: list[dict],
                        splits: list[dict], *,
                        juntas=(), actor: str | None = None
                        ) -> ResumenEscritura:
        """F-069 (R8-R16): revert, casados de recurso y splits en UNA
        transaccion y un unico commit, sin red.

        Con `lectura` (la de `leer_pasada`), una pareja cuya huella cambio
        desde entonces no se toca (R13, R14). Sin ella (envoltorios de
        R18) no se comprueba nada. Si algo lanza: rollback y se propaga
        (R16).

        F-089 (R8-R10, R15): con `juntas` (las de `planificar_juntas` sobre
        esa `lectura`), en la misma transaccion: las que siguen identicas
        con las filas bloqueadas se aplican y dejan su entrada de junta
        (`actor`, o `sv3`); las demas se descartan sin tocar las parejas de
        ninguno de sus miembros.
        """
        with self._session_factory.create_session() as session:
            try:
                resumen, plan = self._escribir(session, lectura,
                                               updates or [], splits or [],
                                               list(juntas or ()), actor)
                session.commit()
            except Exception:
                session.rollback()
                raise
        _log_plan_revert(plan)
        return resumen

    def _escribir(self, session, lectura: LecturaPasada | None,
                  updates: list[dict], splits: list[dict],
                  juntas: list[Junta] | None = None,
                  actor: str | None = None
                  ) -> tuple[ResumenEscritura, PlanRevert]:
        """Los pasos 1-6 de `escribir_pasada` (design §4.2) en `session`,
        con los 3 bis y 5 bis de F-089 (design §4)."""
        juntas = juntas or []
        filas = self._bloquear_documentos(session, updates, splits, juntas)
        por_id = {reg.id: reg for reg, _, _ in filas}
        crudas = [_fila_junta(reg, aprobado, activo)
                  for reg, aprobado, activo in filas]
        parejas = {f["registro_id"]: _pareja_de_fila(f) for f in crudas}
        # 2. Plan fresco, sobre las filas que consulta el revert (F-037).
        plan = plan_revert(
            parejas[f["registro_id"]] for f in crudas
            if f["extra_auto"] or f["horas_orig"] is not None
        )
        # 3. Parejas cambiadas desde la lectura (R13, R14).
        cambiadas = _parejas_cambiadas(lectura, crudas)
        # 3 bis. F-089 (R10): las juntas que siguen identicas con las filas
        # bloqueadas; las demas, fuera, con las parejas de sus miembros.
        confirmadas = self._confirmar_juntas(
            session, lectura, juntas, crudas, plan, parejas, cambiadas)
        previas = [(j, estado_superviviente(por_id[j.superviviente]),
                    [fila_completa(por_id[a]) for a in j.absorbidas])
                   for j in confirmadas]

        def _tocable(rid) -> bool:
            p = parejas.get(rid)
            return p is not None and p.clave not in cambiadas

        # 4. Casados (antes que los splits: la extra clona la base casada).
        actualizados = 0
        for u in updates:
            rid = u.get("registro_id")
            if not _tocable(rid):
                continue
            reg = por_id[rid]
            reg.recurso_ide = u.get("recurso_ide")
            reg.recurso_cif = u.get("recurso_cif")
            reg.hmo_ide = u.get("hmo_ide")
            reg.parte_estado = u.get("parte_estado")
            for k in self._PISA:
                if k in u:
                    setattr(reg, k, u[k])
            actualizados += 1
        # 5. Revert: bases restauradas y duplicadas borradas (F-037 R6).
        borradas = 0
        for rid in plan.restaurar:
            if _tocable(rid):
                reg = por_id[rid]
                reg.horas = reg.horas_orig
                reg.horas_orig = None
        duplicadas = set(plan.duplicadas)
        for rid in plan.duplicadas:
            if _tocable(rid):
                session.delete(por_id[rid])
                borradas += 1
        # 5 bis. F-089 (R8, R9, R15): la superviviente con lo trabajado del
        # grupo y las absorbidas fuera (sus `extra_auto` sobran en el 6).
        absorbidas = (self._aplicar_juntas(session, previas, por_id, actor)
                      if previas else 0)
        # 6. Splits por pareja, reutilizando sus extras (R2-R5).
        candidatas: dict = defaultdict(list)
        for rid in plan.borrar:
            if rid not in duplicadas and _tocable(rid):
                candidatas[parejas[rid].clave].append(rid)
        por_clave: dict = defaultdict(list)
        for sp in splits:
            if _tocable(sp["normal_id"]):
                por_clave[parejas[sp["normal_id"]].clave].append(sp)
        nuevas = reutilizadas = 0
        claves = sorted(
            set(candidatas) | set(por_clave),
            key=lambda k: min([sp["normal_id"] for sp in por_clave[k]]
                              + candidatas[k]))
        for clave in claves:
            pares, sobran = emparejar_extras(por_clave[clave],
                                             candidatas[clave])
            for sp, cand in pares:
                normal = por_id[sp["normal_id"]]
                if normal.horas_orig is None:
                    normal.horas_orig = sp["horas_orig"]
                normal.horas = sp["horas_norm"]
                if cand is None:
                    session.add(self._extra_de(normal, sp))
                    nuevas += 1
                else:
                    self._rellenar_extra(por_id[cand], normal, sp)
                    reutilizadas += 1
            for rid in sobran:
                session.delete(por_id[rid])
                borradas += 1
        return ResumenEscritura(
            actualizados=actualizados, aplicados=nuevas + reutilizadas,
            nuevas=nuevas, reutilizadas=reutilizadas, borradas=borradas,
            parejas_cambiadas=len(cambiadas), juntas=len(previas),
            absorbidas=absorbidas,
        ), plan

    def _confirmar_juntas(self, session, lectura: LecturaPasada | None,
                          juntas: list[Junta], crudas: list[dict],
                          plan: PlanRevert, parejas: dict,
                          cambiadas: set) -> list[Junta]:
        """Paso 3 bis (R10): replanifica sobre la vista de las filas
        BLOQUEADAS (la de `leer_pasada`: revert en memoria y
        `congelada_por_pareja`) y con los repartos en `aplicando` de ahora.
        Una junta que no sale identica (miembros, superviviente, clave,
        horas y marcas), o con un miembro de una pareja cambiada (R13), se
        descarta: las claves de pareja de todos sus miembros pasan a
        `cambiadas` (hasta que no cambia nada). Devuelve las confirmadas."""
        if not juntas:
            return []
        docs = frozenset(j.documento for j in juntas)
        nuevas = set(planificar_juntas(
            _vista_de(crudas, plan), PeticionJuntar(documentos=docs),
            self._aplicando(session)))
        leidas = {f["registro_id"]: clave_pareja(f)
                  for f in (lectura.registros if lectura else [])}

        def _claves(j: Junta) -> set:
            claves: set = set()
            for rid in (j.superviviente, *j.absorbidas):
                if rid in leidas:
                    claves.add(leidas[rid])
                if rid in parejas:
                    claves.add(parejas[rid].clave)
            return claves

        confirmadas = list(juntas)
        while True:
            fuera = [j for j in confirmadas
                     if j not in nuevas or _claves(j) & cambiadas]
            if not fuera:
                return confirmadas
            for j in fuera:
                confirmadas.remove(j)
                cambiadas.update(_claves(j))
                logger.warning(
                    "[repo] F-089 junta descartada (cambio durante la "
                    "pasada): documento=%s superviviente=%s; se junta en la "
                    "siguiente.", j.documento, j.superviviente)

    @staticmethod
    def _aplicar_juntas(session, previas: list[tuple], por_id: dict,
                        actor: str | None) -> int:
        """Paso 5 bis (R8, R9, R14, R15): por junta confirmada, la
        superviviente toma `horas` = lo trabajado del grupo, `horas_orig`
        None, `horas_extra_leidas` y las marcas; las absorbidas se borran
        (sin papelera, DA4). Una entrada de junta por parte. Devuelve las
        absorbidas."""
        por_doc: dict[str, list[tuple]] = defaultdict(list)
        absorbidas = 0
        for j, sup_previa, filas_abs in previas:
            sup = por_id[j.superviviente]
            sup.horas = j.horas
            sup.horas_orig = None
            sup.horas_extra_leidas = j.horas_extra_leidas
            sup.partida_match_method = j.partida_match_method
            sup.hora_match_method = j.hora_match_method
            for rid in j.absorbidas:
                session.delete(por_id[rid])
            absorbidas += len(j.absorbidas)
            por_doc[j.documento].append((sup_previa, filas_abs))
            logger.info(
                "[repo] F-089 junta documento=%s superviviente=%s "
                "absorbidas=%s fecha=%s tipo=%s horas=%s",
                j.documento, j.superviviente, list(j.absorbidas),
                j.fecha_int, j.tipo, j.horas)
        ahora = datetime.now(timezone.utc).isoformat()
        for documento, juntas_doc in sorted(por_doc.items()):
            session.add(nueva_entrada(documento, juntas_doc,
                                      actor=actor or "sv3", ahora=ahora))
        return absorbidas

    @staticmethod
    def _bloquear_documentos(session, updates: list[dict],
                             splits: list[dict],
                             juntas: list[Junta] | None = None
                             ) -> list[tuple]:
        """Paso 1 (R15, DA6): todas las filas de los partes afectados, con
        `approved` e `is_active`, por `id` y, en PostgreSQL, `FOR UPDATE`.

        Afectados: los de las filas candidatas al revert (la consulta de
        siempre de `revert_extras_auto`), los de las bases de los splits y
        los de las filas de los casados. F-089: y los de las juntas.
        """
        docs = set(session.scalars(
            select(ParteRegistroOrm.document_id).where(
                ParteRegistroOrm.extra_auto.is_(True)
                | ParteRegistroOrm.horas_orig.isnot(None))))
        docs.update(j.documento for j in juntas or ())
        ids = sorted({int(sp["normal_id"]) for sp in splits}
                     | {int(u["registro_id"]) for u in updates
                        if u.get("registro_id") is not None})
        for lote in _lotes(ids):
            docs.update(session.scalars(
                select(ParteRegistroOrm.document_id)
                .where(ParteRegistroOrm.id.in_(lote))))
        pg = session.get_bind().dialect.name == "postgresql"
        filas: list[tuple] = []
        for lote in _lotes(sorted(docs)):
            stmt = (
                select(ParteRegistroOrm, ParteDocumentOrm.approved,
                       ParteDocumentOrm.is_active)
                .join(ParteDocumentOrm,
                      ParteRegistroOrm.document_id == ParteDocumentOrm.id)
                .where(ParteRegistroOrm.document_id.in_(lote))
                .order_by(ParteRegistroOrm.id)
            )
            if pg:
                stmt = stmt.with_for_update(of=ParteRegistroOrm)
            filas.extend(tuple(f) for f in session.execute(stmt).all())
        return filas

    @staticmethod
    def _extra_de(normal: ParteRegistroOrm, s: dict) -> ParteRegistroOrm:
        """La extra automatica de un split, CLONADA de su ordinaria con la
        hora extra del recurso. F-046 (R15, R17): `id` opcional (el
        `registro_id` que reservo sv4 para la extra nueva) y `sigrid`
        opcional (los `sigrid_*` con que nace, si su base ya estaba en
        Sigrid)."""
        extra = ParteRegistroOrm(
            **SqlAlchemyParteRepository._campos_extra(normal, s))
        if s.get("id") is not None:
            extra.id = int(s["id"])
        for campo, valor in (s.get("sigrid") or {}).items():
            if campo.startswith("sigrid_"):
                setattr(extra, campo, valor)
        return extra

    @staticmethod
    def _campos_extra(normal: ParteRegistroOrm, s: dict) -> dict:
        """F-069 (design §4.3): los campos que `_extra_de` clona de su base
        o toma del split; los de siempre, literales."""
        return dict(
            document_id=normal.document_id,
            line_index=normal.line_index,
            empleado_line_no=normal.empleado_line_no,
            categoria=normal.categoria,
            trabajador_nombre_leido=normal.trabajador_nombre_leido,
            empleado_ide=normal.empleado_ide,
            empleado_codigo=normal.empleado_codigo,
            empleado_nombre=normal.empleado_nombre,
            empleado_dni=normal.empleado_dni,
            empleado_reside=normal.empleado_reside,
            empleado_match_score=normal.empleado_match_score,
            empleado_match_method=normal.empleado_match_method,
            fecha=normal.fecha,
            fecha_int=normal.fecha_int,
            obra_codigo=normal.obra_codigo,
            obra_nombre=normal.obra_nombre,
            obra_ide=normal.obra_ide,
            tipo_hora="extra",
            es_incidencia=False,
            horas=s["extra_horas"],
            partida=normal.partida,
            partida_ide=normal.partida_ide,
            partida_cod=normal.partida_cod,
            partida_res=normal.partida_res,
            partida_capitulo=normal.partida_capitulo,
            partida_match_method=normal.partida_match_method,
            partida_match_score=normal.partida_match_score,
            recurso_ide=normal.recurso_ide,
            recurso_cif=normal.recurso_cif,
            hmo_ide=normal.hmo_ide,
            parte_estado=normal.parte_estado,
            hora_ide=s["hora_ext_ide"],
            hora_codigo=s["hora_ext_cod"],
            hora_descripcion=s["hora_ext_desc"],
            hora_ext=s["hora_ext_ext"],
            hora_candef=s["hora_candef"],
            hora_match_method="extra_jornada",
            extra_auto=True,
            confianza_pct=normal.confianza_pct,
        )

    @staticmethod
    def _rellenar_extra(extra: ParteRegistroOrm, normal: ParteRegistroOrm,
                        s: dict) -> None:
        """F-069 (R2, DA2): deja `extra` como `_extra_de(normal, s)` la
        insertaria, salvo el `id`: los campos de `_campos_extra`, los
        `sigrid_*` de `s["sigrid"]` y, el resto de columnas, su `default`
        del ORM o `None`."""
        campos = SqlAlchemyParteRepository._campos_extra(normal, s)
        sigrid = {k: v for k, v in (s.get("sigrid") or {}).items()
                  if k.startswith("sigrid_")}
        for attr in sa_inspect(ParteRegistroOrm).column_attrs:
            clave = attr.key
            if clave == "id":
                continue
            if clave in campos:
                valor = campos[clave]
            elif clave in sigrid:
                valor = sigrid[clave]
            else:
                defecto = attr.columns[0].default
                valor = (defecto.arg if defecto is not None
                         and defecto.is_scalar else None)
            setattr(extra, clave, valor)

    def apply_extras_splits(self, splits: list[dict]) -> int:
        """Aplica el paso de exceso de jornada a extra. Por cada split:
        recorta el registro normal (horas -> horas_norm, guardando horas_orig)
        e inserta un registro EXTRA (extra_auto) clonando el normal con la
        hora extra del recurso. Devuelve el numero de registros extra creados.

        F-046: cada split admite `id` y `sigrid` opcionales (`_extra_de`)."""
        if not splits:
            return 0
        n = 0
        with self._session_factory.create_session() as session:
            for s in splits:
                normal = session.get(ParteRegistroOrm, s["normal_id"])
                if normal is None:
                    continue
                if normal.horas_orig is None:
                    normal.horas_orig = s["horas_orig"]
                normal.horas = s["horas_norm"]
                session.add(self._extra_de(normal, s))
                n += 1
            session.commit()
        return n

    def apply_recurso_matches(self, updates: list[dict]) -> int:
        """Escribe el casado de recurso/parte por registro. Claves base:
        {registro_id, recurso_ide, recurso_cif, hmo_ide, parte_estado}.
        Si el recurso pisa categoria/hora, vienen ademas (solo entonces, para
        no borrar lo resuelto en lineas sin recurso o incidencias):
        categoria, hora_ide, hora_codigo, hora_descripcion, hora_ext,
        hora_candef, hora_match_method."""
        if not updates:
            return 0
        _PISA = (
            "categoria", "hora_ide", "hora_codigo", "hora_descripcion",
            "hora_ext", "hora_candef", "recurso_precio_hora",
            "hora_match_method",
        )
        n = 0
        with self._session_factory.create_session() as session:
            for u in updates:
                reg = session.get(ParteRegistroOrm, u.get("registro_id"))
                if reg is None:
                    continue
                reg.recurso_ide = u.get("recurso_ide")
                reg.recurso_cif = u.get("recurso_cif")
                reg.hmo_ide = u.get("hmo_ide")
                reg.parte_estado = u.get("parte_estado")
                for k in _PISA:
                    if k in u:
                        setattr(reg, k, u[k])
                n += 1
            session.commit()
        return n

    # ----------------------------------------------------------------- #
    # F-046: reajuste del reparto (candado, propuestas y materializacion).
    # ----------------------------------------------------------------- #
    @contextmanager
    def candado_pasada(self):
        """R18 (DA15): la pasada de `conciliar_todos` bajo un candado
        consultivo de SESION de PostgreSQL, en una conexion propia en
        autocommit (no deja ninguna transaccion abierta mientras dura).

        Lo intenta con `pg_try_advisory_lock` y espera con backoff (0,5 s,
        doblando hasta 8 s) hasta `candado_espera_s`; si no lo obtiene,
        `TimeoutError`. Lo suelta al salir pase lo que pase; si no puede
        soltarlo, invalida la conexion para que no vuelva al pool con el
        candado tomado. Fuera de PostgreSQL (SQLite de los tests) no hay
        candado."""
        motor = self._session_factory.engine
        if motor.dialect.name != "postgresql":
            yield
            return
        conexion = motor.connect().execution_options(
            isolation_level="AUTOCOMMIT")
        tomado = False
        try:
            inicio = _reloj()
            espera = 0.5
            while True:
                tomado = bool(conexion.execute(
                    text("SELECT pg_try_advisory_lock(:k)"),
                    {"k": CLAVE_CANDADO_CONCILIAR}).scalar())
                if tomado:
                    break
                pasado = _reloj() - inicio
                if pasado >= self.candado_espera_s:
                    raise TimeoutError(
                        f"no se obtuvo el candado de la pasada de "
                        f"conciliacion en {self.candado_espera_s:.0f} s")
                _dormir(min(espera, self.candado_espera_s - pasado))
                espera = min(espera * 2, 8.0)
            yield
        finally:
            if tomado:
                try:
                    conexion.execute(text("SELECT pg_advisory_unlock(:k)"),
                                     {"k": CLAVE_CANDADO_CONCILIAR})
                except Exception:  # noqa: BLE001
                    logger.warning("[repo] no se pudo soltar el candado de "
                                   "la pasada: se invalida la conexion.")
                    conexion.invalidate()
            conexion.close()

    def repartos_vigentes(self) -> dict[tuple[int, int], dict]:
        """(recurso, fecha) -> su reparto vivo (todo lo que no es
        `obsoleto`). Si hubiera dos, el de `id` mayor."""
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.estado != REPARTO_OBSOLETO)
                .order_by(RepartoPendienteOrm.id)
            ).scalars().all()
            return {(f.recurso_ide, f.fecha_int): {
                "id": f.id, "estado": f.estado, "firma": f.firma,
                "recurso_ide": f.recurso_ide, "fecha_int": f.fecha_int,
                "cambios": f.cambios} for f in filas}

    @staticmethod
    def _ahora() -> str:
        return datetime.now(timezone.utc).isoformat()

    def materializar_repartos(self) -> dict:
        """R15-R17: lleva a `partes` los valores «despues» de cada reparto
        `aplicado` y lo pasa a `materializado`, todo en UNA transaccion por
        reparto (con CAS sobre `estado`).

        Es la unica escritura de sv3 sobre lineas congeladas (R40). Si una
        linea ya no tiene horas = «antes» ni «despues» (o falta la reserva
        o la respuesta de sv5 de una extra nueva), no toca NINGUNA linea de
        ese reparto: ERROR, `error` en la fila y se cuenta (R16)."""
        materializados = descuadrados = 0
        with self._session_factory.create_session() as session:
            ids = session.execute(
                select(RepartoPendienteOrm.id)
                .where(RepartoPendienteOrm.estado == REPARTO_APLICADO)
                .order_by(RepartoPendienteOrm.id)).scalars().all()
        for rid in ids:
            if self._materializar_uno(rid):
                materializados += 1
            else:
                descuadrados += 1
        return {"materializados": materializados,
                "descuadrados": descuadrados}

    def _materializar_uno(self, reparto_id: int) -> bool:
        with self._session_factory.create_session() as session:
            fila = session.get(RepartoPendienteOrm, reparto_id)
            if fila is None or fila.estado != REPARTO_APLICADO:
                return True
            datos = json_a_cambios(fila.cambios)
            try:
                resultado = json.loads(fila.resultado or "{}") or {}
            except ValueError:
                resultado = {}
            reservas = {str(k): int(v) for k, v in
                        (resultado.get("reservas") or {}).items()}
            sv5 = {int(x["registro_id"]): x for x in
                   ((resultado.get("sv5") or {}).get("lineas") or [])}
            plan, motivo = self._plan_materializar(session, datos, reservas,
                                                   sv5, fila)
            if motivo is not None:
                fila.error = f"descuadre al materializar: {motivo}"[:255]
                fila.actualizado_at_utc = self._ahora()
                session.commit()
                logger.error(
                    "[repo] reparto %s (recurso=%s fecha=%s) NO se "
                    "materializa: %s. No se toca ninguna linea.",
                    reparto_id, fila.recurso_ide, fila.fecha_int, motivo)
                return False
            for accion in plan:
                accion()
            ahora = self._ahora()
            cas = session.execute(
                update(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.id == reparto_id,
                       RepartoPendienteOrm.estado == REPARTO_APLICADO)
                .values(estado=REPARTO_MATERIALIZADO,
                        materializado_at_utc=ahora, actualizado_at_utc=ahora,
                        error=None))
            if cas.rowcount != 1:
                session.rollback()
                return True
            session.commit()
            logger.info(
                "[repo] reparto %s materializado (recurso=%s fecha=%s): %s",
                reparto_id, fila.recurso_ide, fila.fecha_int,
                ", ".join(f"{c.get('tipo')} {c.get('registro_id') or 'nueva'} "
                          f"{c.get('antes')} -> {c.get('despues')}"
                          for c in datos["cambios"]))
            return True

    def _plan_materializar(self, session, datos: dict,
                           reservas: dict[str, int], sv5: dict[int, dict],
                           fila: RepartoPendienteOrm):
        """Lo que hay que escribir, o el motivo del descuadre (R16). No
        escribe nada: devuelve funciones que se ejecutan solo si TODO el
        reparto cuadra."""
        plan = []
        tol = 1e-6
        for c in datos["cambios"]:
            antes, despues = float(c["antes"]), float(c["despues"])
            if c.get("registro_id") is not None:
                reg = session.get(ParteRegistroOrm, int(c["registro_id"]))
                if reg is None:
                    return [], f"la linea {c['registro_id']} no existe"
                horas = float(reg.horas or 0.0)
                if abs(horas - despues) <= tol:
                    continue
                if abs(horas - antes) > tol:
                    return [], (f"la linea {reg.id} tiene {horas:g} h "
                                f"(ni {antes:g} ni {despues:g})")

                def _poner(reg=reg, c=c, antes=antes, despues=despues):
                    if (c.get("tipo") == "ordinaria"
                            and reg.horas_orig is None):
                        reg.horas_orig = antes
                    reg.horas = despues
                plan.append(_poner)
                continue
            base_rid = int(c["base_registro_id"])
            nueva_id = reservas.get(str(base_rid))
            if nueva_id is None:
                return [], f"sin id reservado para la extra de {base_rid}"
            hecha = session.get(ParteRegistroOrm, nueva_id)
            if hecha is not None:
                if abs(float(hecha.horas or 0.0) - despues) > tol:
                    return [], f"la extra {nueva_id} ya existe con otras horas"
                continue
            base = session.get(ParteRegistroOrm, base_rid)
            if base is None:
                return [], f"la base {base_rid} no existe"
            sigrid = None
            if (base.sigrid_estado or "").strip().lower() == "registrado":
                r = sv5.get(nueva_id)
                if r is None or not r.get("hmores_ide"):
                    return [], (f"sv5 no devolvio la linea de la extra "
                                f"{nueva_id}")
                sigrid = {
                    "sigrid_estado": "registrado",
                    "sigrid_hmores_ide": int(r["hmores_ide"]),
                    "sigrid_hmoide": r.get("hmoide"),
                    "sigrid_parte_cod": r.get("parte_cod"),
                    "sigrid_registrado_by": fila.decidido_por,
                    "sigrid_registrado_at_utc": fila.decidido_at_utc,
                }
            hora = c.get("hora_ext") or {}

            def _crear(base=base, nueva_id=nueva_id, despues=despues,
                       hora=hora, sigrid=sigrid):
                session.add(self._extra_de(base, {
                    "extra_horas": despues, "hora_ext_ide": hora.get("ide"),
                    "hora_ext_cod": hora.get("cod"),
                    "hora_ext_desc": hora.get("desc"),
                    "hora_ext_ext": hora.get("ext"),
                    "hora_candef": base.hora_candef, "id": nueva_id,
                    "sigrid": sigrid}))
            plan.append(_crear)
        return plan, None

    #: Estados de un reparto que la pasada puede pasar a `obsoleto` (R13):
    #: nunca `aplicando` ni `aplicado`.
    _VIVOS_OBSOLETABLES = (REPARTO_PENDIENTE, REPARTO_RECHAZADO,
                           REPARTO_MANTENIDO, REPARTO_MATERIALIZADO)

    def guardar_repartos(self, propuestas: list[dict],
                         mantenidos: list[int]) -> dict:
        """R11, R13, R14: deja la tabla como dice la pasada.

        `propuestas`: un dict por grupo evaluado en modo «proponer» o
        «residual» (`recurso_ide`, `fecha_int`, `firma`, `cambios` =
        `{ids_grupo, cambios[]}` o None si no hay propuesta). Los vivos del
        grupo con otra firma (y, sin propuesta, tambien el `pendiente` o
        `materializado` de la misma) pasan a `obsoleto` por CAS; si queda
        propuesta y no hay ya un `pendiente` con esa firma, nace otro. Nunca
        se toca un `aplicando`/`aplicado`, ni nace un pendiente mientras el
        grupo tenga uno de esos. `mantenidos`: ids `rechazado` que la pasada
        repartio en residual (R14)."""
        propuestos = obsoletos = n_mant = descartados = 0
        with self._session_factory.create_session() as session:
            for p in propuestas:
                filas = session.execute(
                    select(RepartoPendienteOrm)
                    .where(RepartoPendienteOrm.recurso_ide == p["recurso_ide"],
                           RepartoPendienteOrm.fecha_int == p["fecha_int"],
                           RepartoPendienteOrm.estado != REPARTO_OBSOLETO)
                ).scalars().all()
                cambios = p.get("cambios")
                if any(f.estado not in self._VIVOS_OBSOLETABLES
                       for f in filas):
                    continue          # aplicando/aplicado: no se toca nada
                quedan = []
                for f in filas:
                    misma = f.firma == p["firma"]
                    se_queda = misma and (
                        (cambios is not None
                         and f.estado == REPARTO_PENDIENTE)
                        or (cambios is None and f.estado in (
                            REPARTO_RECHAZADO, REPARTO_MANTENIDO)))
                    if se_queda or not self._cas(
                            session, f.id, self._VIVOS_OBSOLETABLES,
                            REPARTO_OBSOLETO):
                        quedan.append(f)
                    else:
                        obsoletos += 1
                if cambios is None or quedan:
                    continue
                fuera = self._ids_fuera_del_grupo(
                    session, cambios.get("ids_grupo") or [])
                if fuera:
                    # F-096 (R23): sv4 pudo sacar una linea del grupo
                    # (papelera, parte inactivo) durante la pasada.
                    logger.warning(
                        "[reparto] reparto descartado recurso=%s fecha=%s: "
                        "lineas fuera del grupo %s (la siguiente pasada "
                        "lo recalcula).", p["recurso_ide"], p["fecha_int"],
                        fuera)
                    descartados += 1
                    continue
                ahora = self._ahora()
                session.add(RepartoPendienteOrm(
                    recurso_ide=int(p["recurso_ide"]),
                    fecha_int=int(p["fecha_int"]),
                    estado=REPARTO_PENDIENTE, firma=p["firma"],
                    cambios=cambios_a_json(self._enriquecer(session,
                                                            cambios)),
                    creado_at_utc=ahora, actualizado_at_utc=ahora))
                propuestos += 1
            for rid in mantenidos:
                if self._cas(session, int(rid), (REPARTO_RECHAZADO,),
                             REPARTO_MANTENIDO):
                    n_mant += 1
            session.commit()
        res = {"propuestos": propuestos, "obsoletos": obsoletos,
               "mantenidos": n_mant}
        if descartados:   # F-096 (R23): solo si hubo (la forma de F-046).
            res["descartados"] = descartados
        return res

    @staticmethod
    def _ids_fuera_del_grupo(session, ids) -> list[int]:
        """F-096 (R23): los ids de `ids_grupo` que ya no son del grupo: no
        existen, estan en la papelera o su parte no esta activo."""
        pedidos = sorted({int(i) for i in ids})
        if not pedidos:
            return []
        dentro = set(session.scalars(
            select(ParteRegistroOrm.id)
            .join(ParteDocumentOrm,
                  ParteDocumentOrm.id == ParteRegistroOrm.document_id)
            .where(ParteRegistroOrm.id.in_(pedidos))
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteDocumentOrm.is_active.is_(True))))
        return [i for i in pedidos if i not in dentro]

    def _cas(self, session, reparto_id: int, desde: tuple[str, ...],
             hasta: str) -> bool:
        """`estado` de `desde` a `hasta` solo si sigue en `desde` (sv4
        tambien lo cambia: CAS, nunca un lock de proceso)."""
        res = session.execute(
            update(RepartoPendienteOrm)
            .where(RepartoPendienteOrm.id == reparto_id,
                   RepartoPendienteOrm.estado.in_(desde))
            .values(estado=hasta, actualizado_at_utc=self._ahora()))
        return res.rowcount == 1

    @staticmethod
    def _enriquecer(session, cambios: dict) -> dict:
        """Completa cada cambio con lo que sv4 ensena y sv5 necesita y no
        viaja en la lectura del conciliador: documento, obra (ide y codigo)
        y la linea de Sigrid (`hmores_ide`) de la linea o de su base."""
        out = []
        for c in cambios.get("cambios") or []:
            c = dict(c)
            rid = c.get("registro_id") or c.get("base_registro_id")
            reg = session.get(ParteRegistroOrm, int(rid)) if rid else None
            if reg is not None:
                c.setdefault("document_id", reg.document_id)
                c.setdefault("obra_ide", reg.obra_ide)
                c.setdefault("obra_codigo", reg.obra_codigo)
                if c.get("registro_id") is not None:
                    c.setdefault("hmores_ide", reg.sigrid_hmores_ide)
            out.append(c)
        enriquecido = {"ids_grupo": list(cambios.get("ids_grupo") or []),
                       "cambios": out}
        if "foto" in cambios:   # F-096 (R22): la foto viaja tal cual.
            enriquecido["foto"] = cambios["foto"]
        return enriquecido

    def find_empleado_alias(self, nombre_leido: str | None) -> dict | None:
        """Busca un alias aprendido (nombre LEIDO -> empleado). Devuelve los
        datos del empleado o None. Usado en ingesta antes de la similitud.
        F-040 (R6): tambien `recurso_ide` (el recurso elegido en el portal;
        `ide` es None si no tiene ficha)."""
        norm = tm.normalize(nombre_leido)
        if not norm:
            return None
        with self._session_factory.create_session() as session:
            row = session.get(EmpleadoAliasOrm, norm)
            if row is None:
                return None
            return {
                "ide": row.empleado_ide,
                "codigo": row.empleado_codigo,
                "nombre": row.empleado_nombre,
                "dni": row.empleado_dni,
                "recurso_ide": row.recurso_ide,
            }

    def get_by_sha256(self, source_sha256: str) -> ExistingParte | None:
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteDocumentOrm)
                .where(ParteDocumentOrm.source_sha256 == source_sha256)
                .where(ParteDocumentOrm.is_active.is_(True))
                .limit(1)
            )
            doc = session.execute(stmt).scalar_one_or_none()
            if doc is None:
                return None
            return ExistingParte(
                document_id=doc.id,
                source_sha256=doc.source_sha256,
                registros=len(doc.registros),
            )

    def _deactivate_same_day_obra(
        self, session, parte: ParteDocumento, exclude_id: str,
        email_id: str | None = None,
    ) -> list[str]:
        """Desactiva (soft-delete) los partes ACTIVOS del MISMO dia, MISMA
        obra y MISMO trabajador. Asi reenviar el parte de un trabajador (mismo
        dia/obra) 'pisa' al anterior, pero los partes de OTROS trabajadores del
        mismo dia/obra NO se tocan (cada pagina/PDF suele ser un trabajador).

        Identidad de obra: por codigo casado si lo hay; si no, por el numero
        de obra leido. Identidad de trabajador: ide casado, DNI o nombre.
        Si no hay fecha, ni obra, ni trabajador identificable, NO se desactiva
        nada (mas seguro).

        F-084: el desactivado guarda el rastro (`sustituido_por_id` = el
        parte nuevo, `sustituido_at_utc`) sin pasar por la papelera, y si
        los dos vienen del mismo correo (`email_id` igual y no vacio) se
        avisa con un WARNING: la regla de que se sustituye no cambia."""
        fint = parte.fecha_int
        if not fint or fint <= 0:
            return []
        cod = ((parte.obra.codigo if parte.obra else None) or "").strip()
        num = (parte.obra_numero_leido or "").strip()
        if not cod and not num:
            return []
        stmt = (
            select(ParteDocumentOrm)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteDocumentOrm.id != exclude_id)
            .where(ParteDocumentOrm.fecha_int == fint)
        )
        if cod:
            stmt = stmt.where(ParteDocumentOrm.obra_codigo == cod)
        else:
            stmt = stmt.where(
                ParteDocumentOrm.obra_codigo.is_(None),
                ParteDocumentOrm.obra_numero_leido == num,
            )
        # Senales de los trabajadores del parte NUEVO.
        nuevos: set = set()
        for r in parte.registros:
            emp = r.empleado
            nuevos |= _emp_signals(
                emp.ide, emp.dni, r.trabajador_nombre_leido, emp.nombre
            )
        if not nuevos:
            return []  # parte sin trabajador identificable: no pisa nada

        ids: list[str] = []
        for old in session.execute(stmt).scalars().all():
            viejos: set = set()
            for oreg in old.registros:
                viejos |= _emp_signals(
                    oreg.empleado_ide, oreg.empleado_dni,
                    oreg.trabajador_nombre_leido, oreg.empleado_nombre,
                )
            if not nuevos & viejos:
                continue
            # F-072: en una obra agrupada la identidad incluye la entrada:
            # dos entradas del mismo dia y trabajador son dos partes.
            if parte.entrada is not None and not _misma_entrada(
                    old, parte.entrada):
                continue
            old.is_active = False   # comparten trabajador -> reemplazo
            old.sustituido_por_id = exclude_id               # F-084 R1
            old.sustituido_at_utc = datetime.now(timezone.utc).isoformat()
            if email_id and old.email_id == email_id:        # F-084 R3
                logger.warning(
                    "[parte-repo] reemplazo del mismo envio: %s sustituye a "
                    "%s (fecha_int=%s obra=%s)",
                    exclude_id, old.id, fint, cod or num,
                )
            ids.append(old.id)
        return ids

    def save_parte(
        self,
        *,
        document_id: str,
        parte: ParteDocumento,
        meta: dict[str, Any],
        context: dict[str, Any],
        raw_extraction_json: str,
        raw_context_json: str,
        review_required: bool,
        recalculo_pedido_id: str | None = None,
    ) -> None:
        email = (context or {}).get("email") or {}
        attachment = (context or {}).get("attachment") or {}
        document = (context or {}).get("document") or {}
        now_iso = datetime.now(timezone.utc).isoformat()
        obra = parte.obra

        with self._session_factory.create_session() as session:
            # Reemplazo: un PDF distinto del mismo dia y obra pisa lo anterior.
            superseded = self._deactivate_same_day_obra(
                session, parte, document_id, _as_str(email.get("id"))
            )
            if superseded:
                logger.info(
                    "[parte-repo] reemplazo: desactivados %s parte(s) previos "
                    "del mismo dia/obra (fecha_int=%s obra=%s): %s",
                    len(superseded), parte.fecha_int,
                    (parte.obra.codigo if parte.obra else None)
                    or parte.obra_numero_leido,
                    superseded,
                )
            doc = ParteDocumentOrm(
                id=document_id,
                source_filename=str(
                    document.get("filename")
                    or meta.get("source_filename")
                    or "document.bin"
                ),
                source_mime_type=str(
                    document.get("mime_type")
                    or meta.get("source_mime_type")
                    or "application/octet-stream"
                ),
                source_sha256=str(
                    document.get("sha256") or meta.get("source_sha256") or ""
                ),
                page_number=_as_int(document.get("page_number")),
                page_count=_as_int(document.get("page_count")),
                provider=_as_str(meta.get("provider")),
                model_name=_as_str(meta.get("model")),
                prompt_key=_as_str(meta.get("prompt_key")),
                schema_name=_as_str(meta.get("schema")),
                # Dia.
                fecha=parte.fecha_iso,
                fecha_int=parte.fecha_int,
                # Obra.
                obra_numero_leido=parte.obra_numero_leido,
                obra_nombre_leido=parte.obra_nombre_leido,
                obra_ide=obra.ide,
                obra_codigo=obra.codigo,
                obra_nombre=obra.nombre,
                obra_match_score=obra.score,
                obra_match_method=obra.method,
                # Empresa del parte (F-023, DA11).
                empresa_membrete=parte.empresa_membrete,
                empresa=parte.empresa,
                empresa_origen=parte.empresa_origen,
                # Responsables.
                encargado_nombre=parte.encargado_nombre,
                jefe_obra_nombre=parte.jefe_obra_nombre,
                # Firma.
                firmado=parte.firmado,
                firma_encargado=parte.firma_encargado,
                firma_jefe_obra=parte.firma_jefe_obra,
                firma_administracion=parte.firma_administracion,
                firmante_rol=parte.firmante_rol,
                firmante_nombre=parte.firmante_nombre,
                firma_confianza_pct=parte.firma_confianza_pct,
                # SharePoint.
                sharepoint_url=parte.sharepoint_url,
                sharepoint_item_id=parte.sharepoint_item_id,
                sharepoint_drive_id=parte.sharepoint_drive_id,
                # Email.
                email_id=_as_str(email.get("id")),
                email_subject=_as_str(email.get("subject")),
                email_sender=_as_str(email.get("sender")),
                email_received_datetime=_as_str(email.get("receivedDateTime")),
                source_attachment_filename=_as_str(attachment.get("name")),
                source_attachment_sha256=_as_str(attachment.get("sha256")),
                # Estado.
                review_required=review_required,
                approved=False,
                is_active=True,
                raw_extraction_json=raw_extraction_json,
                raw_context_json=raw_context_json,
                created_at_utc=now_iso,
                # F-047 (R1): el parte nuevo nace «en espera» en este mismo
                # commit; sin pedido (R2), NULL como siempre.
                recalculo_pedido_id=recalculo_pedido_id,
                recalculo_pedido_at_utc=(
                    now_iso if recalculo_pedido_id else None),
            )

            # F-072 (R14-R16): con entrada, cada linea lleva su partida y su
            # marca; sin ella, la partida la decide el conciliador.
            entrada = _campos_entrada(parte.entrada)
            for reg in parte.registros:
                emp = reg.empleado
                hora = reg.hora
                doc.registros.append(
                    ParteRegistroOrm(
                        line_index=reg.line_index,
                        empleado_line_no=reg.empleado_line_no,
                        categoria=reg.categoria,
                        trabajador_nombre_leido=reg.trabajador_nombre_leido,
                        empleado_ide=emp.ide,
                        empleado_codigo=emp.codigo,
                        empleado_nombre=emp.nombre,
                        empleado_dni=emp.dni,
                        empleado_reside=emp.reside,
                        empleado_match_score=emp.score,
                        empleado_match_method=emp.method,
                        fecha=parte.fecha_iso,
                        fecha_int=parte.fecha_int,
                        obra_codigo=obra.codigo,
                        obra_nombre=obra.nombre,
                        obra_ide=obra.ide,
                        tipo_hora=reg.tipo_hora,
                        es_incidencia=reg.es_incidencia,
                        incidencia_codigo=reg.incidencia.codigo,
                        incidencia_texto=reg.incidencia.texto_leido,
                        incidencia_dias=reg.incidencia.dias,
                        horas=reg.horas,
                        horas_extra_leidas=reg.horas_extra_leidas,
                        partida=reg.partida,
                        hora_ide=hora.ide,
                        hora_codigo=hora.codigo,
                        hora_descripcion=hora.descripcion,
                        hora_ext=hora.ext,
                        hora_precio_coste=hora.pre,
                        hora_precio_nomina=hora.prenom,
                        hora_match_method=hora.method,
                        confianza_pct=reg.confianza_pct,
                        **entrada,
                    )
                )

            session.add(doc)
            session.commit()

        logger.info(
            "[parte-repo] guardado document_id=%s fecha=%s registros=%s",
            document_id, parte.fecha_iso, len(parte.registros),
        )


def _misma_entrada(doc: ParteDocumentOrm, entrada: EntradaPartida) -> bool:
    """F-072: alguna linea del documento lleva esa entrada (partida y
    marca)."""
    return any(r.partida_ide == entrada.ide
               and r.partida_match_method == entrada.tipo
               for r in doc.registros)


def _campos_entrada(entrada: EntradaPartida | None) -> dict[str, Any]:
    """F-072: los `partida_*` de las lineas de una entrada (vacio sin ella)."""
    if entrada is None:
        return {}
    return {
        "partida_ide": entrada.ide,
        "partida_cod": entrada.cod,
        "partida_res": entrada.res,
        "partida_capitulo": entrada.capitulo,
        "partida_match_method": entrada.tipo,
        "partida_match_score": 1.0,
    }


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
