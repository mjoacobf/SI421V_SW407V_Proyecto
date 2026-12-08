# IMPLEMENTATIONS_FASE_6 — Sistemas Distribuidos e Integración

**Responsable:** Rilo Solano, Jarem Edward (JaremRS).

Cubre las Semanas 13 a 15 (Módulo 6 e integración).

## `src/distribuido.py`
* **RPC simulado** (`Sucursal` → `NodoCentral`) sobre `Red` con latencia de 20 ms por sentido, pérdida configurable
  y semilla fija (reproducible); espera de 100 ms y hasta 5 intentos. El identificador del pedido se conserva en los
  reintentos, así la central puede **deduplicar**.
* **Relojes de Lamport** en sucursales y central.
* **Canal seguro** AES-256-GCM: confidencialidad, integridad y rechazo de repeticiones (nonce ya visto).
* **Procesos reales**: `demo_nodos` lanza una sucursal por proceso (`multiprocessing`, modo `spawn`) y la central
  las atiende por tuberías con mensajes cifrados.

| 100 transferencias de 10 | Mensajes | Latencia prom. | Duplicadas sin dedup. | Descuadre sin dedup. | Duplicadas con dedup. |
|---|---|---|---|---|---|
| 0 % pérdida | 200 | 40.0 ms | 0 | 0 | 0 |
| 5 % | 217 | 51.0 ms | 6 | 60 | 0 |
| 10 % | 244 | 67.0 ms | 17 | 170 | 0 |
| 20 % | 283 | 101.2 ms | 23 | 230 | 0 |
| 30 % | 336 | 148.2 ms | 32 | 320 | 0 |

Con 20 % y 30 % de pérdida quedan 2 y 7 llamadas **sin confirmar**: la transferencia pudo ejecutarse, pero el cliente
no recibió respuesta. Deduplicar evita cobros dobles, no elimina esa incertidumbre.

## Integración
* `src/comandos_modulos.py` agrupa los comandos de los Módulos 4 a 6 (`ComandosModulos`, que `Shell` hereda).
* Comandos nuevos de la fase: `rpc [transferencias] [perdida_%] [log]`, `red_segura`, `nodos [sucursales] [mensajes]`.
* El banner pasa a `NexusOS-Sim v1.0`.
* `docs/informe/generar_figuras.py` regenera las figuras 1 y 9–13 del informe a partir del simulador
  (necesita `matplotlib`).

## Pruebas
`tests/test_distribuido.py` (7) y 4 pruebas nuevas en `tests/test_shell.py`. Total del proyecto: **85 pruebas**.

```
pip install -r requirements.txt
python -m unittest discover -s tests
```

## Limitaciones
La red es simulada (los procesos reales se comunican por tuberías locales, no por sockets entre máquinas); no hay
replicación, elección de líder ni transacciones distribuidas.
