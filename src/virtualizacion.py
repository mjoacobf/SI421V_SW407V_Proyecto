"""Nociones de virtualización (Módulo 5): servidores físicos, máquinas virtuales y contenedores.

Es un modelo de capacidad, no una medición: calcula cuánta memoria y tiempo de
arranque exige desplegar N instancias del servicio del banco con cada enfoque.
Todos los costos son SUPUESTOS declarados en ``PERFILES``.
"""
from __future__ import annotations

from dataclasses import dataclass

MEMORIA_HOST_MB = 32 * 1024
MEMORIA_APP_MB = 256


@dataclass(frozen=True)
class Perfil:
    nombre: str
    base_host_mb: int       # lo que consume el anfitrión (SO, hipervisor o motor)
    sobrecarga_mb: int      # memoria extra por instancia
    arranque_s: float       # tiempo de arranque de una instancia
    aislamiento: str
    cae_con_kernel: bool    # ¿un fallo del kernel de una instancia derriba a las demás?


PERFILES = (
    Perfil("fisico", 2048, MEMORIA_HOST_MB - MEMORIA_APP_MB - 2048, 120.0, "hardware propio", False),
    Perfil("maquina_virtual", 2048, 1024, 30.0, "kernel propio sobre hipervisor", False),
    Perfil("contenedor", 2048, 30, 1.0, "procesos aislados, kernel compartido", True),
)


@dataclass
class ResultadoDespliegue:
    perfil: Perfil
    pedidas: int
    capacidad: int            # máximo de instancias en un solo host
    hosts: int                # hosts necesarios para las pedidas
    memoria_mb: int           # memoria total consumida
    arranque_s: float         # arranque secuencial de todas
    afectadas_por_kernel: int  # instancias que caen si falla el kernel de una


def desplegar(perfil: Perfil, instancias: int) -> ResultadoDespliegue:
    if instancias <= 0:
        raise ValueError("el número de instancias debe ser positivo")
    por_instancia = MEMORIA_APP_MB + perfil.sobrecarga_mb
    capacidad = (MEMORIA_HOST_MB - perfil.base_host_mb) // por_instancia
    if perfil.nombre == "fisico":
        capacidad = 1
    hosts = -(-instancias // capacidad)
    return ResultadoDespliegue(
        perfil, instancias, capacidad, hosts,
        hosts * perfil.base_host_mb + instancias * por_instancia,
        instancias * perfil.arranque_s,
        min(instancias, capacidad) if perfil.cae_con_kernel else 1,
    )


def comparar_virtualizacion(instancias: int = 20) -> list[ResultadoDespliegue]:
    return [desplegar(p, instancias) for p in PERFILES]


def reporte_virtualizacion(resultados: list[ResultadoDespliegue]) -> str:
    lineas = [f"Despliegue de {resultados[0].pedidas} instancias del servicio ({MEMORIA_APP_MB} MB c/u) "
              f"en hosts de {MEMORIA_HOST_MB // 1024} GB (valores supuestos, no medidos)",
              f"{'ENFOQUE':<17}{'MÁX/HOST':>9}{'HOSTS':>7}{'MEMORIA (GB)':>14}{'ARRANQUE (s)':>14}{'CAEN':>6}"]
    for r in resultados:
        lineas.append(f"{r.perfil.nombre:<17}{r.capacidad:>9}{r.hosts:>7}{r.memoria_mb / 1024:>14.1f}"
                      f"{r.arranque_s:>14.0f}{r.afectadas_por_kernel:>6}")
    for r in resultados:
        lineas.append(f"  {r.perfil.nombre}: {r.perfil.aislamiento}")
    lineas.append("Leyenda: MÁX/HOST = instancias por servidor, CAEN = instancias afectadas por un fallo de kernel")
    return "\n".join(lineas)
