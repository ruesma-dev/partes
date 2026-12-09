# tests/test_f080_juntar_lineas.py
"""F-080 · La ingesta junta en una línea las del mismo recurso, día, tipo,
código de hora, obra y MISMA partida (casada igual o, sin casar, la misma
partida leída). Dos partidas distintas son dos líneas (caso Porsan).

Sin red: Sigrid en memoria (`f072_comun`).
"""
from __future__ import annotations

from application.pipelines.persist_parte_pipeline import PersistPartePipeline
from application.services.parte_normalizer import ParteNormalizer
from application.services.partida_conciliador import PartidaConciliador
from domain.models.parte_records import IncidenciaInfo, RegistroNormalizado
from tests import f072_comun as c

ANA = ("ANA UNO", c.DNI_A)

PRESU_578 = [c._p(5780, 0, "CD", res="COSTES DIRECTOS"),
             c._p(5781, 5780, "01.01", res="UNO UNO"),
             c._p(5782, 5780, "01.02", res="UNO DOS")]


class _RepoPartidas:
    def fetch_registros_para_partida(self):
        return []

    def apply_partida_matches(self, updates):
        return len(updates)


def _pipe(lookup=None, *, conciliador=True):
    lookup = lookup or c.LookupF072(
        presupuestos={**c.PRESUPUESTOS, 578: PRESU_578})
    concil = (PartidaConciliador(repository=_RepoPartidas(), lookup=lookup,
                                 ajustes=c.AJUSTES) if conciliador else None)
    from application.services.entrada_agrupada import ResolutorEntradas
    return PersistPartePipeline(
        repository=c.RepoF072(), normalizer=ParteNormalizer(),
        matcher_provider=c.proveedor(lookup), partida_conciliador=concil,
        entradas=ResolutorEntradas(lookup=lookup, ajustes=c.AJUSTES))


def _parte(obra, *lineas):
    """`lineas`: (horas, partida_leida[, tipo_hora[, extra_leidas]])."""
    p = c.parte(obra, *([ANA] * len(lineas)))
    for r, ln in zip(p.registros, lineas):
        r.horas, r.partida = ln[0], ln[1]
        if len(ln) > 2:
            r.tipo_hora = ln[2]
        if len(ln) > 3:
            r.horas_extra_leidas = ln[3]
    return p


def _juntar(p, **kw):
    pipe = _pipe(**kw)
    pipe._match(p)
    pipe._juntar_lineas_safely(p)
    return [(r.line_index, r.horas, r.partida) for r in p.registros]


# ------------------------------ se juntan ------------------------------ #

def test_f080_a1_misma_partida_leida_equivalente_se_juntan():
    p = _parte("0578", (4.0, "01.01"), (4.0, "1-1"))
    assert _juntar(p) == [(0, 8.0, "01.01")]


def test_f080_a1_sin_partida_leida_en_ninguna_se_juntan():
    # Sin presupuesto: las dos quedan `sin` y sin leída: la misma partida.
    p = _parte("0654", (4.0, None), (3.5, None))
    assert _juntar(p) == [(0, 7.5, None)]


def test_f080_a1_misma_leida_no_encontrada_se_juntan():
    p = _parte("0654", (4.0, "01.01"), (4.0, "01.01"))
    assert _juntar(p) == [(0, 8.0, "01.01")]


def test_f080_a1_casadas_a_la_misma_partida_por_prefijo():
    presu = [c._p(5780, 0, "CD"), c._p(5781, 5780, "03.09.01")]
    lookup = c.LookupF072(presupuestos={**c.PRESUPUESTOS, 578: presu})
    p = _parte("0578", (4.0, "03.09"), (2.0, "03.09.01"))
    assert _juntar(p, lookup=lookup) == [(0, 6.0, "03.09")]


def test_f080_a1_suma_horas_extra_leidas_y_extras_negativas():
    p = _parte("0654", (4.0, None, "normal", 1.0), (4.0, None, "normal", 0.5),
               (-1.0, None, "extra"), (-1.0, None, "extra"))
    _juntar(p)
    assert [(r.line_index, r.tipo_hora, r.horas, r.horas_extra_leidas)
            for r in p.registros] == [(0, "normal", 8.0, 1.5),
                                      (2, "extra", -2.0, None)]


def test_f080_a1_entrada_f072_se_juntan():
    p = _parte("V-29", (4.0, None), (4.0, "77"))
    assert _juntar(p) == [(0, 8.0, None)]


def test_f080_conserva_la_primera_y_el_orden():
    p = _parte("0578", (2.0, "01.02"), (4.0, "01.01"), (1.0, "1.2"))
    assert _juntar(p) == [(0, 3.0, "01.02"), (1, 4.0, "01.01")]


# ---------------------------- no se juntan ----------------------------- #

def test_f080_a2_porsan_sin_presupuesto_dos_partidas_dos_lineas():
    """Caso Porsan (0692, 20/11): 01-01 y 01-02 en obra sin presupuesto."""
    p = _parte("0654", (4.0, "01-01"), (4.0, "01-02"),
               (-1.0, "01-01", "extra"), (-1.0, "01-02", "extra"))
    assert _juntar(p) == [(0, 4.0, "01-01"), (1, 4.0, "01-02"),
                          (2, -1.0, "01-01"), (3, -1.0, "01-02")]


def test_f080_a2_partidas_casadas_distintas_no():
    p = _parte("0578", (4.0, "01.01"), (4.0, "01.02"))
    assert len(_juntar(p)) == 2


def test_f080_a2_una_con_partida_otra_sin_no():
    p = _parte("0654", (4.0, "01.01"), (4.0, None))
    assert len(_juntar(p)) == 2


def test_f080_a2_distinto_tipo_hora_no():
    p = _parte("0654", (4.0, None, "normal"), (-1.0, None, "extra"))
    assert len(_juntar(p)) == 2


def test_f080_distinto_recurso_no():
    p = c.parte("0654", ANA, ("BEA VEINTIOCHO", c.DNI_B))
    pipe = _pipe()
    pipe._match(p)
    pipe._juntar_lineas_safely(p)
    assert len(p.registros) == 2


def test_f080_incidencias_no():
    p = _parte("0654", (1.0, None), (1.0, None))
    for r in p.registros:
        r.es_incidencia, r.tipo_hora = True, "V"
        r.incidencia = IncidenciaInfo(codigo="V", dias=1.0)
    _juntar(p)
    assert len(p.registros) == 2


def test_f080_sin_obra_no():
    p = _parte("9999", (4.0, None), (4.0, None))
    assert len(_juntar(p)) == 2


def test_f080_presupuesto_ilegible_no():
    lookup = c.LookupF072(error=RuntimeError("sigrid caido"))
    p = _parte("0578", (4.0, "01.01"), (4.0, "01.01"))
    assert len(_juntar(p, lookup=lookup)) == 2


def test_f080_sin_conciliador_no():
    p = _parte("0654", (4.0, None), (4.0, None))
    assert len(_juntar(p, conciliador=False)) == 2


def test_f080_suma_cero_no():
    p = _parte("0654", (2.0, None), (-2.0, None))
    assert len(_juntar(p)) == 2


def test_f080_horas_none_no():
    p = _parte("0654", (None, None), (4.0, None))
    assert len(_juntar(p)) == 2


# ------------------------- guarda del refactor -------------------------- #

def test_f080_casar_igual_que_conciliar_todos():
    regs = [{"registro_id": i, "obra_ide": o, "obra_codigo": oc,
             "categoria": "PEON", "nombre": "ANA UNO",
             "partida_match_method": m, "partida_leida": le}
            for i, (o, oc, m, le) in enumerate([
                (578, "0578", None, "01.01"), (578, "0578", None, "9"),
                (578, "0578", "manual", None), (9101, "VAR", None, "29"),
                (None, None, None, None), (578, "0578", None, None)])]
    lookup = c.LookupF072(presupuestos={**c.PRESUPUESTOS, 578: PRESU_578})

    class Repo(_RepoPartidas):
        updates: list = []

        def fetch_registros_para_partida(self):
            return list(regs)

        def apply_partida_matches(self, updates):
            Repo.updates = list(updates)
            return len(updates)

    concil = PartidaConciliador(repository=Repo(), lookup=lookup,
                                ajustes=c.AJUSTES)
    res = concil.conciliar_todos()
    assert concil.casar(regs) == Repo.updates
    assert res["casados"] == 1 and res["registros"] == 6


# ---------------- nombre que se pasa a `casar` (mutación) --------------- #

def test_f080_casar_recibe_nombre_de_sigrid_o_el_leido():
    """`casar` elige partida por categoría o nombre: debe recibir el mismo
    nombre que `fetch_registros_para_partida` (`emp_nom or leido`), o la
    partida anticipada diverge de la conciliación posterior en BD."""
    recibidos: list = []

    class _Espia:
        def casar(self, regs):
            recibidos.extend(regs)
            return []

    p = c.parte("0654", ("ANA U.", c.DNI_A), ("PEPE SIN FICHA", "00000000T"))
    pipe = _pipe()
    pipe._partida_conciliador = _Espia()
    pipe._match(p)
    assert p.registros[0].empleado.nombre == "ANA UNO"
    assert p.registros[1].empleado.nombre is None
    pipe._juntar_lineas_safely(p)
    assert [r["nombre"] for r in recibidos] == ["ANA UNO", "PEPE SIN FICHA"]
