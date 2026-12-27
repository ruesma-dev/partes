# application/services/papelera_filtros.py
"""F-091 · Filtros de la papelera y su revalidación al vaciar.

La papelera (`/papelera`) se filtra en el servidor por obra, fecha,
trabajador, tipo y quién lo borró (D1, D6). «Vaciar» manda los elementos
pintados con su firma y los filtros aplicados, y el repositorio vuelve a
comprobar cada uno con ESTAS mismas funciones (D4): la regla del filtro se
escribe una sola vez.

Módulo PURO (ni BBDD, ni ORM, ni FastAPI). Las filas que recibe
`opciones` son los diccionarios de `ParteReviewRepository.list_papelera`.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

#: D3: elementos (partes + líneas sueltas) por vaciado, como F-022.
MAX_IDS_VACIAR = 5000

#: Clave de obra de lo que no tiene obra (la de `obra_key_for_registro`).
SIN_OBRA = "sin-obra"

#: Clave de «quién lo borró» cuando `deleted_by` es NULL o vacío.
SIN_DATO = "sin-dato"

#: Clave del tipo de hora ordinario (`tipo_hora` NULL incluido).
TIPO_NORMAL = "normal"

#: Largo máximo de un valor de filtro (R9).
MAX_LARGO_VALOR = 200

#: Los parámetros de la URL y del cuerpo de «Vaciar», en este orden.
CAMPOS = ("obra", "desde", "hasta", "trabajador", "tipo", "borrado_por")

_ETIQUETA_SIN_OBRA = "Sin obra"
_ETIQUETA_SIN_DATO = "(sin dato)"
_ETIQUETAS_TIPO = {TIPO_NORMAL: "Ordinaria", "extra": "Extra"}
_RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


class FiltroNoValido(ValueError):
    """Un parámetro de filtro no válido (R9, R19), con el motivo legible."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


@dataclass(frozen=True)
class FiltroPapelera:
    """Los seis filtros; `None` no filtra."""

    obra: str | None = None
    desde: str | None = None
    hasta: str | None = None
    trabajador: str | None = None
    tipo: str | None = None
    borrado_por: str | None = None

    @property
    def activo(self) -> bool:
        return any(getattr(self, c) for c in CAMPOS)

    @property
    def solo_lineas(self) -> bool:
        """Los partes no tienen trabajador ni tipo (R5, R24)."""
        return bool(self.trabajador or self.tipo)


def _es_fecha(texto: str) -> bool:
    if not _RE_FECHA.fullmatch(texto):
        return False
    try:
        date.fromisoformat(texto)
    except ValueError:
        return False
    return True


def leer_filtro(params: Mapping[str, Any]) -> FiltroPapelera:
    """El filtro de la URL o del cuerpo de «Vaciar». Recorta espacios, un
    valor vacío no filtra y las claves ajenas se ignoran. Lanza
    `FiltroNoValido` si una fecha no es `AAAA-MM-DD`, si `desde` es
    posterior a `hasta` o si un valor pasa de 200 caracteres."""
    valores: dict[str, str] = {}
    for campo in CAMPOS:
        bruto = params.get(campo)
        if bruto is None:
            continue
        texto = str(bruto).strip()
        if not texto:
            continue
        if len(texto) > MAX_LARGO_VALOR:
            raise FiltroNoValido(
                f"El filtro «{campo}» es demasiado largo (máximo "
                f"{MAX_LARGO_VALOR} caracteres)")
        valores[campo] = texto
    for campo in ("desde", "hasta"):
        if campo in valores and not _es_fecha(valores[campo]):
            raise FiltroNoValido(
                f"La fecha «{campo}» no es válida: usa AAAA-MM-DD")
    desde, hasta = valores.get("desde"), valores.get("hasta")
    if desde and hasta and desde > hasta:
        raise FiltroNoValido(
            "La fecha «desde» es posterior a la fecha «hasta»")
    return FiltroPapelera(**valores)


def a_dict(f: FiltroPapelera) -> dict[str, str]:
    """Solo los campos con valor (para `data-filtros` y el POST)."""
    return {c: getattr(f, c) for c in CAMPOS if getattr(f, c)}


def tipo_clave(tipo_hora: str | None) -> str:
    return tipo_hora or TIPO_NORMAL


def borrado_clave(deleted_by: str | None) -> str:
    return deleted_by or SIN_DATO


def fecha_iso(valor: Any) -> str | None:
    """Los 10 primeros caracteres si son una fecha ISO; si no, `None`."""
    texto = str(valor or "")[:10]
    return texto if _es_fecha(texto) else None


def _cumple_comun(f: FiltroPapelera, *, obra_key: str, fecha: Any,
                  deleted_by: str | None) -> bool:
    if f.obra and obra_key != f.obra:
        return False
    if f.desde or f.hasta:
        iso = fecha_iso(fecha)
        if iso is None:
            return False
        if f.desde and iso < f.desde:
            return False
        if f.hasta and iso > f.hasta:
            return False
    if f.borrado_por and borrado_clave(deleted_by) != f.borrado_por:
        return False
    return True


def cumple_parte(f: FiltroPapelera, *, obra_key: str, fecha: Any,
                 deleted_by: str | None) -> bool:
    """Un parte de la papelera cumple el filtro (R2, R3, R5, R6, R24)."""
    if f.solo_lineas:
        return False
    return _cumple_comun(f, obra_key=obra_key, fecha=fecha,
                         deleted_by=deleted_by)


def cumple_linea(f: FiltroPapelera, *, obra_key: str, worker_key: str,
                 fecha: Any, tipo_hora: str | None,
                 deleted_by: str | None) -> bool:
    """Una línea suelta cumple el filtro (R2, R3, R4, R6)."""
    if f.trabajador and worker_key != f.trabajador:
        return False
    if f.tipo and tipo_clave(tipo_hora) != f.tipo:
        return False
    return _cumple_comun(f, obra_key=obra_key, fecha=fecha,
                         deleted_by=deleted_by)


def _etiqueta_tipo(clave: str) -> str:
    return _ETIQUETAS_TIPO.get(clave, clave)


def _ordenadas(vistas: dict[str, str]) -> list[tuple[str, str]]:
    return sorted(vistas.items(), key=lambda kv: (kv[1].casefold(), kv[0]))


def opciones(partes: Iterable[Mapping[str, Any]],
             lineas: Iterable[Mapping[str, Any]],
             ) -> dict[str, list[tuple[str, str]]]:
    """Los valores presentes de cada desplegable, `(clave, etiqueta)` sin
    repetir (gana la primera etiqueta) y ordenados por etiqueta (R7)."""
    partes, lineas = list(partes), list(lineas)
    obra: dict[str, str] = {}
    trabajador: dict[str, str] = {}
    tipo: dict[str, str] = {}
    borrado: dict[str, str] = {}
    for fila in partes + lineas:
        clave = fila["obra_key"]
        obra.setdefault(clave, _ETIQUETA_SIN_OBRA if clave == SIN_OBRA
                        else (fila.get("obra_etiqueta") or clave))
        quien = borrado_clave(fila.get("deleted_by"))
        borrado.setdefault(quien, _ETIQUETA_SIN_DATO if quien == SIN_DATO
                           else quien)
    for fila in lineas:
        trabajador.setdefault(fila["worker_key"],
                              fila.get("trabajador") or _ETIQUETA_SIN_DATO)
        t = tipo_clave(fila.get("tipo_hora"))
        tipo.setdefault(t, _etiqueta_tipo(t))
    return {"obra": _ordenadas(obra), "trabajador": _ordenadas(trabajador),
            "tipo": _ordenadas(tipo), "borrado_por": _ordenadas(borrado)}


def _dia(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}"


def describir(f: FiltroPapelera,
              opciones_: Mapping[str, list[tuple[str, str]]]) -> str:
    """«Obra 0730 · Fecha del 01/12/2026 al 15/12/2026 · Tipo Extra», con
    la etiqueta de cada clave (o la clave si no está en las opciones);
    «» sin filtro."""
    def etiqueta(campo: str, clave: str) -> str:
        return dict(opciones_.get(campo, [])).get(clave, clave)

    partes: list[str] = []
    if f.obra:
        partes.append("Obra " + etiqueta("obra", f.obra))
    if f.desde and f.hasta:
        partes.append(f"Fecha del {_dia(f.desde)} al {_dia(f.hasta)}")
    elif f.desde:
        partes.append(f"Fecha desde el {_dia(f.desde)}")
    elif f.hasta:
        partes.append(f"Fecha hasta el {_dia(f.hasta)}")
    if f.trabajador:
        partes.append("Trabajador " + etiqueta("trabajador", f.trabajador))
    if f.tipo:
        partes.append("Tipo " + etiqueta("tipo", f.tipo))
    if f.borrado_por:
        partes.append("Borrado por " + etiqueta("borrado_por",
                                                f.borrado_por))
    return " · ".join(partes)

