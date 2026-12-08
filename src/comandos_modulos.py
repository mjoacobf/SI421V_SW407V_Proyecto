"""Comandos del shell para los Módulos 4 (E/S y archivos), 5 (seguridad) y 6 (distribuidos).

``ComandosModulos`` es una clase complementaria de ``Shell``: usa ``registrar``,
``imprimir``, ``_entero``, ``fs``, ``seguridad``, ``llavero`` y ``banco``.
"""
from __future__ import annotations

import getpass
import sys

from archivos import METODOS, comparar_asignacion, reporte_asignacion
from distribuido import comparar_rpc, demo_canal_seguro, demo_nodos, reporte_rpc
from entrada_salida import (DISPOSITIVOS, comparar_bitacora, comparar_es, reporte_bitacora, reporte_es)
from seguridad import MODOS_CIFRADO
from virtualizacion import comparar_virtualizacion, reporte_virtualizacion


class ComandosModulos:
    def _registrar_comandos_modulos(self) -> None:
        for nombre, funcion, ayuda in (
            # Módulo 4: archivos
            ("escribir", self.cmd_escribir, "escribir <archivo> <\"texto\"> [contigua|enlazada|indexada]"),
            ("anexar", self.cmd_anexar, "anexar <archivo> <\"texto\">   Agrega una línea al archivo"),
            ("cat", self.cmd_cat, "cat <archivo>      Muestra el contenido"),
            ("rm", self.cmd_rm, "rm <nombre>        Borra un archivo o directorio vacío"),
            ("stat", self.cmd_stat, "stat <nombre>      Dueño, permisos y bloques"),
            ("chmod", self.cmd_chmod, "chmod <octal> <nombre>   Cambia permisos (p. ej. 640)"),
            ("chown", self.cmd_chown, "chown <usuario> <nombre>   Cambia el dueño (root)"),
            ("disco", self.cmd_disco, "disco             Mapa de bloques del disco simulado"),
            ("metodo", self.cmd_metodo, "metodo [contigua|enlazada|indexada]   Método de asignación por defecto"),
            ("asignacion", self.cmd_asignacion, "asignacion [tamano_B]   Compara los métodos de asignación"),
            # Módulo 4: E/S
            ("es", self.cmd_es, "es [bytes] [lento|rapido]   Sondeo vs. interrupciones vs. DMA"),
            ("bitacora", self.cmd_bitacora, "bitacora [registros] [bufer_B]   Efecto del buffering en los logs"),
            # Módulo 5
            ("login", self.cmd_login, "login <usuario> [clave]   Inicia sesión"),
            ("logout", self.cmd_logout, "logout            Cierra sesión (queda como invitado)"),
            ("whoami", self.cmd_whoami, "whoami            Usuario y grupo actuales"),
            ("usuarios", self.cmd_usuarios, "usuarios          Lista de usuarios"),
            ("useradd", self.cmd_useradd, "useradd <usuario> <grupo> <clave>   Crea un usuario (root)"),
            ("habilitar", self.cmd_habilitar, "habilitar <usuario>   Desbloquea una cuenta (root)"),
            ("auditoria", self.cmd_auditoria, "auditoria         Bitácora de seguridad (root o auditoria)"),
            ("cifrar", self.cmd_cifrar, "cifrar <archivo> [simetrico|asimetrico]   Crea <archivo>.enc"),
            ("descifrar", self.cmd_descifrar, "descifrar <archivo.enc>   Muestra el contenido original"),
            ("firmar", self.cmd_firmar, "firmar <archivo>  Crea la firma digital <archivo>.firma"),
            ("verificar", self.cmd_verificar, "verificar <archivo>   Comprueba la firma del dueño"),
            ("virtualizacion", self.cmd_virtualizacion, "virtualizacion [instancias]   Físico vs. VM vs. contenedor"),
            # Integración de los módulos
            ("transferir", self.cmd_transferir, "transferir <origen> <destino> <monto>   Transferencia por todos los módulos"),
            ("saldos", self.cmd_saldos, "saldos            Cuentas de demostración del banco"),
            # Módulo 6
            ("rpc", self.cmd_rpc, "rpc [transferencias] [perdida_%] [log]   RPC con red no confiable"),
            ("red_segura", self.cmd_red_segura, "red_segura        Cifrado, integridad y anti-repetición"),
            ("nodos", self.cmd_nodos, "nodos [sucursales] [mensajes]   Procesos reales con paso de mensajes"),
        ):
            self.registrar(nombre, funcion, ayuda)

    def _uso(self, texto: str) -> None:
        self.imprimir(f"uso: {texto}")

    def _opcional(self, args: list[str], i: int, defecto: int, campo: str) -> int:
        return self._entero(args[i], campo) if len(args) > i else defecto

    # -- archivos ---------------------------------------------------------
    def cmd_escribir(self, args: list[str]) -> None:
        if not 2 <= len(args) <= 3 or (len(args) == 3 and args[2] not in METODOS):
            self._uso("escribir <archivo> <\"texto\"> [contigua|enlazada|indexada]")
            return
        a = self.fs.escribir(args[0], args[1].encode(), args[2] if len(args) == 3 else None)
        self.imprimir(f"{args[0]}: {a.tamano} B en {a.asignacion.total_bloques} bloque(s), "
                      f"asignación {a.asignacion.metodo}")

    def cmd_anexar(self, args: list[str]) -> None:
        if len(args) != 2:
            self._uso("anexar <archivo> <\"texto\">")
            return
        a = self.fs.escribir(args[0], ("\n" + args[1]).encode(), anexar=True)
        self.imprimir(f"{args[0]}: ahora {a.tamano} B")

    def cmd_cat(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("cat <archivo>")
            return
        datos = self.fs.leer(args[0])
        try:
            texto = datos.decode()
        except UnicodeDecodeError:
            texto = f"<binario, {len(datos)} B> {datos.hex()[:64]}..."
        self.imprimir(texto)

    def cmd_rm(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("rm <nombre>")
            return
        self.fs.borrar(args[0])

    def cmd_stat(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("stat <nombre>")
            return
        self.imprimir(self.fs.info(args[0]))

    def cmd_chmod(self, args: list[str]) -> None:
        if len(args) != 2:
            self._uso("chmod <octal> <nombre>")
            return
        self.fs.chmod(*args)
        self.seguridad.registrar("chmod", True, f"{args[0]} {args[1]}")

    def cmd_chown(self, args: list[str]) -> None:
        if len(args) != 2:
            self._uso("chown <usuario> <nombre>")
            return
        usuario = self.seguridad.usuarios.get(args[0])
        if usuario is None:
            self.imprimir(f"no existe el usuario '{args[0]}'")
            return
        self.fs.chown(usuario.nombre, usuario.grupo, args[1])
        self.seguridad.registrar("chown", True, f"{args[0]} {args[1]}")

    def cmd_disco(self, args: list[str]) -> None:
        self.imprimir(self.fs.mapa_disco())

    def cmd_metodo(self, args: list[str]) -> None:
        if args:
            if args[0] not in METODOS:
                self._uso("metodo [contigua|enlazada|indexada]")
                return
            self.fs.metodo = args[0]
        self.imprimir(f"método de asignación por defecto: {self.fs.metodo}")

    def cmd_asignacion(self, args: list[str]) -> None:
        tamano = self._opcional(args, 0, 600, "tamano")
        self.imprimir(reporte_asignacion(comparar_asignacion(tamano), tamano))

    # -- E/S --------------------------------------------------------------
    def cmd_es(self, args: list[str]) -> None:
        num_bytes = self._opcional(args, 0, 4096, "bytes")
        elegidos = [args[1]] if len(args) > 1 else list(DISPOSITIVOS)
        if any(d not in DISPOSITIVOS for d in elegidos):
            self._uso("es [bytes] [lento|rapido]")
            return
        for d in elegidos:
            self.imprimir(f"--- dispositivo {d} ---")
            self.imprimir(reporte_es(comparar_es(num_bytes, DISPOSITIVOS[d])))

    def cmd_bitacora(self, args: list[str]) -> None:
        registros = self._opcional(args, 0, 1000, "registros")
        bufer = self._opcional(args, 1, 4096, "bufer")
        if registros > 1_000_000:
            raise ValueError("use como máximo 1000000 registros")
        self.imprimir(reporte_bitacora(comparar_bitacora(registros, tam_bufer=bufer)))

    # -- seguridad --------------------------------------------------------
    def cmd_login(self, args: list[str]) -> None:
        if not 1 <= len(args) <= 2:
            self._uso("login <usuario> [clave]")
            return
        if len(args) == 2:
            clave = args[1]
        elif self.entrada is sys.stdin and sys.stdin.isatty():
            clave = getpass.getpass("clave: ")
        else:
            self._uso("login <usuario> <clave>")
            return
        self.fs.identidad = self.seguridad.autenticar(args[0], clave)
        self.fs.ruta = []
        self.imprimir(f"sesión iniciada: {self.fs.identidad.usuario} ({self.fs.identidad.grupo})")

    def cmd_logout(self, args: list[str]) -> None:
        self.fs.identidad = self.seguridad.cerrar_sesion()
        self.fs.ruta = []
        self.imprimir("sesión cerrada; ahora eres 'invitado'")

    def cmd_whoami(self, args: list[str]) -> None:
        self.imprimir(f"{self.fs.identidad.usuario} (grupo {self.fs.identidad.grupo})")

    def cmd_usuarios(self, args: list[str]) -> None:
        self.imprimir(self.seguridad.usuarios_texto())

    def cmd_useradd(self, args: list[str]) -> None:
        if len(args) != 3:
            self._uso("useradd <usuario> <grupo> <clave>")
            return
        self.seguridad.crear_usuario(*args)
        self.imprimir(f"usuario '{args[0]}' creado")

    def cmd_habilitar(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("habilitar <usuario>")
            return
        self.seguridad.habilitar(args[0])
        self.imprimir(f"cuenta '{args[0]}' habilitada")

    def cmd_auditoria(self, args: list[str]) -> None:
        self.imprimir(self.seguridad.auditoria_texto())

    def cmd_cifrar(self, args: list[str]) -> None:
        modo = args[1] if len(args) == 2 else "simetrico"
        if not 1 <= len(args) <= 2 or modo not in MODOS_CIFRADO:
            self._uso("cifrar <archivo> [simetrico|asimetrico]")
            return
        sobre = self.llavero.cifrar(self.fs.leer(args[0]), self.fs.identidad.usuario, modo)
        destino = args[0] + ".enc"
        self.fs.escribir(destino, sobre, "indexada")
        self.seguridad.registrar("cifrar", True, f"{args[0]} ({modo})")
        self.imprimir(f"{destino}: {len(sobre)} B cifrados ({modo}) para {self.fs.identidad.usuario}")

    def cmd_descifrar(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("descifrar <archivo.enc>")
            return
        claro = self.llavero.descifrar(self.fs.leer(args[0]), self.fs.identidad.usuario)
        self.seguridad.registrar("descifrar", True, args[0])
        self.imprimir(claro.decode(errors="replace"))

    def cmd_firmar(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("firmar <archivo>")
            return
        usuario = self.fs.identidad.usuario
        firma = self.llavero.firmar(self.fs.leer(args[0]), usuario)
        contenido = usuario.encode() + b"\n" + firma.hex().encode()
        self.fs.escribir(args[0] + ".firma", contenido, "indexada")
        self.seguridad.registrar("firmar", True, args[0])
        self.imprimir(f"{args[0]}.firma: firmado por {usuario} (RSA-PSS)")

    def cmd_verificar(self, args: list[str]) -> None:
        if len(args) != 1:
            self._uso("verificar <archivo>")
            return
        datos = self.fs.leer(args[0])
        usuario, firma = self.fs.leer(args[0] + ".firma").decode().split("\n", 1)
        valida = self.llavero.verificar(datos, bytes.fromhex(firma), usuario)
        self.seguridad.registrar("verificar", valida, args[0])
        self.imprimir(f"firma de {usuario}: " + ("VÁLIDA" if valida else "INVÁLIDA (el archivo cambió)"))

    def cmd_virtualizacion(self, args: list[str]) -> None:
        self.imprimir(reporte_virtualizacion(comparar_virtualizacion(self._opcional(args, 0, 20, "instancias"))))

    # -- integración ------------------------------------------------------
    def cmd_transferir(self, args: list[str]) -> None:
        if len(args) != 3:
            self._uso("transferir <origen> <destino> <monto>")
            return
        self.banco.transferir(args[0], args[1], self._entero(args[2], "monto"), self.imprimir)

    def cmd_saldos(self, args: list[str]) -> None:
        self.imprimir(self.banco.saldos_texto())

    # -- distribuidos -----------------------------------------------------
    def cmd_rpc(self, args: list[str]) -> None:
        ver_log = bool(args) and args[-1] == "log"
        if ver_log:
            args = args[:-1]
        transferencias = self._opcional(args, 0, 100, "transferencias")
        perdida = self._opcional(args, 1, 10, "perdida") / 100
        if transferencias > 100_000:
            raise ValueError("use como máximo 100000 transferencias")
        resultados = comparar_rpc(transferencias, perdida)
        if ver_log:
            for linea in resultados[1].log[:30]:
                self.imprimir(linea)
            self.imprimir("(primeras 30 líneas, con deduplicación; L = reloj de Lamport)")
        self.imprimir(reporte_rpc(resultados))

    def cmd_red_segura(self, args: list[str]) -> None:
        demo_canal_seguro(self.imprimir)

    def cmd_nodos(self, args: list[str]) -> None:
        r = demo_nodos(self._opcional(args, 0, 3, "sucursales"), self._opcional(args, 1, 2, "mensajes"))
        for linea in r.log:
            self.imprimir(linea)
        self.imprimir(f"central (proceso {r.pid_central}) atendió {r.mensajes} mensajes cifrados de "
                      f"{len(r.pids_sucursales)} procesos distintos; total depositado: S/ {r.total}")
