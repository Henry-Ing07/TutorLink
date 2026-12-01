# TutorLink

Aplicación móvil para la gestión de asesorías académicas entre docentes particulares y
estudiantes (Proyecto Integrador, Ingeniería de Software I — Universidad de Pamplona).

El docente crea clases (materia, fecha, hora, duración) y agrega a sus estudiantes; el sistema
rechaza cualquier cruce de horario; cada estudiante ve solo sus clases; y estudiantes y
acudientes de menores reciben un aviso cuando una clase se crea, cambia o se cancela.

## Alcance del MVP (FPI-07)

| Historia | MoSCoW | Estado |
|---|---|---|
| HU-01 Crear clase con estudiantes y rechazo de cruces (RF-01, RF-02) | Must | Implementada |
| HU-03 El estudiante ve solo sus clases; 403 a clases ajenas (RF-04, RNF-03) | Must | Implementada |
| HU-04 Avisos a estudiante y acudiente del menor (RF-05) | Must | Implementada |
| HU-02 Franja recurrente semanal; editar/cancelar una ocurrencia (RF-03) | Should | Implementada |
| HU-06 Historial de asesorías | Could | No incluida |
| HU-05 Chat por clase | Won't (esta vez) | Reemplazada por mensajes privados (ver abajo) |

**Cambio de alcance posterior a la FPI-07** (ADR-0006, pendiente de registrar en la siguiente FPI):
- Avisos que el docente escribe a una clase, a algunos estudiantes o a todos; también llegan a
  los acudientes de los menores.
- Mensajes privados entre el docente y sus estudiantes mayores de edad, y entre el docente y los
  acudientes de sus estudiantes menores. Con los menores no hay mensajes directos.
- Vista de solo lectura para el acudiente con las clases del menor a su cargo.

Fuera de la frontera del sistema (FPI-04): pagos, videollamadas, material de estudio,
calificaciones y captación de alumnos.

## Estructura

```
backend/   API REST en Flask + SQLAlchemy (SQLite en desarrollo, MySQL en producción)
android/   App Android nativa en Kotlin + Jetpack Compose
docs/      Definition of Done, ADRs y contrato de la API
```

Arquitectura: monolito por capas con una base de datos relacional y un backend único
(FPI-03: se rechazó la propuesta de microservicios por sobrediseño).

## Flujo de trabajo (FPI-13)

- **GitHub Flow**: `main` es la linea base protegida. Todo cambio se hace en una rama de corta
  vida (`feat/...`, `fix/...`, `refactor/...`, `ci/...`) y entra a `main` solo por Pull Request.
- **Revision**: cada PR usa la lista de chequeo de la plantilla (Definition of Done).
- **CI**: GitHub Actions ejecuta build, lint y pruebas del backend y de la app en cada PR
  (`.github/workflows/ci.yml`). Un PR con el pipeline en rojo no se fusiona.
- **Versiones**: SemVer (`vMAYOR.MENOR.PARCHE`). La serie `0.x` indica que el MVP aun esta en
  validacion con los tutores.
- **Defectos**: se registran como issues con identificador `BUG-NN`, pasos de reproduccion,
  resultado esperado y obtenido, y entorno.

## Ejecutar el backend

Requisitos: Python 3.11+.

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # y cambiar SECRET_KEY por una clave aleatoria de 32+ caracteres
flask --app wsgi init-db
flask --app wsgi seed         # datos ficticios de demostración
python wsgi.py                # http://localhost:5000
```

Usuarios de demostración (todos con la contraseña `tutorlink123`):
`docente@demo.co`, `ana@demo.co` (estudiante), `tomas@demo.co` (estudiante menor),
`acudiente@demo.co` (acudiente de Tomás). Incluyen un aviso del docente y conversaciones de ejemplo.

Si la base de datos es de una versión anterior (sin las tablas `anuncios` y `mensajes`), bórrala
(`backend/instance/tutorlink.db`) y vuelve a ejecutar `init-db` y `seed`.

Pruebas y estilo (DoD puntos 2 y 3):

```bash
python -m pytest
python -m flake8
```

Avisos que el proveedor no confirmó (flujo E2) se reintentan con
`flask --app wsgi reintentar-avisos`, que se programa cada pocos minutos en el servidor.

Para MySQL: `DATABASE_URL=mysql+pymysql://usuario:clave@host:3306/tutorlink?charset=utf8mb4`.

## Ejecutar la app Android

Requisitos: Android Studio (con su JDK incluido) y el SDK de Android 37.

1. Abrir la carpeta `android/` en Android Studio, o compilar por consola:
   `./gradlew assembleDebug` (el APK queda en `android/app/build/outputs/apk/debug/`).
2. Con el backend corriendo en el computador, redirigir el puerto al emulador o teléfono:
   `adb reverse tcp:5000 tcp:5000`. La compilación *debug* usa `http://127.0.0.1:5000`; la
   *release* exige HTTPS. (No se usa `10.0.2.2` porque Android 17 bloquea por defecto el
   acceso de las apps a la red local.)

## Ingreso con huella

Después de iniciar sesión con contraseña, la app ofrece **entrar con la huella** la próxima vez.
También se activa o desactiva con el ícono de huella de la barra superior. La contraseña queda
cifrada con una llave del Android Keystore que solo se abre con la huella. Si se registra otra
huella en el celular, hay que volver a activarla con la contraseña (ADR-0007).

## Seguridad y datos personales

- **La sesión se cierra al cerrar la app** (salir con Atrás o quitarla de recientes); cambiar de
  app no la cierra. Los avisos siguen llegando con un token que solo sirve para descargar la
  bandeja de avisos (ADR-0008).

- Contraseñas con bcrypt de costo 12; sesiones con JWT firmado (HS256).
- Toda consulta se filtra por el usuario del token, nunca por un parámetro (ADR-0003).
- El acceso a un recurso ajeno responde 403 sin cuerpo y queda en la bitácora de seguridad.
- Del menor solo se guardan nombre, correo y el vínculo con su acudiente, que se registra
  primero y autoriza el tratamiento de datos (Ley 1581 de 2012).
- El estudiante no ve los datos de sus compañeros de clase.
- La app solo permite tráfico sin cifrar hacia el backend local del emulador.
