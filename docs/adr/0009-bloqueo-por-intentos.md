# ADR-0009: Bloqueo de inicio de sesion por intentos fallidos

**Contexto.** El escenario CP-12 de la FPI-06 (RF-06) exige que, si una misma cuenta acumula
5 intentos fallidos en menos de 10 minutos, el sexto intento se rechace durante 15 minutos
aunque la contrasena sea correcta, informando el tiempo restante. La revision del codigo de
la FPI-09 encontro que no estaba implementado. El backend no usa migraciones de base de datos.

**Decision.**
- Los intentos fallidos se guardan en una tabla aparte, `intentos_fallidos` (correo y fecha),
  en lugar de agregar columnas a `usuarios`. `flask init-db` (create_all) agrega una tabla
  nueva a una base existente, pero no agrega columnas a una tabla que ya existe.
- El bloqueo es por correo, exista o no la cuenta: un correo inexistente recibe el mismo 401,
  el mismo mensaje y el mismo bloqueo, para no revelar que cuentas existen.
- Con el correo bloqueado no se revisa la contrasena: la respuesta es 429 con los minutos que
  faltan. Esos intentos no se cuentan, asi el bloqueo no se alarga indefinidamente.
- Un inicio de sesion correcto borra los intentos acumulados de ese correo.
- Cada rechazo por bloqueo queda en `bitacora_seguridad` con el id del usuario, sin el correo
  (DoD punto 8).

**Alternativa descartada.** Columnas `intentos_fallidos` y `bloqueado_hasta` en `usuarios`:
mas simple de consultar, pero exige migrar las bases existentes y no cubre correos que no
existen.

**Consecuencias.** La app no cambia: ya muestra el mensaje que devuelve el servidor para
cualquier error distinto de 401. La tabla crece con los intentos fallidos que nunca terminan
en un acierto; si llega a ser un problema, se limpiaran los intentos de mas de un dia.
