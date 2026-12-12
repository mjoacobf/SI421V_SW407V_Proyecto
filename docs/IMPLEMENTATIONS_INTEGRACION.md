# IMPLEMENTATIONS_INTEGRACION — Correcciones e integración antes de la entrega final

**Responsable:** Berrospi Frias, Mauricio Joaquin (mjoacobf).

## Qué se corrigió

| Problema | Corrección |
|---|---|
| El hallazgo "saldos inconsistentes" no se veía en pantalla y el README prometía lectores-escritores | `simular_lectores [seguro\|inseguro]` en `sincronizacion.py` |
| Los módulos 4 a 6 no compartían ninguna operación con los módulos 1 a 3 | `banco.py` y los comandos `transferir` y `saldos` |
| `planificar` incluía procesos bloqueados | Solo planifica procesos que no terminaron ni esperan E/S |
| El usuario `invitado` podía terminar procesos | Los comandos que cambian procesos o memoria exigen sesión |
| La guía de demostración fallaba si se seguía de corrido | Secciones 7 y 8.3 corregidas y nueva ruta de sustentación |

## `transferir`: recorrido

M5 permiso → M1 proceso → M3 memoria → M6 canal cifrado → M2 candados en orden fijo → M4 bitácora en `/var` →
central → reintento sin cobro doble → M5 auditoría → fin del proceso. Ver
[`flujogramas/30_transferencia_integrada.mmd`](flujogramas/30_transferencia_integrada.mmd).

La bitácora se escribe antes de mover el dinero: si el disco falla, no se cobra.

## Límites

* Los candados no compiten con nadie en el shell (una orden a la vez); la contención se demuestra en `simular_lectores`.
* El planificador, el reemplazo de páginas, las técnicas de E/S y la virtualización siguen siendo comparadores aparte.
* La bitácora admite unas decenas de transferencias: un archivo indexado llega como máximo a 4096 B.
* La pérdida de la respuesta en `transferir` es simulada.

## Pruebas

94 pruebas (`python -m unittest discover -s tests`): se añadieron `tests/test_integracion.py` y dos de lectores-escritores.
