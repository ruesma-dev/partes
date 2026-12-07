# tests/test_f086_coherencia.py
"""F-086 · parte A: el tipo de una línea sigue a su código (sv4).

- R1, R2: `conversion_clase.incoherencia` (puro) y el punto fijo con
  `decidir`.
- R3, R4: las vistas de obra, de trabajador y de parte (aviso, marca de
  fila y desplegable sin opción elegida).
- R5–R9: `POST /api/registros/corregir-clase` sobre SQLite en memoria y una
  cola doble: conversión, 400/422, saltadas, deshacer y recálculo.
- R11: el `GET` de las vistas no escribe y el payload de aprobación de una
  línea coherente no cambia.

Sin red ni PostgreSQL. Datos SINTÉTICOS (obra 0100, recurso 501).
"""
from __future__ import annotations

import json
import logging
import re

import pytest
from application.services import conversion_clase
from application.services.conversion_clase import (
    MOTIVO_CIZ_NO_SE_ELIGE,
    decidir,
    motivo_sin_letra,
)
from config.settings import Settings
from fastapi.testclient import TestClient
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    UndoLogOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository
from infrastructure.persistencia.recalculo_publisher import (
    MOTIVO_CODIGO_INCIDENCIA,
    MOTIVO_DESHACER_CODIGO_INCIDENCIA,
)
from interface_adapters.web import app as app_mod
from interface_adapters.web.app import build_app
from tests.dobles import FabricaSesionSqlite, sembrar_parte
from tests.test_f025_deteccion import TABLA
from tests.test_f042_recalculo_fecha import ColaFake
from tests.test_f085_conversion import SigridConCi

# ============================ R1 · puro ============================== #


def _inc(codigo, *, es_inc=False, letra=None, tipo="normal", tabla=TABLA):
    return conversion_clase.incoherencia(
        es_incidencia=es_inc, incidencia_codigo=letra, tipo_hora=tipo,
        hora_codigo=codigo, tabla=tabla)


@pytest.mark.parametrize("codigo, tipo_hora", [
    ("CIA", "normal"), (" cia ", "extra"), ("CIV", "normal")])
def test_f086_r1_a_incidencia_convertible(codigo, tipo_hora) -> None:
    inc = _inc(codigo, tipo=tipo_hora)
    assert inc.tipo == "a_incidencia" and inc.convertible is True
    letra = "AT" if "a" in codigo.lower() else "V"
    cod = codigo.strip().upper()
    assert inc.texto == (f"Código de incidencia ({cod}) en una línea de "
                         f"horas: pasa a incidencia {letra}")


def test_f086_r1_fin_avisa() -> None:
    inc = _inc("CIZ")
    assert (inc.tipo, inc.convertible, inc.texto) == (
        "fin", False, MOTIVO_CIZ_NO_SE_ELIGE)


@pytest.mark.parametrize("codigo, tabla", [("CIQ", TABLA), ("CIA", None)])
def test_f086_r1_sin_letra_avisa(codigo, tabla) -> None:
    inc = _inc(codigo, tabla=tabla)
    assert (inc.tipo, inc.convertible, inc.texto) == (
        "sin_letra", False, motivo_sin_letra(codigo))


def test_f086_r1_otra_letra_avisa() -> None:
    inc = _inc("CIV", es_inc=True, letra="AT", tipo="AT")
    assert (inc.tipo, inc.convertible) == ("otra_letra", False)
    assert inc.texto == ("El código CIV es de la incidencia V, no de AT: "
                         "elige el código")


@pytest.mark.parametrize("codigo", ["HL01", "HEOF", " hecap ", "HENC"])
def test_f086_r1_horas_en_incidencia_avisa(codigo) -> None:
    inc = _inc(codigo, es_inc=True, letra="AT", tipo="AT")
    assert (inc.tipo, inc.convertible) == ("horas_en_incidencia", False)
    assert inc.texto == (f"Incidencia con un código de horas "
                         f"({codigo.strip().upper()}): elige el código")


@pytest.mark.parametrize("kw", [
    dict(codigo=None), dict(codigo=""), dict(codigo="   "),
    dict(codigo="HL01"), dict(codigo="HEOF", tipo="extra"),
    dict(codigo="HL01", tipo="extra"),          # F-066: no es de F-086
    dict(codigo=None, es_inc=True, letra="V", tipo="V"),
    dict(codigo="CIV", es_inc=True, letra="V", tipo="V"),
    dict(codigo=" civ ", es_inc=True, letra=" v ", tipo="V"),
    dict(codigo="CIZ", es_inc=True, letra="V", tipo="V"),   # fin de racha
    dict(codigo="CIQ", es_inc=True, letra="V", tipo="V"),   # sin letra
])
def test_f086_r1_coherentes(kw) -> None:
    assert _inc(kw.pop("codigo"), **kw) is None


def test_f086_r1_sin_datos_personales_e_inmutable() -> None:
    import dataclasses
    inc = _inc("CIA")
    assert set(f.name for f in dataclasses.fields(inc)) == {
        "tipo", "convertible", "texto"}
    with pytest.raises(dataclasses.FrozenInstanceError):
        inc.convertible = False   # type: ignore[misc]


def test_f086_r1_tipos_convertibles_d2() -> None:
    assert conversion_clase.TIPOS_CONVERTIBLES == ("a_incidencia",)


#: El test de fuente de R1 («es CI*» solo con `clase_hora.py`) es el de
#: F-085 ampliado: `test_f085_r1_incoherencia_decide_con_clase_hora`.


# ========================= R2 · punto fijo ========================== #

@pytest.mark.parametrize("codigo, tipo", [
    ("CIA", "normal"), ("CIV", "extra"), (" cie ", "normal"),
    ("CIP", "normal"), ("CIF", "normal"), ("CIH", "normal"),
    ("CIM", "normal")])
def test_f086_r2_punto_fijo(codigo, tipo) -> None:
    inc = _inc(codigo, tipo=tipo)
    assert inc is not None and inc.convertible
    clase = decidir(es_incidencia=False, incidencia_codigo=None,
                    tipo_hora=tipo, codigo=codigo, tabla=TABLA)
    assert clase.cambia and clase.error is None
    assert _inc(codigo, es_inc=clase.es_incidencia,
                letra=clase.incidencia_codigo,
                tipo=clase.tipo_hora) is None


# ===================== R5–R9 · repositorio y endpoint ================== #

def _fila(fabrica, rid: int) -> dict:
    with fabrica.create_session() as s:
        r = s.get(ParteRegistroOrm, rid)
        return {c.name: getattr(r, c.name)
                for c in ParteRegistroOrm.__table__.columns}


def _poner(fabrica, rid: int, **valores) -> None:
    with fabrica.create_session() as s:
        r = s.get(ParteRegistroOrm, rid)
        for k, v in valores.items():
            setattr(r, k, v)
        s.commit()


def _con_cia(fabrica, rid: int, **extra) -> None:
    """Una línea de horas con un CI* con letra (el caso 0678)."""
    _poner(fabrica, rid, hora_codigo="CIA", hora_ide=20,
           hora_descripcion="INCIDENCIA ACCIDENTE",
           hora_match_method="manual", **extra)


def _entradas(fabrica) -> list[tuple[str, str]]:
    with fabrica.create_session() as s:
        return [(u.action, u.description)
                for u in s.query(UndoLogOrm).order_by(UndoLogOrm.id)]


def _sembrar_mezcla(fabrica) -> list[int]:
    """0: CIA (convertible) · 1: coherente · 2: CIV (convertible) ·
    3: CIZ (fin, avisa) · 4: incidencia con HL01 (avisa) ·
    5: CIA en la papelera · 6: CIA registrada (congelada)."""
    ids = sembrar_parte(fabrica, [
        {"tipo": "normal"}, {"tipo": "normal"},
        {"tipo": "extra", "horas": 2.0}, {"tipo": "normal"},
        {"tipo": "normal"}, {"tipo": "normal", "borrada": True},
        {"tipo": "normal", "estado": "registrado"},
    ], document_id="doc-a")
    _con_cia(fabrica, ids[0], horas_orig=10.0)
    _poner(fabrica, ids[2], hora_codigo="CIV", hora_ide=21, extra_auto=True)
    _poner(fabrica, ids[3], hora_codigo="CIZ", hora_ide=22)
    _poner(fabrica, ids[4], es_incidencia=True, tipo_hora="AT",
           incidencia_codigo="AT", horas=None)
    _con_cia(fabrica, ids[5])
    _con_cia(fabrica, ids[6])
    return ids


@pytest.fixture
def portal(monkeypatch):
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    monkeypatch.delenv("INCIDENCIAS_PATH", raising=False)
    monkeypatch.delenv("COLA_PERSISTENCIA", raising=False)
    monkeypatch.setenv("SIGRID_API_BASE_URL", "http://sigrid.invalid")
    monkeypatch.setenv("SIGRID_API_FUNCTION_KEY", "clave-de-prueba")
    monkeypatch.setenv("SIGRID_API_DATABASE", "ruesma_rep")
    monkeypatch.setattr(app_mod, "SigridLookupClient", SigridConCi)

    def montar(sembrar, *, cola=None, sin_cola=False):
        fabrica = FabricaSesionSqlite()
        ids = sembrar(fabrica)
        cola = None if sin_cola else (cola or ColaFake())
        app = build_app(Settings(_env_file=None),
                        repository=ParteReviewRepository(fabrica),
                        cola_cliente=cola)
        return TestClient(app), fabrica, ids, cola

    return montar


def _post(cliente, cuerpo):
    return cliente.post("/api/registros/corregir-clase", json=cuerpo,
                        headers={"X-MS-CLIENT-PRINCIPAL-NAME": "rev@x.es"})


def test_f086_r5_convierte_las_convertibles(portal) -> None:
    cliente, fabrica, ids, _cola = portal(_sembrar_mezcla)
    antes = {i: _fila(fabrica, i) for i in ids}
    r = _post(cliente, {"registro_ids": [ids[0], ids[2]]})
    assert r.status_code == 200, r.text
    assert r.json()["convertidas"] == [ids[0], ids[2]]
    for rid, letra in ((ids[0], "AT"), (ids[2], "V")):
        fila = _fila(fabrica, rid)
        assert (fila["es_incidencia"], fila["tipo_hora"],
                fila["incidencia_codigo"], fila["horas"],
                fila["horas_orig"], fila["extra_auto"]) == (
            True, letra, letra, None, None, False)
        for c in ("hora_ide", "hora_codigo", "hora_descripcion",
                  "hora_ext", "hora_precio_coste", "hora_precio_nomina",
                  "hora_match_method", "partida_cod", "recurso_ide",
                  "fecha_int", "document_id", "sigrid_estado"):
            assert fila[c] == antes[rid][c], c


def test_f086_r5_usa_for_update() -> None:
    import inspect
    fuente = inspect.getsource(ParteReviewRepository.corregir_clase)
    assert ".with_for_update()" in fuente
    assert fuente.count("create_session()") == 1     # una transacción


@pytest.mark.parametrize("cuerpo", [
    None, [], {}, {"registro_ids": []}, {"registro_ids": "1"},
    {"registro_ids": [1, "2"]}, {"registro_ids": [1.5]},
    {"registro_ids": [True]}, {"registro_ids": None}, {"otro": [1]}])
def test_f086_r6_cuerpo_invalido_400(portal, cuerpo) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_mezcla)
    antes = {i: _fila(fabrica, i) for i in ids}
    r = _post(cliente, cuerpo)
    assert r.status_code == 400, r.text
    assert {i: _fila(fabrica, i) for i in ids} == antes
    assert _entradas(fabrica) == [] and cola.enviados == []


def test_f086_r6_mas_del_limite_422(portal) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_mezcla)
    assert app_mod.LIMITE_CORREGIR_CLASE == 500
    antes = {i: _fila(fabrica, i) for i in ids}
    r = _post(cliente, {"registro_ids": [ids[0]] + list(range(10_000,
                                                              10_500))})
    assert r.status_code == 422, r.text
    assert {i: _fila(fabrica, i) for i in ids} == antes
    assert _entradas(fabrica) == [] and cola.enviados == []
    # Justo en el límite, sí.
    r = _post(cliente, {"registro_ids": [ids[0]] + list(range(10_000,
                                                              10_499))})
    assert r.status_code == 200 and r.json()["convertidas"] == [ids[0]]


def test_f086_r7_saltadas_con_su_motivo(portal) -> None:
    from application.services.seguimiento_recalculo import (
        MOTIVO_RECALCULANDO,
    )

    def sembrar(fabrica):
        ids = _sembrar_mezcla(fabrica)
        espera = sembrar_parte(fabrica, [{"tipo": "normal"}],
                               document_id="doc-espera",
                               fecha="2026-03-03")
        _con_cia(fabrica, espera[0])
        with fabrica.create_session() as s:
            doc = s.get(ParteDocumentOrm, "doc-espera")
            doc.recalculo_pedido_id = "p-1"
            doc.recalculo_pedido_at_utc = "2099-01-01T00:00:00+00:00"
            s.commit()
        return ids + espera
    cliente, fabrica, ids, cola = portal(sembrar)
    antes = {i: _fila(fabrica, i) for i in ids}
    r = _post(cliente, {"registro_ids": [999_999] + ids[1:]})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["convertidas"] == [ids[2]]
    saltadas = cuerpo["saltadas"]
    assert saltadas[str(999_999)] == "no existe"
    assert saltadas[str(ids[1])] == "ya es coherente"
    assert saltadas[str(ids[3])] == MOTIVO_CIZ_NO_SE_ELIGE
    assert saltadas[str(ids[4])] == (
        "Incidencia con un código de horas (HL01): elige el código")
    assert saltadas[str(ids[5])] == "en la papelera"
    assert "registr" in saltadas[str(ids[6])].lower()
    assert saltadas[str(ids[7])] == MOTIVO_RECALCULANDO
    assert str(ids[2]) not in saltadas
    for i in ids:
        if i != ids[2]:
            assert _fila(fabrica, i) == antes[i], i


def test_f086_r7_parte_en_la_papelera(portal) -> None:
    def sembrar(fabrica):
        ids = sembrar_parte(fabrica, [{"tipo": "normal"}],
                            doc_en_papelera=True)
        _con_cia(fabrica, ids[0])
        return ids
    cliente, fabrica, ids, _cola = portal(sembrar)
    r = _post(cliente, {"registro_ids": ids})
    assert r.json()["saltadas"] == {str(ids[0]): "en la papelera"}
    assert _fila(fabrica, ids[0])["es_incidencia"] is False


def test_f086_r8_una_entrada_de_deshacer(portal) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_mezcla)
    antes = {i: _fila(fabrica, i) for i in ids}
    assert _post(cliente, {"registro_ids": ids}).json()["convertidas"] == [
        ids[0], ids[2]]
    assert _entradas(fabrica) == [(
        "registro_clase",
        "Corregir el tipo por el código (automático) · 2 línea(s)")]
    # sv3 daría el recálculo por terminado.
    with fabrica.create_session() as s:
        s.get(ParteDocumentOrm, "doc-a").recalculo_pedido_id = None
        s.commit()
    cola.enviados.clear()
    r = cliente.post("/api/undo")
    assert r.status_code == 200, r.text
    assert r.json()["action"] == "registro_clase"
    assert r.json()["recalculo"] == "pedido"
    for i in ids:
        assert _fila(fabrica, i) == antes[i], i
    (msg,) = [p for _q, p in cola.enviados]
    assert msg["motivo"] == MOTIVO_DESHACER_CODIGO_INCIDENCIA


def test_f086_r8_sin_conversiones_sin_entrada(portal) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_mezcla)
    r = _post(cliente, {"registro_ids": [ids[1], ids[3], ids[4]]})
    assert r.status_code == 200
    assert r.json()["convertidas"] == [] and r.json()["recalculo"] is None
    assert _entradas(fabrica) == [] and cola.enviados == []


def _sembrar_dos_obras(fabrica) -> list[int]:
    ids = _sembrar_mezcla(fabrica)
    sembrar_parte(fabrica, [{"tipo": "normal"}], document_id="doc-b",
                  obra_ide=20, obra_codigo="0200")
    sembrar_parte(fabrica, [{"tipo": "normal"}], document_id="doc-c",
                  fecha="2026-03-09")
    return ids


def test_f086_r9_un_recalculo_compartido(portal, caplog) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_dos_obras)
    with caplog.at_level(logging.INFO):
        r = _post(cliente, {"registro_ids": [ids[0], ids[2]]})
    cuerpo = r.json()
    assert set(cuerpo) == {"ok", "convertidas", "saltadas", "recalculo"}
    assert cuerpo["ok"] is True and cuerpo["recalculo"] == "pedido"
    (msg,) = [p for _q, p in cola.enviados]
    assert msg["motivo"] == MOTIVO_CODIGO_INCIDENCIA
    assert msg["document_id"] == "doc-a"
    with fabrica.create_session() as s:
        pedidos = {d: s.get(ParteDocumentOrm, d).recalculo_pedido_id
                   for d in ("doc-a", "doc-b", "doc-c")}
    assert pedidos["doc-a"] == pedidos["doc-b"] is not None
    assert pedidos["doc-c"] is None
    (linea,) = [m.getMessage() for m in caplog.records
                if "[clase] correccion automatica" in m.getMessage()]
    assert str(ids[0]) in linea and "doc-a" in linea and "doc-b" in linea
    assert "Pepe" not in linea and "12345678Z" not in linea


def test_f086_r9_cola_caida_lo_convertido_queda(portal) -> None:
    cliente, fabrica, ids, _cola = portal(
        _sembrar_mezcla, cola=ColaFake(error=RuntimeError("cola caida")))
    r = _post(cliente, {"registro_ids": [ids[0]]})
    assert r.status_code == 200 and r.json()["recalculo"] == "fallo"
    assert _fila(fabrica, ids[0])["es_incidencia"] is True


def test_f086_r9_sin_cola(portal) -> None:
    cliente, fabrica, ids, _cola = portal(_sembrar_mezcla, sin_cola=True)
    r = _post(cliente, {"registro_ids": [ids[0]]})
    assert r.status_code == 200 and r.json()["recalculo"] == "sin_cola"


# ========================= R3, R4, R11 · vistas ======================= #

VISTAS = {
    "obra": "/obras/obr-10?period=2026-03&modo=natural",
    "trabajador": "/trabajadores/rec-501?period=2026-03&modo=natural",
    "parte": "/partes/doc-a",
}


def _tr(html: str, rid: int) -> str:
    m = re.search(r'<tr data-registro-id="%d".*?</tr>' % rid, html,
                  re.DOTALL)
    assert m, rid
    return m.group(0)


def _apertura(tr: str) -> str:
    return tr.split(">", 1)[0]


@pytest.mark.parametrize("vista", sorted(VISTAS))
def test_f086_r3_aviso_y_marca(portal, vista) -> None:
    cliente, _f, ids, _c = portal(_sembrar_mezcla)
    html = cliente.get(VISTAS[vista]).text
    assert 'id="clase-aviso"' in html
    convertible = _tr(html, ids[0])
    assert 'data-clase-corregir="1"' in _apertura(convertible)
    assert ('<span class="badge warn clase-aviso" title="Código de '
            'incidencia (CIA) en una línea de horas: pasa a incidencia AT">'
            '⚠ tipo ≠ código</span>') in convertible
    # Avisa, pero no se corrige sola: sin marca.
    for idx, texto in ((3, MOTIVO_CIZ_NO_SE_ELIGE), (4, (
            "Incidencia con un código de horas (HL01): elige el código"))):
        tr = _tr(html, ids[idx])
        assert "data-clase-corregir" not in _apertura(tr)
        assert f'title="{texto}">⚠ tipo ≠ código</span>' in tr
    # Congelada: avisa, pero no se marca.
    congelada = _tr(html, ids[6])
    assert "⚠ tipo ≠ código" in congelada
    assert "data-clase-corregir" not in _apertura(congelada)


@pytest.mark.parametrize("vista", sorted(VISTAS))
def test_f086_r3_coherente_no_cambia(portal, vista) -> None:
    cliente, _f, ids, _c = portal(_sembrar_mezcla)
    html = cliente.get(VISTAS[vista]).text
    tr = _tr(html, ids[1])
    assert "clase-aviso" not in tr and "data-clase-corregir" not in tr
    assert "tipo ≠ código" not in tr
    assert 'data-current="1"' in tr
    assert '<option value="">— sin asignar —</option>' in tr
    assert "elige de nuevo" not in tr


@pytest.mark.parametrize("vista", sorted(VISTAS))
def test_f086_r4_desplegable_sin_opcion_elegida(portal, vista) -> None:
    cliente, _f, ids, _c = portal(_sembrar_mezcla)
    html = cliente.get(VISTAS[vista]).text
    for idx, cod in ((0, "CIA"), (3, "CIZ"), (4, "HL01")):
        tr = _tr(html, ids[idx])
        assert 'data-current=""' in tr, idx
        assert ('<option value="">— elige de nuevo el código (ahora '
                f'{cod}) —</option>') in tr, idx
    # La congelada (incoherente) sigue como hoy.
    congelada = _tr(html, ids[6])
    assert 'data-current="20"' in congelada
    assert "— sin asignar —" in congelada


@pytest.mark.parametrize("vista", sorted(VISTAS))
def test_f086_r11_get_no_escribe(portal, vista) -> None:
    cliente, fabrica, ids, cola = portal(_sembrar_mezcla)
    antes = {i: _fila(fabrica, i) for i in ids}
    assert cliente.get(VISTAS[vista]).status_code == 200
    assert {i: _fila(fabrica, i) for i in ids} == antes
    assert _entradas(fabrica) == [] and cola.enviados == []
    with fabrica.create_session() as s:
        assert s.get(ParteDocumentOrm, "doc-a").recalculo_pedido_id is None


#: R11: lo que `lineas_para_registro` da a dos líneas coherentes en la base
#: de la rama (79ec438), medido antes de tocar nada.
LINEAS_BASE = json.loads("""[
{"candef": 8.0, "ciz_mismo_dia": false, "dni": "12345678Z",
 "es_incidencia": false, "fecha_int": 20260302, "hora_codigo": "HL01",
 "hora_ide": 1, "horas": 8.0, "incidencia_codigo": null,
 "incidencia_rol": null, "nombre": "Pepe Perez", "partida_cod": "01.01",
 "partida_ide": null, "racha_registro_ids": [], "recurso_ide": 501,
 "registro_id": 1, "tipo_hora": "normal"},
{"candef": 8.0, "ciz_mismo_dia": false, "dni": "12345678Z",
 "es_incidencia": false, "fecha_int": 20260302, "hora_codigo": "HL01",
 "hora_ide": 1, "horas": 2.0, "incidencia_codigo": null,
 "incidencia_rol": null, "nombre": "Pepe Perez", "partida_cod": null,
 "partida_ide": null, "racha_registro_ids": [], "recurso_ide": 501,
 "registro_id": 2, "tipo_hora": "extra"}]""")


def test_f086_r11_payload_de_aprobacion_coherente_no_cambia() -> None:
    fabrica = FabricaSesionSqlite()
    ids = sembrar_parte(fabrica, [{"tipo": "normal", "partida_cod": "01.01"},
                                  {"tipo": "extra", "horas": 2.0}],
                        document_id="doc-c")
    datos = ParteReviewRepository(fabrica).lineas_para_registro(
        ids, incidencias=TABLA, mover_ciz=True)
    assert json.loads(json.dumps(datos["lineas"], default=str)) == \
        LINEAS_BASE


# ================================ R23 ================================== #

def test_f086_r23_architecture_lo_nombra() -> None:
    from pathlib import Path
    texto = (Path(__file__).resolve().parents[3] / "docs" /
             "ARCHITECTURE.md").read_text(encoding="utf-8")
    plano = " ".join(texto.split())
    tres = plano[plano.index("3. **Horas extra solo con código HE%**"):
                 plano.index("4. **Incidencias sin horas**")]
    assert "`conversion_clase.incoherencia`" in tres
    assert "`POST /api/registros/corregir-clase`" in tres
    diez = plano[plano.index("10. **Congelación de lo aprobado"):
                 plano.index("11. **Identidad del portal")]
    assert "«Aprobar seleccionadas»" in diez
    assert "`borrado_sigrid` visibles (`incluir_borradas`" in diez


def test_f086_r9_convertible_sin_recurso_no_anade_par() -> None:
    """T12 (superviviente 9 de la mutación): una línea convertible sin
    recurso (ni `recurso_ide` ni `empleado_reside`) se convierte igual,
    pero no aporta ningún par (recurso, fecha) al recálculo; su documento
    sí consta en `documentos`. Con `recurso or fecha_int` reventaría en
    `int(None)`."""
    fabrica = FabricaSesionSqlite()
    (rid,) = sembrar_parte(fabrica, [{"tipo": "normal"}],
                           document_id="doc-sin-recurso")
    _con_cia(fabrica, rid, recurso_ide=None, empleado_reside=None)
    res = ParteReviewRepository(fabrica).corregir_clase(
        [rid], incidencias=TABLA)
    assert res.convertidas == [rid]
    assert res.pares == []
    assert res.documentos == ["doc-sin-recurso"]
    assert _fila(fabrica, rid)["es_incidencia"] is True
