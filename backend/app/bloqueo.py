"""Bloqueo de inicio de sesion por intentos fallidos (RF-06, CP-12, ADR-0009).

Regla: si un mismo correo acumula 5 intentos fallidos en 10 minutos, se rechaza cualquier
inicio de sesion con ese correo durante 15 minutos, aunque la contrasena sea correcta.
Un inicio de sesion correcto borra los intentos acumulados.
"""
import math
from datetime import datetime, timedelta, timezone

from .extensions import db
from .models import IntentoFallido

MAX_INTENTOS = 5
VENTANA = timedelta(minutes=10)
DURACION = timedelta(minutes=15)


def _ahora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def minutos_restantes(email, momento=None):
    """Minutos que faltan para poder intentar de nuevo, o None si el correo no esta bloqueado."""
    momento = momento or _ahora_utc()
    ultimos = (IntentoFallido.query.filter_by(email=email)
               .order_by(IntentoFallido.creado_en.desc())
               .limit(MAX_INTENTOS).all())
    if len(ultimos) < MAX_INTENTOS:
        return None
    if ultimos[0].creado_en - ultimos[-1].creado_en > VENTANA:
        return None
    fin = ultimos[0].creado_en + DURACION
    if momento >= fin:
        return None
    return math.ceil((fin - momento).total_seconds() / 60)


def registrar_fallo(email):
    db.session.add(IntentoFallido(email=email, creado_en=_ahora_utc()))
    db.session.commit()


def limpiar(email):
    IntentoFallido.query.filter_by(email=email).delete()
    db.session.commit()
