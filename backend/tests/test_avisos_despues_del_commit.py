"""FPI-11, refactorizacion 2: ningun aviso sale antes de guardar el cambio.

Se usa un Mock del proveedor para verificar la interaccion (si se llamo o no a enviar) y
se fuerza la falla del commit, algo que no se puede provocar desde la app.
"""
from unittest.mock import Mock

import pytest

from app import notificaciones
from app.extensions import db
from app.models import Notificacion
from conftest import proximo


def _preparar(api):
    docente = api.registrar("docente")
    alumno = api.registrar("estudiante")
    clase_id = api.crear_clase(docente, f"{proximo(1)}T14:00", 60, [alumno]).get_json()["id"]
    return docente, alumno, clase_id


def test_si_el_commit_falla_no_se_envia_ningun_aviso(app, api, client, monkeypatch):
    docente, _, clase_id = _preparar(api)
    proveedor = Mock()
    app.extensions["notificador"] = proveedor
    monkeypatch.setattr(db.session, "commit", Mock(side_effect=RuntimeError("base caida")))

    with pytest.raises(RuntimeError):
        client.put(f"/clases/{clase_id}", headers=docente["h"],
                   json={"inicio": f"{proximo(1)}T18:00"})
    proveedor.enviar.assert_not_called()


def test_el_commit_del_cambio_ocurre_antes_del_primer_envio(app, api, client, monkeypatch):
    docente, _, clase_id = _preparar(api)
    orden = []
    commit_real = db.session.commit

    def commit_espia():
        orden.append("commit")
        commit_real()

    def enviar(notificacion):
        orden.append("enviar")
        return "ok"

    monkeypatch.setattr(db.session, "commit", commit_espia)
    app.extensions["notificador"] = Mock(enviar=Mock(side_effect=enviar))
    r = client.put(f"/clases/{clase_id}", headers=docente["h"],
                   json={"inicio": f"{proximo(1)}T18:00"})
    assert r.status_code == 200
    assert orden == ["commit", "enviar", "commit"]


def test_entregar_solo_actualiza_el_estado_de_avisos_ya_guardados(app, api):
    _, alumno, _ = _preparar(api)
    pendientes = Notificacion.query.filter_by(destinatario_id=alumno["id"]).all()
    app.extensions["notificador"] = Mock(enviar=Mock(side_effect=ConnectionError("caido")))
    assert notificaciones.entregar(pendientes) == pendientes
    assert {n.estado for n in pendientes} == {"pendiente"}
