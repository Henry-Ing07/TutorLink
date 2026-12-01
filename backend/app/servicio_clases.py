"""Reglas para cambiar una clase ya creada: reagendar y cancelar (FPI-11, refactorizacion 1).

Antes, la ruta PUT /clases/<id> leia la peticion, aplicaba las reglas del cambio y armaba los
avisos en una sola funcion de 57 lineas (complejidad ciclomatica 27 segun radon). Ahora la
ruta solo verifica permisos, lee la peticion y responde; este modulo decide el alcance, valida
los cruces, aplica los cambios y genera los avisos. No depende de la peticion HTTP, asi que
sus reglas se prueban llamandolo directamente (tests/test_servicio_clases.py).

Los mensajes de error son los mismos de antes: la refactorizacion no cambia lo que ve el
usuario.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import horario, notificaciones
from .extensions import db
from .models import Clase
from .seguridad import ErrorApi, ahora

ALCANCES = ("ocurrencia", "serie")


@dataclass
class CambiosClase:
    """Valores pedidos para la clase. La ruta completa con los actuales los que no vienen."""
    materia: str
    inicio: datetime
    duracion_min: int
    estudiantes: list
    alcance: str = "ocurrencia"


@dataclass
class ResultadoCambio:
    clases: list
    pendientes: list = field(default_factory=list)
    hubo_cambios: bool = True


def exigir_modificable(clase):
    if clase.estado != "activa":
        raise ErrorApi(400, "La clase está cancelada")
    if clase.fin <= ahora():
        raise ErrorApi(400, "La clase ya finalizó y no se puede modificar")


def validar_alcance(alcance, clase):
    if alcance not in ALCANCES:
        raise ErrorApi(400, "El alcance debe ser 'ocurrencia' o 'serie'")
    if alcance == "serie" and clase.serie_id is None:
        raise ErrorApi(400, "Esta clase no pertenece a una franja recurrente")
    return alcance


def _grupo(clase, alcance):
    """La clase sola, o ella y las siguientes ocurrencias activas de su franja."""
    if alcance == "ocurrencia":
        return [clase]
    return (Clase.query
            .filter(Clase.serie_id == clase.serie_id, Clase.estado == "activa",
                    Clase.inicio >= clase.inicio)
            .order_by(Clase.inicio).all())


def _sufijo(grupo, texto):
    return "" if len(grupo) == 1 else texto.format(len(grupo) - 1)


def reagendar(docente_id, clase, cambios):
    """Caso de uso "Reagendar una clase" (FPI-06), con <<include>> Validar disponibilidad."""
    exigir_modificable(clase)
    alcance = validar_alcance(cambios.alcance, clase)
    grupo = _grupo(clase, alcance)
    desfase = cambios.inicio - clase.inicio
    nuevos = [(c, c.inicio + desfase) for c in grupo]
    cambia_horario = desfase != timedelta(0) or cambios.duracion_min != clase.duracion_min
    if cambia_horario:
        horario.exigir_futuro(cambios.inicio)
        horario.bloquear_agenda(docente_id)
        horario.validar_disponibilidad(
            docente_id, [(n, cambios.duracion_min) for _, n in nuevos],
            excluir_ids=[c.id for c in grupo])

    anteriores = set(clase.estudiantes)
    if (not cambia_horario and cambios.materia == clase.materia
            and anteriores == set(cambios.estudiantes)):
        # HU-04, caso limite: sin cambio real no se envia ningun aviso.
        return ResultadoCambio(clases=grupo, hubo_cambios=False)

    anterior = (clase.inicio, clase.fin)
    for c, nuevo_inicio in nuevos:
        c.materia = cambios.materia
        c.programar(nuevo_inicio, cambios.duracion_min)
        c.estudiantes = cambios.estudiantes
    if alcance == "serie" and clase.serie is not None:
        clase.serie.materia = cambios.materia
    db.session.flush()

    avisos = _avisos_del_cambio(clase, cambios.estudiantes, anteriores, cambia_horario,
                                anterior, _sufijo(grupo, " Aplica también a las siguientes "
                                                         "{} clases."))
    return ResultadoCambio(clases=grupo, pendientes=notificaciones.confirmar_y_entregar(avisos))


def _avisos_del_cambio(clase, estudiantes, anteriores, cambia_horario, anterior, sufijo):
    """Quien sigue recibe el cambio de horario; quien entra, la creacion; quien sale, el retiro."""
    actuales = set(estudiantes)
    siguen = [e for e in estudiantes if e in anteriores]
    entran = [e for e in estudiantes if e not in anteriores]
    salen = [e for e in anteriores if e not in actuales]
    avisos = []
    if cambia_horario:
        avisos += notificaciones.avisar(clase, "cambio", siguen, anterior=anterior, sufijo=sufijo)
    avisos += notificaciones.avisar(clase, "creada", entran, sufijo=sufijo)
    avisos += notificaciones.avisar(clase, "retirado", salen, sufijo=sufijo)
    return avisos


def cancelar(clase, alcance):
    """RF-08: la clase no se borra; queda cancelada, libera su horario y avisa (RN-09)."""
    if clase.estado != "activa":
        raise ErrorApi(400, "La clase ya estaba cancelada")
    if clase.fin <= ahora():
        # BUG-01: una clase que ya se dicto no se cancela ni genera avisos falsos.
        raise ErrorApi(400, "La clase ya finalizo y no se puede cancelar")
    grupo = _grupo(clase, validar_alcance(alcance, clase))
    for c in grupo:
        c.estado = "cancelada"
    db.session.flush()
    sufijo = _sufijo(grupo, " También se cancelan las siguientes {} clases de la franja.")
    avisos = notificaciones.avisar(clase, "cancelada", list(clase.estudiantes), sufijo=sufijo)
    return ResultadoCambio(clases=grupo, pendientes=notificaciones.confirmar_y_entregar(avisos))
