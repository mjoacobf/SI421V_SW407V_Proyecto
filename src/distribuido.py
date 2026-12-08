"""Sistemas distribuidos (Módulo 6): sucursales y central de NexusBank.

* RPC simulado sobre una red con latencia y pérdida de mensajes (determinista
  gracias a una semilla): reintentos por tiempo de espera y comparación entre
  atender cada pedido repetido o deduplicarlo por identificador.
* Relojes lógicos de Lamport para ordenar eventos entre nodos.
* Canal seguro (AES-256-GCM): confidencialidad, integridad y rechazo de repeticiones.
* Demostración con procesos reales del sistema operativo (``multiprocessing``)
  que se comunican por paso de mensajes.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import random
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

LATENCIA_MS = 20          # un sentido, sucursal <-> central
TIMEOUT_MS = 100          # espera antes de reintentar
MAX_REINTENTOS = 5


class ErrorRed(Exception):
    """Fallo de comunicación o mensaje rechazado."""


class RelojLamport:
    def __init__(self) -> None:
        self.valor = 0

    def evento(self) -> int:
        self.valor += 1
        return self.valor

    def recibir(self, marca: int) -> int:
        self.valor = max(self.valor, marca) + 1
        return self.valor


# ---------------------------------------------------------------------------
# Canal seguro
# ---------------------------------------------------------------------------
class CanalSeguro:
    """Sella mensajes con una clave compartida y rechaza alterados o repetidos.

    Cada extremo usa su propia instancia (recuerda los nonces que ya recibió).
    """

    def __init__(self, clave: bytes) -> None:
        self._aes = AESGCM(clave)
        self._vistos: set[bytes] = set()

    def sellar(self, mensaje: dict) -> bytes:
        nonce = os.urandom(12)
        return nonce + self._aes.encrypt(nonce, json.dumps(mensaje).encode(), None)

    def abrir(self, trama: bytes) -> dict:
        nonce, cuerpo = trama[:12], trama[12:]
        try:
            claro = self._aes.decrypt(nonce, cuerpo, None)
        except (InvalidTag, ValueError):
            raise ErrorRed("mensaje rechazado: alterado o cifrado con otra clave") from None
        if nonce in self._vistos:
            raise ErrorRed("mensaje rechazado: repetición (replay)")
        self._vistos.add(nonce)
        return json.loads(claro)


# ---------------------------------------------------------------------------
# RPC sobre una red no confiable
# ---------------------------------------------------------------------------
class Red:
    """Red con latencia fija y probabilidad de perder cada mensaje."""

    def __init__(self, perdida: float = 0.0, latencia_ms: int = LATENCIA_MS, semilla: int = 7) -> None:
        if not 0 <= perdida < 1:
            raise ValueError("la probabilidad de pérdida debe estar en [0, 1)")
        self.perdida = perdida
        self.latencia_ms = latencia_ms
        self._azar = random.Random(semilla)
        self.enviados = 0
        self.perdidos = 0

    def entregar(self) -> bool:
        self.enviados += 1
        if self._azar.random() < self.perdida:
            self.perdidos += 1
            return False
        return True


class NodoCentral:
    """Servidor: guarda los saldos y ejecuta los procedimientos remotos."""

    def __init__(self, cuentas: dict[str, int], deduplicar: bool = True) -> None:
        self.cuentas = dict(cuentas)
        self.deduplicar = deduplicar
        self.reloj = RelojLamport()
        self.respuestas: dict[str, dict] = {}   # id de pedido -> respuesta ya dada
        self.ejecuciones: dict[str, int] = {}   # id de pedido -> veces que se aplicó

    def atender(self, pedido: dict) -> dict:
        self.reloj.recibir(pedido["reloj"])
        pid = pedido["id"]
        if self.deduplicar and pid in self.respuestas:
            return {**self.respuestas[pid], "reloj": self.reloj.evento()}
        try:
            resultado = {"ok": True, "valor": self._ejecutar(pid, pedido["metodo"], pedido["args"])}
        except (KeyError, ValueError, TypeError) as e:
            resultado = {"ok": False, "error": str(e)}
        self.respuestas[pid] = resultado
        return {**resultado, "reloj": self.reloj.evento()}

    def _ejecutar(self, pid: str, metodo: str, args: dict) -> int:
        if metodo == "saldo":
            return self.cuentas[args["cuenta"]]
        if metodo == "transferir":
            origen, destino, monto = args["origen"], args["destino"], args["monto"]
            if monto <= 0:
                raise ValueError("el monto debe ser positivo")
            if destino not in self.cuentas:
                raise ValueError(f"no existe la cuenta {destino}")
            if self.cuentas[origen] < monto:
                raise ValueError("saldo insuficiente")
            self.cuentas[origen] -= monto
            self.cuentas[destino] += monto
            self.ejecuciones[pid] = self.ejecuciones.get(pid, 0) + 1
            return self.cuentas[origen]
        raise ValueError(f"procedimiento desconocido: {metodo}")


@dataclass
class Llamada:
    ok: bool                 # llegó la respuesta
    respuesta: dict | None
    intentos: int
    duracion_ms: int


class Sucursal:
    """Cliente: *stub* RPC que reintenta cuando vence el tiempo de espera."""

    def __init__(self, nombre: str, red: Red, central: NodoCentral,
                 log: list[str] | None = None) -> None:
        self.nombre = nombre
        self.red = red
        self.central = central
        self.reloj = RelojLamport()
        self.log = log if log is not None else []
        self._contador = 0

    def llamar(self, metodo: str, **args) -> Llamada:
        self._contador += 1
        pid = f"{self.nombre}-{self._contador}"     # el mismo id en todos los reintentos
        duracion = 0
        for intento in range(1, MAX_REINTENTOS + 1):
            marca = self.reloj.evento()
            self.log.append(f"L={marca:<4} {self.nombre} -> central  {metodo} {pid} (intento {intento})")
            if self.red.entregar():
                respuesta = self.central.atender({"id": pid, "metodo": metodo, "args": args, "reloj": marca})
                if self.red.entregar():
                    marca = self.reloj.recibir(respuesta["reloj"])
                    self.log.append(f"L={marca:<4} {self.nombre} <- central  respuesta {pid}")
                    return Llamada(True, respuesta, intento, duracion + 2 * self.red.latencia_ms)
                self.log.append(f"       respuesta de {pid} PERDIDA")
            else:
                self.log.append(f"       pedido {pid} PERDIDO")
            duracion += TIMEOUT_MS
        return Llamada(False, None, MAX_REINTENTOS, duracion)


@dataclass
class ResultadoRPC:
    deduplicar: bool
    transferencias: int
    perdida: float
    confirmadas: int
    ejecuciones: int          # veces que la central movió dinero
    duplicadas: int           # ejecuciones de más
    mensajes: int
    latencia_promedio_ms: float
    saldo_final: int
    saldo_correcto: int
    log: list[str] = field(default_factory=list)


def simular_rpc(transferencias: int = 100, perdida: float = 0.1, deduplicar: bool = True,
                semilla: int = 7, monto: int = 10) -> ResultadoRPC:
    """Tres sucursales transfieren ``monto`` desde una cuenta común a través de una red con pérdidas."""
    if transferencias <= 0:
        raise ValueError("debe haber al menos una transferencia")
    inicial = transferencias * monto * (MAX_REINTENTOS + 1)
    central = NodoCentral({"origen": inicial, "destino": 0}, deduplicar)
    red = Red(perdida, semilla=semilla)
    log: list[str] = []
    sucursales = [Sucursal(n, red, central, log) for n in ("lima", "cusco", "piura")]
    llamadas = [sucursales[i % 3].llamar("transferir", origen="origen", destino="destino", monto=monto)
                for i in range(transferencias)]
    ejecuciones = sum(central.ejecuciones.values())
    distintas = len(central.ejecuciones)
    return ResultadoRPC(
        deduplicar, transferencias, perdida, sum(c.ok for c in llamadas), ejecuciones,
        ejecuciones - distintas, red.enviados,
        sum(c.duracion_ms for c in llamadas) / len(llamadas),
        central.cuentas["origen"], inicial - distintas * monto, log)


def comparar_rpc(transferencias: int = 100, perdida: float = 0.1, semilla: int = 7) -> list[ResultadoRPC]:
    return [simular_rpc(transferencias, perdida, d, semilla) for d in (False, True)]


def reporte_rpc(resultados: list[ResultadoRPC]) -> str:
    r0 = resultados[0]
    lineas = [f"RPC sucursales -> central: {r0.transferencias} transferencias, pérdida {r0.perdida:.0%} por mensaje, "
              f"latencia {LATENCIA_MS} ms, espera {TIMEOUT_MS} ms",
              f"{'SERVIDOR':<16}{'CONFIRM.':>9}{'EJECUC.':>9}{'DUPLIC.':>9}{'MENSAJES':>10}"
              f"{'LAT. (ms)':>11}{'DESCUADRE':>11}"]
    for r in resultados:
        nombre = "con dedup." if r.deduplicar else "sin dedup."
        lineas.append(f"{nombre:<16}{r.confirmadas:>9}{r.ejecuciones:>9}{r.duplicadas:>9}{r.mensajes:>10}"
                      f"{r.latencia_promedio_ms:>11.1f}{r.saldo_correcto - r.saldo_final:>11}")
    lineas.append("Leyenda: DUPLIC. = transferencias aplicadas de más, LAT. = latencia promedio por llamada, "
                  "DESCUADRE = dinero cobrado de más (unidades monetarias)")
    return "\n".join(lineas)


def demo_canal_seguro(imprimir=print) -> None:
    """Muestra qué ve un intruso y cómo se rechazan mensajes alterados o repetidos."""
    mensaje = {"metodo": "transferir", "origen": "001", "destino": "002", "monto": 500}
    clave = AESGCM.generate_key(bit_length=256)
    emisor, receptor = CanalSeguro(clave), CanalSeguro(clave)
    imprimir(f"sin cifrar, un intruso lee:  {json.dumps(mensaje)}")
    trama = emisor.sellar(mensaje)
    imprimir(f"cifrado, el intruso ve:      {trama.hex()[:64]}... ({len(trama)} B)")
    imprimir(f"la central abre:             {receptor.abrir(trama)}")
    alterada = emisor.sellar(mensaje)
    alterada = alterada[:-1] + bytes([alterada[-1] ^ 1])
    for etiqueta, t in (("mensaje alterado en 1 bit", alterada), ("mensaje reenviado", trama)):
        try:
            receptor.abrir(t)
            imprimir(f"{etiqueta}: ACEPTADO (fallo de seguridad)")
        except ErrorRed as e:
            imprimir(f"{etiqueta}: {e}")


# ---------------------------------------------------------------------------
# Nodos como procesos reales del sistema operativo
# ---------------------------------------------------------------------------
def _proceso_sucursal(conexion, clave: bytes, nombre: str, mensajes: int) -> None:
    """Código que ejecuta cada proceso hijo: envía depósitos y espera confirmación."""
    canal = CanalSeguro(clave)
    reloj = RelojLamport()
    try:
        for i in range(mensajes):
            conexion.send_bytes(canal.sellar({"sucursal": nombre, "pid": os.getpid(), "n": i + 1,
                                              "monto": 100, "reloj": reloj.evento()}))
            reloj.recibir(canal.abrir(conexion.recv_bytes())["reloj"])
    finally:
        conexion.close()


@dataclass
class ResultadoNodos:
    pid_central: int
    pids_sucursales: list[int]
    mensajes: int
    total: int
    log: list[str]


def demo_nodos(sucursales: int = 3, mensajes: int = 2, timeout_s: float = 20.0) -> ResultadoNodos:
    """Lanza una sucursal por proceso; la central (este proceso) las atiende por tuberías cifradas."""
    if not 1 <= sucursales <= 8 or not 1 <= mensajes <= 20:
        raise ValueError("use de 1 a 8 sucursales y de 1 a 20 mensajes")
    contexto = mp.get_context("spawn")
    clave = AESGCM.generate_key(bit_length=256)
    canal, reloj = CanalSeguro(clave), RelojLamport()
    hijos = []
    for i in range(sucursales):
        local, remoto = contexto.Pipe()
        proceso = contexto.Process(target=_proceso_sucursal,
                                   args=(remoto, clave, f"sucursal-{i + 1}", mensajes), daemon=True)
        proceso.start()
        remoto.close()
        hijos.append((local, proceso))
    log, total, pids = [], 0, []
    try:
        for ronda in range(mensajes):
            for conexion, proceso in hijos:
                if not conexion.poll(timeout_s):
                    raise ErrorRed("una sucursal no respondió a tiempo")
                pedido = canal.abrir(conexion.recv_bytes())
                marca = reloj.recibir(pedido["reloj"])
                total += pedido["monto"]
                if ronda == 0:
                    pids.append(pedido["pid"])
                log.append(f"L={marca:<3} central <- {pedido['sucursal']} (proceso {pedido['pid']}): "
                           f"depósito #{pedido['n']} de {pedido['monto']}")
                conexion.send_bytes(canal.sellar({"ok": True, "reloj": reloj.evento()}))
    finally:
        for conexion, proceso in hijos:
            proceso.join(timeout_s)
            if proceso.is_alive():
                proceso.terminate()
            conexion.close()
    return ResultadoNodos(os.getpid(), pids, len(log), total, log)
