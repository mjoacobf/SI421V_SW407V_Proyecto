# Flujogramas de NexusOS-Sim (Mermaid)

Un archivo `.mmd` por proceso, derivados del caso (`README.md`), la propuesta, el plan y el código de `src/` (Fases 1 a 6).

| # | Archivo | Tipo | Qué muestra |
|---|---|---|---|
| 00 | `00_caso_nexusbank` | flowchart | Problemas de NexusBank → módulos que los resuelven → reporte final |
| 01 | `01_arquitectura_modular` | flowchart | Módulos, modo usuario vs. kernel y dependencias |
| 02 | `02_shell_bucle_principal` | flowchart | Arranque y bucle REPL del shell, manejo de errores |
| 03 | `03_sistema_archivos_simulado` | flowchart | `ls`, `pwd`, `mkdir`, `cd` |
| 04 | `04_ciclo_vida_proceso_5_estados` | state | Estados y transiciones legales del PCB |
| 05 | `05_gestor_procesos_crear_fork_exec_kill` | flowchart | `crear`, `fork`, `exec`, `kill` |
| 06 | `06_despacho_expropiar_bloquear` | flowchart | `despachar`, `expropiar`, `bloquear`, `desbloquear` |
| 07 | `07_planificador_no_expropiativo` | flowchart | FCFS, SJF y Prioridad (núcleo común) |
| 08 | `08_planificador_round_robin` | flowchart | Round Robin con quantum |
| 09 | `09_comando_planificar_comparativa` | flowchart | Comando `planificar` y tabla comparativa |
| 10 | `10_efecto_convoy_fcfs_vs_sjf_rr` | flowchart | Ejemplo 24/3/3: FCFS 17.00, SJF 3.00, RR 5.67 de espera |
| 11 | `11_demo_proceso_vs_hilo` | flowchart | `fork` (aislado) vs. hilos (compartido + Lock) |
| 12 | `12_productor_consumidor` | flowchart | Búfer acotado con mutex, `vacios` y `llenos` |
| 13 | `13_filosofos_comensales` | flowchart | Modo ingenuo (interbloqueo) vs. asimétrico |
| 14 | `14_interbloqueo_ingenuo_vs_asimetrico` | flowchart | Espera circular vs. ciclo roto (ideal para diapositiva) |
| 15 | `15_memoria_contigua_asignar_liberar` | flowchart | First/best/worst fit, fragmentación externa, fusión de huecos |
| 16 | `16_paginacion_asignar_liberar` | flowchart | Marcos, tabla de páginas, asignación atómica |
| 17 | `17_traduccion_direccion_virtual` | flowchart | Virtual → física y `SegmentationFault` |
| 18 | `18_comando_asignar_y_kill_memoria` | flowchart | Comando `asignar`, `kill` libera memoria, `memoria` |
| 19 | `19_hoja_de_ruta_fases_y_semanas` | flowchart | Fases 1–6 y entrega final (verde = hecho, amarillo = pendiente) |
| 20 | `20_secuencia_sesion_tipica` | sequence | Sesión de ejemplo Usuario ↔ Shell ↔ módulos |
| 21 | `21_entrada_salida_tecnicas` | flowchart | Sondeo, interrupciones y DMA |
| 22 | `22_bitacora_buffering` | flowchart | Sin búfer, búfer simple y doble búfer |
| 23 | `23_asignacion_de_archivos` | flowchart | Asignación contigua, enlazada e indexada |
| 24 | `24_control_de_acceso` | flowchart | Evaluación de permisos rwx |
| 25 | `25_autenticacion` | flowchart | `login`, bloqueo y auditoría |
| 26 | `26_cifrado_de_archivos` | flowchart | `cifrar` y `descifrar` (dos subprocesos) |
| 27 | `27_rpc_con_reintentos` | flowchart | RPC con pérdidas y deduplicación |
| 28 | `28_nodos_y_canal_seguro` | sequence | Procesos reales con mensajes cifrados |
| 29 | `29_lectores_escritores` | flowchart | Saldo inconsistente sin exclusión mutua y correcto con semáforos |
| 30 | `30_transferencia_integrada` | flowchart | Una transferencia que recorre los módulos (`transferir`) |

## Convención de inicio y fin

Por indicación del profesor (13-10-2026), todo flujo lleva un círculo **verde `Inicio`** y un círculo **rojo `Fin`**
(clases `inicio` y `fin`), y todas las ramas terminales convergen en un único `Fin`.

* Con marcadores: `02, 03, 05, 06, 07, 08, 09, 11, 12, 13, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 29, 30`.
* Sin marcadores (diagramas de relaciones, estructura, estados o acompañados de tabla/descripción): `00, 01, 04, 10, 14, 19, 20, 28`.
* Unidades: tiempo en **ms** y memoria en **B** (bytes). Detalle en [`IMPLEMENTATIONS_OBSERVACIONES_13-10-2026`](../IMPLEMENTATIONS_OBSERVACIONES_13-10-2026.md).

## Cómo usarlos

* **Miro**: Apps → *Mermaid* (o `Diagramming → Mermaid`), pegar el contenido del `.mmd` y *Insert*; se convierte en figuras editables. Los diagramas tipo `flowchart` y `sequenceDiagram` son los mejor soportados; si un `stateDiagram` (04) no se importa, usar la imagen exportada.
* **Diapositivas**: abrir el contenido en <https://mermaid.live>, ajustar y exportar PNG o SVG. Por CLI:
  ```
  npx @mermaid-js/mermaid-cli -i 12_productor_consumidor.mmd -o 12_productor_consumidor.svg
  ```
  Para PNG de mayor resolución: `-e png -s 3 -b white`.
* **GitHub / Markdown**: pegar entre ```` ```mermaid ```` y ```` ``` ````.

Los diagramas grandes (02, 12, 13, 15) quedan mejor en una diapositiva dedicada; 14, 10 y 19 son los más compactos para presentar.
