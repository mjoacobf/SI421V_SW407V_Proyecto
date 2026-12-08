# IMPLEMENTATIONS_FASE_4 — Entrada/Salida y Sistema de Archivos

**Responsable:** Montesinos Parisaca, Tupac Russell (GatoMoon18).

Cubre las Semanas 9 y 10 (Módulo 4 de la propuesta). Atiende el hallazgo de NexusBank
“logs de auditoría escritos de forma lenta y desorganizada; sin permisos sobre archivos de transacciones”.

## Semana 9 — Entrada/Salida (`src/entrada_salida.py`)

Modelo de tiempos determinista; los costos son **supuestos** (constantes del archivo):
palabra de 4 B, copia 1 µs, interrupción 5 µs, programar el DMA 10 µs, bloque DMA 4096 B.

* `simular_es(tecnica, bytes, t_dispositivo_us)` con `sondeo`, `interrupciones` y `dma`; devuelve tiempo total,
  CPU ocupada, CPU libre e interrupciones. `comparar_es` y `reporte_es`.
* `simular_bitacora(estrategia, registros, tam_registro, tam_bufer, intervalo_us)` con `sin_bufer`, `simple` y
  `doble`. Disco: 8000 µs de acceso y 100 B/µs. Informa accesos, tiempo total, tiempo detenido y registros/s.

| 4096 B | Dispositivo de 100 µs/palabra: total / CPU libre | Dispositivo de 2 µs/palabra: total / CPU libre |
|---|---|---|
| Sondeo | 103.424 ms / 0 % | 3.072 ms / 0 % |
| Interrupciones | 108.544 ms / 94.3 % | 8.192 ms / 25.0 % |
| DMA | 102.415 ms / 99.99 % | 2.063 ms / 99.3 % |

| Bitácora (1000 registros de 128 B) | Accesos | Total | Aplicación detenida |
|---|---|---|---|
| Sin búfer | 1000 | 8502.0 ms | 8002.0 ms |
| Búfer simple (4096 B) | 32 | 758.3 ms | 257.3 ms |
| Doble búfer | 32 | 513.0 ms | 4.0 ms |

## Semana 10 — Sistema de archivos (`src/archivos.py`)

* `DiscoSimulado(num_bloques, tam_bloque)`: asignación **contigua** (first fit), **enlazada** (4 B de puntero por
  bloque) e **indexada** (bloque índice). La asignación es atómica. `lecturas_para_bloque` da el costo de acceso.
* `SistemaArchivos`: reemplaza al `SistemaArchivosSimulado` de la Fase 1 (que solo tenía directorios). Archivos con
  contenido, dueño, grupo y permisos octales; directorios compartidos (como `/tmp`) solo dejan borrar al dueño.
  Si una sobrescritura no cabe, se conserva el contenido anterior.
* `comparar_asignacion(tamano)`: fragmenta igual un disco de 32 bloques × 64 B para cada método.
  Con 600 B: contigua **rechazada** (16 bloques libres, hueco mayor 4); enlazada 10 bloques, 10 lecturas, 40 B de
  desperdicio; indexada 11 bloques, 2 lecturas, 104 B.

## Shell

`ls [-l]`, `escribir <archivo> <"texto"> [método]`, `anexar`, `cat`, `rm`, `stat`, `chmod`, `disco`,
`metodo`, `asignacion [tamano_B]`, `es [bytes] [lento|rapido]`, `bitacora [registros] [bufer_B]`.
El disco del shell tiene 128 bloques × 128 B (un archivo indexado admite hasta 32 bloques = 4096 B).

## Pruebas
`tests/test_entrada_salida.py` (6) y `tests/test_archivos.py` (11).

## Limitaciones
No se modelan la planificación de disco, la caché de bloques, rutas con `/` en los nombres ni la persistencia.
