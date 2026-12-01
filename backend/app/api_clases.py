from datetime import datetime, time, timedelta

from flask import Blueprint, g, jsonify, request

from . import horario, notificaciones, servicio_clases
from .extensions import db
from .models import Clase, Serie, Usuario, clase_estudiante
from .seguridad import ErrorApi, ahora, denegar, requiere

bp = Blueprint("clases", __name__)

MAX_ESTUDIANTES = 30


def _leer_estudiantes(valor):
    if not isinstance(valor, list) or not valor:
        raise ErrorApi(400, "Agrega al menos un estudiante a la clase")
    if len(valor) > MAX_ESTUDIANTES:
        raise ErrorApi(400, f"Una clase admite máximo {MAX_ESTUDIANTES} estudiantes")
    if not all(isinstance(i, int) and not isinstance(i, bool) for i in valor):
        raise ErrorApi(400, "Los estudiantes deben enviarse como lista de identificadores")
    ids = set(valor)
    encontrados = Usuario.query.filter(Usuario.id.in_(ids), Usuario.rol == "estudiante").all()
    if len(encontrados) != len(ids):
        raise ErrorApi(400, "Alguno de los estudiantes indicados no existe")
    return encontrados


def _clase_propia(clase_id):
    clase = db.session.get(Clase, clase_id)
    if clase is None or clase.docente_id != g.usuario.id:
        denegar(f"clase:{clase_id}")
    return clase


def _respuesta(cuerpo, pendientes, estado=200):
    cuerpo["avisos_pendientes"] = len(pendientes)
    return jsonify(cuerpo), estado


# ---------- Docente ----------

@bp.post("/clases")
@requiere("docente")
def crear_clase():
    datos = request.get_json(silent=True) or {}
    materia = horario.leer_materia(datos.get("materia"))
    inicio = horario.leer_fecha_hora(datos.get("inicio"))
    duracion = horario.leer_duracion(datos.get("duracion_min"))
    estudiantes = _leer_estudiantes(datos.get("estudiantes"))
    horario.exigir_futuro(inicio)

    horario.bloquear_agenda(g.usuario.id)
    horario.validar_disponibilidad(g.usuario.id, [(inicio, duracion)])

    clase = Clase(docente_id=g.usuario.id, materia=materia, estudiantes=estudiantes)
    clase.programar(inicio, duracion)
    db.session.add(clase)
    db.session.flush()
    pendientes = notificaciones.confirmar_y_entregar(
        notificaciones.avisar(clase, "creada", estudiantes))
    return _respuesta({"id": clase.id, "clase": clase.a_dict()}, pendientes, 201)


@bp.post("/series")
@requiere("docente")
def crear_serie():
    datos = request.get_json(silent=True) or {}
    materia = horario.leer_materia(datos.get("materia"))
    hora = horario.leer_hora(datos.get("hora_inicio"))
    duracion = horario.leer_duracion(datos.get("duracion_min"))
    fecha_inicio = horario.leer_fecha(datos.get("fecha_inicio"), "fecha_inicio")
    fecha_fin = horario.leer_fecha(datos.get("fecha_fin"), "fecha_fin")
    estudiantes = _leer_estudiantes(datos.get("estudiantes"))
    dia = datos.get("dia_semana")
    inicios = horario.ocurrencias_semanales(dia, hora, fecha_inicio, fecha_fin)
    horario.exigir_futuro(inicios[0])

    horario.bloquear_agenda(g.usuario.id)
    horario.validar_disponibilidad(g.usuario.id, [(i, duracion) for i in inicios])

    serie = Serie(docente_id=g.usuario.id, materia=materia, dia_semana=dia, hora_inicio=hora,
                  duracion_min=duracion, fecha_inicio=fecha_inicio, fecha_fin=fecha_fin)
    db.session.add(serie)
    db.session.flush()
    clases = []
    for inicio in inicios:
        clase = Clase(docente_id=g.usuario.id, serie_id=serie.id, materia=materia,
                      estudiantes=estudiantes)
        clase.programar(inicio, duracion)
        clases.append(clase)
    db.session.add_all(clases)
    db.session.flush()
    avisos = notificaciones.avisar(clases[0], "creada", estudiantes,
                                   sufijo=f" Se repite cada semana ({len(clases)} clases).")
    pendientes = notificaciones.confirmar_y_entregar(avisos)
    return _respuesta({"serie_id": serie.id, "clases": [c.resumen() for c in clases]},
                      pendientes, 201)


@bp.get("/docentes/me/clases")
@requiere("docente")
def agenda_docente():
    hoy = ahora().date()
    desde = horario.leer_fecha(request.args.get("desde", hoy.isoformat()), "desde")
    hasta = horario.leer_fecha(request.args.get("hasta", (desde + timedelta(days=6)).isoformat()),
                               "hasta")
    if hasta < desde or (hasta - desde).days > 62:
        raise ErrorApi(400, "El rango de fechas debe ser de máximo 62 días")
    clases = (Clase.query
              .filter(Clase.docente_id == g.usuario.id, Clase.estado == "activa",
                      Clase.inicio >= datetime.combine(desde, time.min),
                      Clase.inicio < datetime.combine(hasta + timedelta(days=1), time.min))
              .order_by(Clase.inicio).all())
    return jsonify({"desde": desde.isoformat(), "hasta": hasta.isoformat(),
                    "clases": [c.a_dict() for c in clases]})


@bp.get("/docentes/me/estudiantes")
@requiere("docente")
def estudiantes_del_docente():
    """Estudiantes que ya estuvieron en alguna clase del docente (para agregarlos rápido)."""
    estudiantes = (Usuario.query
                   .join(clase_estudiante, clase_estudiante.c.estudiante_id == Usuario.id)
                   .join(Clase, Clase.id == clase_estudiante.c.clase_id)
                   .filter(Clase.docente_id == g.usuario.id)
                   .distinct().order_by(Usuario.nombre).all())
    return jsonify([e.resumen() for e in estudiantes])


@bp.get("/estudiantes/buscar")
@requiere("docente")
def buscar_estudiante():
    """Búsqueda por correo exacto: no se expone el directorio de estudiantes."""
    email = (request.args.get("email") or "").strip().lower()
    estudiante = Usuario.query.filter_by(email=email, rol="estudiante").first()
    if estudiante is None:
        raise ErrorApi(404, "No hay ningún estudiante registrado con ese correo")
    return jsonify(estudiante.resumen())


@bp.put("/clases/<int:clase_id>")
@requiere("docente")
def reagendar(clase_id):
    """Caso de uso "Reagendar una clase" (FPI-06). Las reglas viven en servicio_clases."""
    clase = _clase_propia(clase_id)
    datos = request.get_json(silent=True) or {}
    servicio_clases.exigir_modificable(clase)
    alcance = servicio_clases.validar_alcance(datos.get("alcance", "ocurrencia"), clase)
    cambios = servicio_clases.CambiosClase(
        materia=(horario.leer_materia(datos["materia"]) if "materia" in datos
                 else clase.materia),
        inicio=(horario.leer_fecha_hora(datos["inicio"]) if "inicio" in datos
                else clase.inicio),
        duracion_min=(horario.leer_duracion(datos["duracion_min"]) if "duracion_min" in datos
                      else clase.duracion_min),
        estudiantes=(_leer_estudiantes(datos["estudiantes"]) if "estudiantes" in datos
                     else list(clase.estudiantes)),
        alcance=alcance)

    resultado = servicio_clases.reagendar(g.usuario.id, clase, cambios)
    if not resultado.hubo_cambios:
        return _respuesta({"clase": clase.a_dict(), "cambios": False}, [])
    return _respuesta({"clase": clase.a_dict(), "cambios": True,
                       "clases_afectadas": len(resultado.clases)}, resultado.pendientes)


@bp.post("/clases/<int:clase_id>/cancelar")
@requiere("docente")
def cancelar(clase_id):
    clase = _clase_propia(clase_id)
    datos = request.get_json(silent=True) or {}
    resultado = servicio_clases.cancelar(clase, datos.get("alcance", "ocurrencia"))
    return _respuesta({"canceladas": [c.id for c in resultado.clases]}, resultado.pendientes)


# ---------- Docente o estudiante inscrito ----------

@bp.get("/clases/<int:clase_id>")
@requiere()
def detalle(clase_id):
    clase = db.session.get(Clase, clase_id)
    usuario = g.usuario
    if clase is None:
        denegar(f"clase:{clase_id}")
    if usuario.rol == "docente" and clase.docente_id == usuario.id:
        return jsonify(clase.a_dict())
    if usuario.rol == "estudiante" and usuario in clase.estudiantes:
        # El estudiante no ve los datos de sus compañeros (hay menores de edad).
        return jsonify(clase.a_dict(con_estudiantes=False))
    denegar(f"clase:{clase_id}")


# ---------- Estudiante ----------

@bp.get("/estudiantes/me/clases")
@requiere("estudiante")
def clases_del_estudiante():
    """RF-04: se filtra por el usuario del token, nunca por un parámetro (ADR-0003)."""
    clases = (Clase.query
              .join(clase_estudiante, clase_estudiante.c.clase_id == Clase.id)
              .filter(clase_estudiante.c.estudiante_id == g.usuario.id,
                      Clase.estado == "activa", Clase.fin >= ahora())
              .order_by(Clase.inicio).all())
    return jsonify([c.a_dict(con_estudiantes=False) for c in clases])
