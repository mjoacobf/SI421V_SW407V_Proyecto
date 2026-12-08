"""Seguridad y protección (Módulo 5): autenticación, control de acceso y cifrado.

* Las contraseñas nunca se guardan: solo la derivación PBKDF2-HMAC-SHA256 con
  sal aleatoria. La cuenta se bloquea tras varios intentos fallidos.
* El control de acceso a archivos (permisos rwx) está en ``archivos.py``; aquí
  viven los usuarios, sus grupos y la bitácora de auditoría.
* Cifrado con la librería ``cryptography`` (no se implementan algoritmos propios):
  - simétrico: AES-256-GCM (una sola clave secreta; cifra y autentica);
  - asimétrico: RSA-2048 OAEP envolviendo una clave AES (cifrado híbrido) y
    firmas RSA-PSS.

Las claves viven en memoria y se pierden al apagar el simulador.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from archivos import ROOT, Identidad

ITERACIONES_PBKDF2 = 100_000
MAX_INTENTOS = 3
MODOS_CIFRADO = ("simetrico", "asimetrico")
MAGIA = b"NXS1"
TAM_NONCE = 12

# Credenciales de DEMOSTRACIÓN del simulador: (usuario, grupo, clave).
USUARIOS_DEMO = (("root", "root", "Root#2026"),
                 ("ana", "cajeros", "Ana#2026"),
                 ("luis", "auditoria", "Audit#2026"))

INVITADO = Identidad("invitado", "invitados")


class ErrorSeguridad(Exception):
    """Fallo de autenticación, autorización o integridad."""


@dataclass
class Usuario:
    nombre: str
    grupo: str
    sal: bytes
    resumen: bytes
    fallos: int = 0
    bloqueado: bool = False


@dataclass
class Evento:
    numero: int
    usuario: str
    accion: str
    exito: bool
    detalle: str


class GestorSeguridad:
    """Base de usuarios, sesión actual y bitácora de auditoría."""

    def __init__(self, iteraciones: int = ITERACIONES_PBKDF2, con_demo: bool = True) -> None:
        self.iteraciones = iteraciones
        self.usuarios: dict[str, Usuario] = {}
        self.eventos: list[Evento] = []
        self.sesion: Identidad = ROOT      # consola de arranque (modo mantenimiento)
        if con_demo:
            for nombre, grupo, clave in USUARIOS_DEMO:
                self._alta(nombre, grupo, clave)

    # -- auditoría --------------------------------------------------------
    def registrar(self, accion: str, exito: bool, detalle: str = "", usuario: str | None = None) -> None:
        self.eventos.append(Evento(len(self.eventos) + 1, usuario or self.sesion.usuario,
                                   accion, exito, detalle))

    def puede_auditar(self) -> bool:
        return self.sesion.es_root or self.sesion.grupo == "auditoria"

    def auditoria_texto(self, ultimos: int = 15) -> str:
        if not self.puede_auditar():
            self.registrar("auditoria", False, "sin privilegio")
            raise ErrorSeguridad("solo root o el grupo auditoria leen la bitácora")
        lineas = [f"{'N.°':>4} {'USUARIO':<10} {'ACCIÓN':<12} {'OK':<3} DETALLE"]
        for e in self.eventos[-ultimos:]:
            lineas.append(f"{e.numero:>4} {e.usuario:<10} {e.accion:<12} {'sí' if e.exito else 'no':<3} {e.detalle}")
        return "\n".join(lineas)

    # -- usuarios y autenticación ----------------------------------------
    def _derivar(self, clave: str, sal: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", clave.encode(), sal, self.iteraciones)

    def _alta(self, nombre: str, grupo: str, clave: str) -> Usuario:
        sal = os.urandom(16)
        usuario = Usuario(nombre, grupo, sal, self._derivar(clave, sal))
        self.usuarios[nombre] = usuario
        return usuario

    def crear_usuario(self, nombre: str, grupo: str, clave: str) -> None:
        if not self.sesion.es_root:
            self.registrar("useradd", False, nombre)
            raise ErrorSeguridad("solo root crea usuarios")
        if not nombre.isalnum() or not grupo.isalnum():
            raise ErrorSeguridad("usuario y grupo deben ser alfanuméricos")
        if nombre in self.usuarios or nombre == INVITADO.usuario:
            raise ErrorSeguridad(f"el usuario '{nombre}' ya existe")
        if len(clave) < 8:
            raise ErrorSeguridad("la clave debe tener al menos 8 caracteres")
        self._alta(nombre, grupo, clave)
        self.registrar("useradd", True, f"{nombre} ({grupo})")

    def autenticar(self, nombre: str, clave: str) -> Identidad:
        """Verifica la clave y abre la sesión. El mensaje de error no revela si el usuario existe."""
        usuario = self.usuarios.get(nombre)
        if usuario is not None and usuario.bloqueado:
            self.registrar("login", False, "cuenta bloqueada", nombre)
            raise ErrorSeguridad(f"la cuenta '{nombre}' está bloqueada")
        sal = usuario.sal if usuario else b"\0" * 16
        resumen = self._derivar(clave, sal)       # se calcula siempre (tiempo similar)
        if usuario is None or not hmac.compare_digest(resumen, usuario.resumen):
            if usuario is not None:
                usuario.fallos += 1
                usuario.bloqueado = usuario.fallos >= MAX_INTENTOS and nombre != "root"
            self.registrar("login", False, "credenciales inválidas", nombre)
            raise ErrorSeguridad("usuario o clave incorrectos")
        usuario.fallos = 0
        self.sesion = Identidad(usuario.nombre, usuario.grupo)
        self.registrar("login", True)
        return self.sesion

    def cerrar_sesion(self) -> Identidad:
        self.registrar("logout", True)
        self.sesion = INVITADO
        return self.sesion

    def habilitar(self, nombre: str) -> None:
        if not self.sesion.es_root:
            self.registrar("habilitar", False, nombre)
            raise ErrorSeguridad("solo root desbloquea cuentas")
        if nombre not in self.usuarios:
            raise ErrorSeguridad(f"no existe el usuario '{nombre}'")
        self.usuarios[nombre].bloqueado = False
        self.usuarios[nombre].fallos = 0
        self.registrar("habilitar", True, nombre)

    def usuarios_texto(self) -> str:
        lineas = [f"{'USUARIO':<10} {'GRUPO':<12} ESTADO"]
        for u in self.usuarios.values():
            lineas.append(f"{u.nombre:<10} {u.grupo:<12} {'bloqueado' if u.bloqueado else 'activo'}")
        return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Cifrado
# ---------------------------------------------------------------------------
_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)


def clave_aleatoria() -> bytes:
    """Clave AES-256 nueva (la usa el canal entre sucursal y central)."""
    return AESGCM.generate_key(bit_length=256)


class Llavero:
    """Claves de cada usuario (se generan la primera vez que se necesitan)."""

    def __init__(self) -> None:
        self._simetricas: dict[str, bytes] = {}
        self._privadas: dict[str, rsa.RSAPrivateKey] = {}

    def simetrica(self, usuario: str) -> bytes:
        if usuario not in self._simetricas:
            self._simetricas[usuario] = AESGCM.generate_key(bit_length=256)
        return self._simetricas[usuario]

    def privada(self, usuario: str) -> rsa.RSAPrivateKey:
        if usuario not in self._privadas:
            self._privadas[usuario] = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        return self._privadas[usuario]

    # -- cifrar / descifrar ----------------------------------------------
    def cifrar(self, datos: bytes, usuario: str, modo: str = "simetrico") -> bytes:
        """Devuelve un sobre: cabecera (modo y dueño) + [clave envuelta] + nonce + criptograma."""
        if modo not in MODOS_CIFRADO:
            raise ValueError(f"modo de cifrado desconocido: {modo} {MODOS_CIFRADO}")
        nombre = usuario.encode()
        cabecera = MAGIA + (b"S" if modo == "simetrico" else b"A") + bytes([len(nombre)]) + nombre
        if modo == "simetrico":
            clave, envuelta = self.simetrica(usuario), b""
        else:
            clave = AESGCM.generate_key(bit_length=256)
            envuelta = self.privada(usuario).public_key().encrypt(clave, _OAEP)
        nonce = os.urandom(TAM_NONCE)
        return cabecera + envuelta + nonce + AESGCM(clave).encrypt(nonce, datos, cabecera)

    def descifrar(self, sobre: bytes, usuario: str) -> bytes:
        if len(sobre) < 6 or sobre[:4] != MAGIA or sobre[4:5] not in (b"S", b"A"):
            raise ErrorSeguridad("el archivo no está cifrado por NexusOS")
        fin = 6 + sobre[5]
        cabecera, resto = sobre[:fin], sobre[fin:]
        dueno = cabecera[6:].decode(errors="replace")
        if dueno != usuario:
            raise ErrorSeguridad(f"cifrado para '{dueno}': {usuario} no tiene la clave")
        try:
            if cabecera[4:5] == b"S":
                clave = self.simetrica(usuario)
            else:
                largo = self.privada(usuario).key_size // 8
                clave = self.privada(usuario).decrypt(resto[:largo], _OAEP)
                resto = resto[largo:]
            return AESGCM(clave).decrypt(resto[:TAM_NONCE], resto[TAM_NONCE:], cabecera)
        except (InvalidTag, ValueError):
            raise ErrorSeguridad("integridad violada: el contenido fue alterado o la clave no corresponde") from None

    # -- firma digital ----------------------------------------------------
    def firmar(self, datos: bytes, usuario: str) -> bytes:
        return self.privada(usuario).sign(datos, _PSS, hashes.SHA256())

    def verificar(self, datos: bytes, firma: bytes, usuario: str) -> bool:
        try:
            self.privada(usuario).public_key().verify(firma, datos, _PSS, hashes.SHA256())
        except InvalidSignature:
            return False
        return True


def medir_cifrado(tam: int = 1024 * 1024, repeticiones: int = 20) -> dict[str, float]:
    """Mide en ESTA máquina cuánto tardan las operaciones (ms, promedio)."""
    llavero = Llavero()
    llavero.privada("medicion")               # la generación de la clave no se cuenta aquí
    datos = os.urandom(tam)
    clave_aes = os.urandom(32)

    def cronometrar(funcion) -> float:
        inicio = time.perf_counter()
        for _ in range(repeticiones):
            funcion()
        return (time.perf_counter() - inicio) * 1000 / repeticiones

    publica = llavero.privada("medicion").public_key()
    envuelta = publica.encrypt(clave_aes, _OAEP)
    return {
        "aes_cifrar_archivo": cronometrar(lambda: llavero.cifrar(datos, "medicion")),
        "rsa_envolver_clave": cronometrar(lambda: publica.encrypt(clave_aes, _OAEP)),
        "rsa_abrir_clave": cronometrar(lambda: llavero.privada("medicion").decrypt(envuelta, _OAEP)),
        "pbkdf2_una_clave": cronometrar(
            lambda: hashlib.pbkdf2_hmac("sha256", b"clave", b"sal" * 6, ITERACIONES_PBKDF2)),
    }
