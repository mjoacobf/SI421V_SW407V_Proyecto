"""Comandos del shell para los Módulos 4 (E/S y archivos).

``ComandosModulos`` es una clase complementaria de ``Shell``: usa ``registrar``,
``imprimir``, ``_entero`` y ``fs``.
"""
from __future__ import annotations

from archivos import METODOS, comparar_asignacion, reporte_asignacion
from entrada_salida import (DISPOSITIVOS, comparar_bitacora, comparar_es, reporte_bitacora, reporte_es)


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
            ("disco", self.cmd_disco, "disco             Mapa de bloques del disco simulado"),
            ("metodo", self.cmd_metodo, "metodo [contigua|enlazada|indexada]   Método de asignación por defecto"),
            ("asignacion", self.cmd_asignacion, "asignacion [tamano_B]   Compara los métodos de asignación"),
            # Módulo 4: E/S
            ("es", self.cmd_es, "es [bytes] [lento|rapido]   Sondeo vs. interrupciones vs. DMA"),
            ("bitacora", self.cmd_bitacora, "bitacora [registros] [bufer_B]   Efecto del buffering en los logs"),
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
