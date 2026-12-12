"""Simulación de Entrada/Salida (Módulo 4): sondeo, interrupciones, DMA y buffering.

Es un modelo de tiempos determinista: no usa dispositivos reales. Los costos son
supuestos explícitos (en microsegundos) para poder comparar las técnicas.

Parte 1 - Técnicas de E/S: cuánto tarda una transferencia y cuánta CPU consume.
Parte 2 - Buffering de la bitácora de auditoría: escribir registro por registro
frente a agrupar registros en bloques (búfer simple y búfer doble).
"""
from __future__ import annotations

from dataclasses import dataclass

TAM_PALABRA = 4          # B que entrega el dispositivo en cada operación
T_COPIA_US = 1           # µs que tarda la CPU en copiar una palabra a memoria
T_IRQ_US = 5             # µs de atender una interrupción (guardar contexto + rutina)
T_CONFIG_DMA_US = 10     # µs que tarda la CPU en programar el controlador DMA
TAM_BLOQUE_DMA = 4096    # B transferidos por cada orden DMA

# dispositivo -> µs que tarda en tener lista una palabra
DISPOSITIVOS = {"lento": 100, "rapido": 2}

TECNICAS = ("sondeo", "interrupciones", "dma")


@dataclass
class ResultadoES:
    tecnica: str
    bytes: int
    t_dispositivo_us: int
    tiempo_total_us: int
    cpu_ocupada_us: int
    interrupciones: int

    @property
    def cpu_libre(self) -> float:
        """Fracción del tiempo total en la que la CPU puede atender otros procesos."""
        return 1 - self.cpu_ocupada_us / self.tiempo_total_us


def simular_es(tecnica: str, num_bytes: int, t_dispositivo_us: int) -> ResultadoES:
    """Transfiere ``num_bytes`` desde un dispositivo con la técnica indicada.

    * sondeo: la CPU pregunta en bucle (espera activa) y luego copia cada palabra.
    * interrupciones: la CPU queda libre mientras el dispositivo trabaja, pero
      paga la rutina de interrupción y la copia por cada palabra.
    * dma: la CPU solo programa el controlador y atiende una interrupción por bloque.
    """
    if tecnica not in TECNICAS:
        raise ValueError(f"técnica desconocida: {tecnica} {TECNICAS}")
    if num_bytes <= 0 or t_dispositivo_us <= 0:
        raise ValueError("los bytes y el tiempo del dispositivo deben ser positivos")
    palabras = -(-num_bytes // TAM_PALABRA)
    espera = palabras * t_dispositivo_us
    if tecnica == "sondeo":
        total = espera + palabras * T_COPIA_US
        cpu, irqs = total, 0
    elif tecnica == "interrupciones":
        cpu = palabras * (T_IRQ_US + T_COPIA_US)
        total, irqs = espera + cpu, palabras
    else:
        irqs = -(-num_bytes // TAM_BLOQUE_DMA)
        cpu = irqs * (T_CONFIG_DMA_US + T_IRQ_US)
        total = espera + cpu
    return ResultadoES(tecnica, num_bytes, t_dispositivo_us, total, cpu, irqs)


def comparar_es(num_bytes: int, t_dispositivo_us: int) -> list[ResultadoES]:
    return [simular_es(t, num_bytes, t_dispositivo_us) for t in TECNICAS]


def reporte_es(resultados: list[ResultadoES]) -> str:
    r0 = resultados[0]
    lineas = [f"E/S: {r0.bytes} B, el dispositivo entrega {TAM_PALABRA} B cada {r0.t_dispositivo_us} µs",
              f"{'TÉCNICA':<16}{'TOTAL (ms)':>12}{'CPU (ms)':>11}{'CPU LIBRE':>11}{'IRQ':>8}"]
    for r in resultados:
        lineas.append(f"{r.tecnica:<16}{r.tiempo_total_us / 1000:>12.3f}{r.cpu_ocupada_us / 1000:>11.3f}"
                      f"{r.cpu_libre:>10.1%}{r.interrupciones:>8}")
    mejor = min(resultados, key=lambda r: r.cpu_ocupada_us)
    lineas.append(f"Menor uso de CPU: {mejor.tecnica}")
    lineas.append("Leyenda: ms = milisegundos, µs = microsegundos, IRQ = interrupciones atendidas")
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Buffering de la bitácora de auditoría
# ---------------------------------------------------------------------------
T_ACCESO_DISCO_US = 8000     # µs de posicionamiento (búsqueda + latencia rotacional)
BYTES_POR_US = 100           # tasa de transferencia del disco: 100 B/µs = 100 MB/s
T_COPIA_BUFER_US = 1         # µs de copiar un registro al búfer en RAM

ESTRATEGIAS_BUFER = ("sin_bufer", "simple", "doble")


@dataclass
class ResultadoBufer:
    estrategia: str
    registros: int
    accesos_disco: int
    tiempo_total_us: int       # hasta que el último registro queda en disco
    bloqueo_app_us: int        # tiempo que la aplicación estuvo detenida por el disco

    @property
    def registros_por_segundo(self) -> float:
        return self.registros / (self.tiempo_total_us / 1_000_000)


def _t_escritura(num_bytes: int) -> int:
    return T_ACCESO_DISCO_US + -(-num_bytes // BYTES_POR_US)


def simular_bitacora(
    estrategia: str, registros: int, tam_registro: int = 128,
    tam_bufer: int = 4096, intervalo_us: int = 500,
) -> ResultadoBufer:
    """La aplicación genera un registro cada ``intervalo_us`` y debe llevarlo a disco.

    * sin_bufer: cada registro es una escritura síncrona; la aplicación espera.
    * simple: se llena un búfer y la aplicación espera mientras se vacía.
    * doble: mientras un búfer se vacía en disco, la aplicación llena el otro;
      solo espera si completa el segundo antes de que termine el primero.
    """
    if estrategia not in ESTRATEGIAS_BUFER:
        raise ValueError(f"estrategia desconocida: {estrategia} {ESTRATEGIAS_BUFER}")
    if min(registros, tam_registro, tam_bufer) <= 0 or intervalo_us < 0:
        raise ValueError("parámetros de la bitácora inválidos")
    if tam_registro > tam_bufer:
        raise ValueError("un registro no puede ser mayor que el búfer")
    por_bloque = 1 if estrategia == "sin_bufer" else tam_bufer // tam_registro
    t = 0              # reloj de la aplicación
    disco_libre = 0    # instante en que el disco termina su escritura en curso
    bloqueo = accesos = pendientes = 0
    for i in range(1, registros + 1):
        t += intervalo_us
        if estrategia != "sin_bufer":
            t += T_COPIA_BUFER_US
        pendientes += 1
        if pendientes < por_bloque and i < registros:
            continue
        duracion = _t_escritura(pendientes * tam_registro)
        accesos += 1
        pendientes = 0
        if estrategia == "doble":
            espera = max(0, disco_libre - t)     # el otro búfer todavía no se vació
            t += espera
            disco_libre = t + duracion
        else:
            espera = duracion
            t += espera
            disco_libre = t
        bloqueo += espera
    return ResultadoBufer(estrategia, registros, accesos, max(t, disco_libre), bloqueo)


def comparar_bitacora(registros: int = 1000, **parametros: int) -> list[ResultadoBufer]:
    return [simular_bitacora(e, registros, **parametros) for e in ESTRATEGIAS_BUFER]


def reporte_bitacora(resultados: list[ResultadoBufer]) -> str:
    lineas = [f"Bitácora de auditoría: {resultados[0].registros} registros",
              f"{'ESTRATEGIA':<12}{'ACCESOS':>9}{'TOTAL (ms)':>13}{'APP DETENIDA (ms)':>19}{'REG/s':>10}"]
    for r in resultados:
        lineas.append(f"{r.estrategia:<12}{r.accesos_disco:>9}{r.tiempo_total_us / 1000:>13.1f}"
                      f"{r.bloqueo_app_us / 1000:>19.1f}{r.registros_por_segundo:>10.0f}")
    lineas.append("Leyenda: ACCESOS = escrituras físicas en disco, REG/s = registros por segundo")
    lineas.append("Aviso: lo que aún está en el búfer se pierde si el sistema cae antes de vaciarlo")
    return "\n".join(lineas)
