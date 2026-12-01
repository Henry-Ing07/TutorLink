"""BUG-01 (issue #1): no se puede cancelar una clase que ya termino.

Pruebas de regresion: reproducen los pasos del reporte y verifican el resultado esperado,
y confirman que cancelar una clase futura sigue funcionando igual que antes.
"""
from datetime import timedelta

from app.extensions import db
from app.models import Clase
from app.seguridad import ahora
from conftest import proximo


def _clase_que_ya_termino(api):
    """Crea una clase futura y la mueve al pasado, como si ya se hubiera dictado."""
    docente = api.registrar("docente")
    estudiante = api.registrar("estudiante")
    r = api.crear_clase(docente, f"{proximo(0)}T15:00", 60, [estudiante])
    clase = db.session.get(Clase, r.get_json()["id"])
    clase.programar(ahora() - timedelta(hours=3), 60)
    db.session.commit()
    return docente, estudiante, clase.id


def test_bug01_cancelar_clase_finalizada_se_rechaza_sin_avisos(api, client):
    docente, estudiante, clase_id = _clase_que_ya_termino(api)
    avisos_antes = len(api.avisos(estudiante))

    r = client.post(f"/clases/{clase_id}/cancelar", headers=docente["h"], json={})

    assert r.status_code == 400
    assert "finalizo" in r.get_json()["error"]
    db.session.expire_all()
    assert db.session.get(Clase, clase_id).estado == "activa"
    assert len(api.avisos(estudiante)) == avisos_antes


def test_bug01_cancelar_clase_futura_sigue_funcionando(api, client):
    docente = api.registrar("docente")
    estudiante = api.registrar("estudiante")
    clase_id = api.crear_clase(docente, f"{proximo(1)}T15:00", 60,
                               [estudiante]).get_json()["id"]

    r = client.post(f"/clases/{clase_id}/cancelar", headers=docente["h"], json={})

    assert r.status_code == 200
    assert r.get_json()["canceladas"] == [clase_id]
    assert api.avisos(estudiante)[0]["tipo"] == "cancelada"
