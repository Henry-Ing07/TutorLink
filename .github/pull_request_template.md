## Que cambia y por que

<!-- Un cambio logico por PR. Explica el por que, no solo el que. -->

## Requisito o defecto que origina el cambio

<!-- Ej.: RF-05, HU-04, BUG-01 (issue #N). Usa "Closes #N" si cierra un issue. -->

## Lista de chequeo de la revision (Definition of Done, FPI-03)

- [ ] El pipeline de CI esta en verde (build, lint y test)
- [ ] Hay al menos una prueba por criterio de aceptacion, con un caso limite o de error
- [ ] Legibilidad: nombres claros, sin codigo comentado ni variables sin uso
- [ ] Manejo de errores y validacion de entradas revisados
- [ ] Sin duplicacion de reglas de negocio
- [ ] Ninguna credencial en el codigo ni en el historial
- [ ] No se registran datos innecesarios de estudiantes ni se imprimen en logs
- [ ] Si hubo una decision tecnica no obvia, quedo en un ADR en docs/adr/

## Como se probo

<!-- Comandos ejecutados y resultado. -->
