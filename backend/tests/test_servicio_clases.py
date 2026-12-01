"""Pruebas unitarias del servicio de clases (FPI-14, caja blanca).

El servicio se llama directamente, sin pasar por HTTP. El proveedor de avisos se reemplaza
por dobles de prueba:
- ProveedorStub: respuesta fija ("ok") o falla fija; solo controla lo que el servicio recibe.
- Mock (unittest.mock): ademas registra las llamadas, para verificar cuantos avisos salen
  y que no sale ninguno cuando la regla lo prohibe.
"""
from datetime import timedelta
from unittest.mock import Mock

import pytest

from app import servicio_clases
from app.extensions import db
from app.models import Clase, Notificacion, Usuario
from app.seguridad import ErrorApi, ahora
from app.servicio_clases import CambiosClase
from conftest import proximo


class ProveedorStub:
    def __init__(self, falla=False):
        self.falla = falla

    def enviar(self, notificacion):
        if self.falla:
            raise ConnectionError("proveedor caido")
        return "ok"


def _preparar(api, n_estudiantes=2):
    docente = api.registrar("docente")
    alumnos = [api.registrar("estudiante") for _ in range(n_estudiantes)]
    r = api.crear_clase(docente, f"{proximo(1)}T14:00", 60, alumnos, "Fisica")
    clase = db.session.get(Clase, r.get_json()["id"])
    return docente, alumnos, clase


def _cambios(clase, **valores):
    base = dict(materia=clase.materia, inicio=clase.inicio, duracion_min=clase.duracion_min,
                estudiantes=list(clase.estudiantes))
    base.update(valores)
    return CambiosClase(**base)


def _proveedor(app, doble):
    app.extensions["notificador"] = doble
    return doble


# ---------- reagendar ----------

def test_sin_cambio_real_no_llama_al_proveedor(app, api):
    docente, _, clase = _preparar(api)
    mock = _proveedor(app, Mock())
    r = servicio_clases.reagendar(docente["id"], clase, _cambios(clase))
    assert r.hubo_cambios is False
    mock.enviar.assert_not_called()


def test_cambio_de_hora_envia_un_aviso_por_estudiante(app, api):
    docente, alumnos, clase = _preparar(api)
    mock = _proveedor(app, Mock())
    mock.enviar.return_value = "ok"
    r = servicio_clases.reagendar(docente["id"], clase,
                                  _cambios(clase, inicio=clase.inicio + timedelta(hours=2)))
    assert r.hubo_cambios is True and r.pendientes == []
    assert mock.enviar.call_count == len(alumnos)
    assert {llamada.args[0].tipo for llamada in mock.enviar.call_args_list} == {"cambio"}


def test_cambiar_estudiantes_avisa_creada_al_que_entra_y_retirado_al_que_sale(app, api):
    docente, alumnos, clase = _preparar(api)
    _proveedor(app, ProveedorStub())
    nuevo = db.session.get(Usuario, api.registrar("estudiante")["id"])
    queda, sale = clase.estudiantes[0], clase.estudiantes[1]
    servicio_clases.reagendar(docente["id"], clase, _cambios(clase, estudiantes=[queda, nuevo]))
    otros = Notificacion.query.filter(Notificacion.tipo != "creada").all()
    assert {(n.destinatario_id, n.tipo) for n in otros} == {(sale.id, "retirado")}
    assert Notificacion.query.filter_by(destinatario_id=nuevo.id, tipo="creada").count() == 1


def test_alcance_invalido_se_rechaza_sin_avisar(app, api):
    docente, _, clase = _preparar(api)
    mock = _proveedor(app, Mock())
    with pytest.raises(ErrorApi) as error:
        servicio_clases.reagendar(docente["id"], clase, _cambios(clase, alcance="todas"))
    assert error.value.estado == 400
    mock.enviar.assert_not_called()


def test_alcance_serie_en_clase_suelta_se_rechaza(api):
    _, _, clase = _preparar(api)
    with pytest.raises(ErrorApi) as error:
        servicio_clases.validar_alcance("serie", clase)
    assert error.value.estado == 400


def test_proveedor_caido_deja_avisos_pendientes_y_conserva_el_cambio(app, api):
    docente, alumnos, clase = _preparar(api)
    _proveedor(app, ProveedorStub(falla=True))
    nuevo_inicio = clase.inicio + timedelta(hours=3)
    r = servicio_clases.reagendar(docente["id"], clase, _cambios(clase, inicio=nuevo_inicio))
    assert len(r.pendientes) == len(alumnos)
    assert db.session.get(Clase, clase.id).inicio == nuevo_inicio


# ---------- cancelar ----------

def test_cancelar_marca_la_clase_y_avisa_a_cada_estudiante(app, api):
    _, alumnos, clase = _preparar(api)
    mock = _proveedor(app, Mock())
    mock.enviar.return_value = "ok"
    r = servicio_clases.cancelar(clase, "ocurrencia")
    assert [c.id for c in r.clases] == [clase.id] and clase.estado == "cancelada"
    assert mock.enviar.call_count == len(alumnos)


def test_cancelar_clase_ya_finalizada_no_avisa(app, api):
    """BUG-01 visto desde la unidad: la regla vive en el servicio."""
    _, _, clase = _preparar(api)
    clase.programar(ahora() - timedelta(hours=3), 60)
    db.session.commit()
    mock = _proveedor(app, Mock())
    with pytest.raises(ErrorApi) as error:
        servicio_clases.cancelar(clase, "ocurrencia")
    assert "finalizo" in error.value.mensaje
    mock.enviar.assert_not_called()


def test_cancelar_dos_veces_se_rechaza(app, api):
    _, _, clase = _preparar(api)
    _proveedor(app, ProveedorStub())
    servicio_clases.cancelar(clase, "ocurrencia")
    with pytest.raises(ErrorApi):
        servicio_clases.cancelar(clase, "ocurrencia")
