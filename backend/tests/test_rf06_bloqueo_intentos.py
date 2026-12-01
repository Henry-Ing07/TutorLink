"""RF-06 / CP-12: bloqueo de inicio de sesion por intentos fallidos (ADR-0009).

Gherkin (FPI-06): Dado que una misma cuenta acumula 5 intentos fallidos en menos de
10 minutos, Cuando se intenta un sexto inicio de sesion, Entonces el sistema debe
rechazarlo durante 15 minutos aunque la contrasena sea correcta, e informar el tiempo
restante.
"""
from datetime import timedelta

from app import bloqueo
from app.extensions import db
from app.models import BitacoraSeguridad, IntentoFallido

CLAVE = "clave-segura"


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


def _fallar(client, email, veces):
    for _ in range(veces):
        assert _login(client, email, "clave-equivocada").status_code == 401


def _envejecer_intentos(email, minutos):
    """Mueve los intentos registrados hacia el pasado, como si hubiera pasado el tiempo."""
    for intento in IntentoFallido.query.filter_by(email=email):
        intento.creado_en -= timedelta(minutes=minutos)
    db.session.commit()


def test_cp12_sexto_intento_se_rechaza_aunque_la_clave_sea_correcta(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 5)

    r = _login(client, docente["email"], CLAVE)

    assert r.status_code == 429
    assert "15 minuto" in r.get_json()["error"]
    assert "token" not in r.get_json()


def test_cuatro_fallos_no_bloquean_y_un_acierto_reinicia_la_cuenta(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 4)
    assert _login(client, docente["email"], CLAVE).status_code == 200

    _fallar(client, docente["email"], 4)
    assert _login(client, docente["email"], CLAVE).status_code == 200


def test_el_bloqueo_termina_a_los_15_minutos(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 5)
    assert _login(client, docente["email"], CLAVE).status_code == 429

    _envejecer_intentos(docente["email"], 15)

    assert _login(client, docente["email"], CLAVE).status_code == 200


def test_fallos_separados_mas_de_10_minutos_no_bloquean(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 4)
    _envejecer_intentos(docente["email"], 11)
    _fallar(client, docente["email"], 1)

    assert _login(client, docente["email"], CLAVE).status_code == 200


def test_intentos_durante_el_bloqueo_no_lo_alargan(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 5)
    for _ in range(3):
        assert _login(client, docente["email"], "otra-clave").status_code == 429

    assert IntentoFallido.query.filter_by(email=docente["email"]).count() == 5


def test_correo_inexistente_responde_igual_y_tambien_se_bloquea(api, client):
    """No se revela si el correo existe: mismo 401, mismo mensaje y mismo bloqueo."""
    docente = api.registrar("docente")
    existente = _login(client, docente["email"], "clave-equivocada")
    email = "nadie@prueba.co"
    r = _login(client, email, "cualquier-clave")
    assert r.status_code == existente.status_code == 401
    assert r.get_json()["error"] == existente.get_json()["error"]
    _fallar(client, email, 4)

    assert _login(client, email, "cualquier-clave").status_code == 429


def test_el_bloqueo_queda_en_la_bitacora_sin_el_correo(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 5)
    _login(client, docente["email"], CLAVE)

    registro = BitacoraSeguridad.query.filter_by(evento="login_bloqueado").one()
    assert registro.usuario_id == docente["id"]
    assert docente["email"] not in registro.recurso


def test_minutos_restantes_redondea_hacia_arriba(api, client):
    docente = api.registrar("docente")
    _fallar(client, docente["email"], 5)
    ultimo = (IntentoFallido.query.filter_by(email=docente["email"])
              .order_by(IntentoFallido.creado_en.desc()).first())

    momento = ultimo.creado_en + timedelta(minutes=14, seconds=1)

    assert bloqueo.minutos_restantes(docente["email"], momento) == 1
