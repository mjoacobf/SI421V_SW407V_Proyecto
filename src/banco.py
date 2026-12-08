"""Transferencia bancaria de punta a punta: el hilo que une los módulos del simulador.

Una sola operación recorre, en orden:

    M5 control de acceso -> M1 proceso (PCB) -> M3 memoria -> M6 canal cifrado
    -> M2 candados de las cuentas -> M4 bitácora en disco -> M6 reintento sin
    cobro doble -> M5 auditoría -> M1/M3 fin del proceso y memoria liberada

No reimplementa nada: solo coordina las piezas de cada módulo.
"""
from __future__ import annotations

import threading
from typing import Callable

from archivos import PermisoDenegado, SistemaArchivos
from distribuido import CanalSeguro, NodoCentral, RelojLamport
from memoria import GestorPaginacion
from procesos import GestorProcesos
from seguridad import GestorSeguridad, clave_aleatoria

CUENTAS_DEMO = {"001": 5000, "002": 1000, "003": 750}   # saldos en soles (S/)
GRUPOS_QUE_TRANSFIEREN = ("root", "cajeros")
MEMORIA_TRANSFERENCIA = 512                             # B que ocupa el proceso
ARCHIVO_BITACORA = "bitacora.log"                       # en /var, solo auditoría


class ErrorBanco(Exception):
    """La transferencia no se puede realizar."""


class Banco:
    """Sucursal y central de NexusBank sobre el núcleo simulado."""

    def __init__(self, gestor: GestorProcesos, memoria: GestorPaginacion,
                 fs: SistemaArchivos, seguridad: GestorSeguridad) -> None:
        self.gestor = gestor
        self.memoria = memoria
        self.fs = fs
        self.seguridad = seguridad
        self.central = NodoCentral(CUENTAS_DEMO, deduplicar=True)
        self.candados = {cuenta: threading.Lock() for cuenta in CUENTAS_DEMO}
        clave = clave_aleatoria()
        self._emisor, self._receptor = CanalSeguro(clave), CanalSeguro(clave)
        self._reloj = RelojLamport()
        self._numero = 0

    def saldos_texto(self) -> str:
        lineas = [f"{'CUENTA':<8}{'SALDO (S/)':>12}"]
        lineas += [f"{c:<8}{s:>12}" for c, s in sorted(self.central.cuentas.items())]
        return "\n".join(lineas)

    def _validar(self, origen: str, destino: str, monto: int) -> None:
        cuentas = self.central.cuentas
        for cuenta in (origen, destino):
            if cuenta not in cuentas:
                raise ErrorBanco(f"no existe la cuenta {cuenta}")
        if origen == destino:
            raise ErrorBanco("la cuenta de origen y la de destino son la misma")
        if monto <= 0:
            raise ErrorBanco("el monto debe ser positivo")
        if cuentas[origen] < monto:
            raise ErrorBanco(f"saldo insuficiente: la cuenta {origen} tiene S/ {cuentas[origen]}")

    def transferir(self, origen: str, destino: str, monto: int,
                   imprimir: Callable[[str], None] = print) -> None:
        quien = self.fs.identidad
        if quien.grupo not in GRUPOS_QUE_TRANSFIEREN:
            raise PermisoDenegado(f"permiso denegado: {quien.usuario} no puede transferir (solo cajeros o root)")
        self._validar(origen, destino, monto)
        imprimir(f"[M5 seguridad]  {quien.usuario} ({quien.grupo}) tiene permiso para transferir")

        proceso = self.gestor.crear("transferencia", rafaga=4, prioridad=1)
        pid = proceso.pid
        imprimir(f"[M1 procesos]   PID {pid} creado (Listo)")
        try:
            tabla = self.memoria.asignar(pid, MEMORIA_TRANSFERENCIA)
            imprimir(f"[M3 memoria]    {MEMORIA_TRANSFERENCIA} B en los marcos {tabla.marcos}")
            if self.gestor.en_ejecucion is None:
                self.gestor.despachar(pid)
                imprimir(f"[M1 procesos]   PID {pid} en Ejecución")
            self._operar(pid, origen, destino, monto, imprimir)
        finally:
            self.gestor.terminar(pid)
            if pid in self.memoria.tablas:
                self.memoria.liberar(pid)
            imprimir(f"[M1/M3 fin]     PID {pid} Terminado y memoria liberada")

    def _operar(self, pid: int, origen: str, destino: str, monto: int,
                imprimir: Callable[[str], None]) -> None:
        self._numero += 1
        pedido = {"id": f"tx-{self._numero:03}", "metodo": "transferir",
                  "args": {"origen": origen, "destino": destino, "monto": monto},
                  "reloj": self._reloj.evento()}
        trama = self._emisor.sellar(pedido)
        recibido = self._receptor.abrir(trama)
        imprimir(f"[M6 red]        pedido {pedido['id']} viaja cifrado ({len(trama)} B) y la central lo abre")

        primero, segundo = sorted((origen, destino))
        with self.candados[primero], self.candados[segundo]:
            imprimir(f"[M2 sincroniz.] candados {primero} y {segundo} tomados en orden fijo (sin interbloqueo)")
            # La bitácora se escribe ANTES de mover el dinero: si el disco falla, no se cobra.
            en_cpu = self.gestor.en_ejecucion is self.gestor.obtener(pid)
            if en_cpu:
                self.gestor.bloquear(pid)
            linea = f"{pedido['id']} {self.fs.identidad.usuario} {origen}>{destino} S/{monto}"
            self.fs.anexar_bitacora(linea, ARCHIVO_BITACORA, "auditoria")
            if en_cpu:
                self.gestor.desbloquear(pid)
            imprimir(f"[M4 archivos]   registrado en /var/{ARCHIVO_BITACORA} (el proceso espera la E/S)")
            respuesta = self.central.atender(recibido)
            if not respuesta["ok"]:
                raise ErrorBanco(respuesta["error"])
            imprimir(f"[central]       S/ {monto} de {origen} a {destino}; saldo de {origen}: S/ {respuesta['valor']}")

            # Se simula que la respuesta se pierde y la sucursal reintenta con el mismo id.
            self.central.atender(self._receptor.abrir(self._emisor.sellar(pedido)))
            imprimir(f"[M6 red]        reintento de {pedido['id']}: la central no cobra dos veces "
                     f"(aplicada {self.central.ejecuciones[pedido['id']]} vez)")

        self.seguridad.registrar("transferir", True, f"{pedido['id']} {origen}>{destino} S/{monto}",
                                 self.fs.identidad.usuario)
        imprimir("[M5 auditoría]  operación registrada")
