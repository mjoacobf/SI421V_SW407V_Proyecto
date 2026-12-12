import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from shell import Shell  # noqa: E402


def correr(*lineas: str) -> str:
    salida = io.StringIO()
    Shell(io.StringIO("\n".join(lineas) + "\n"), salida).ejecutar()
    return salida.getvalue()


class TestShell(unittest.TestCase):
    def test_help_y_exit(self):
        out = correr("help", "exit")
        self.assertIn("Comandos disponibles", out)
        self.assertIn("Apagando", out)

    def test_mkdir_ls_cd(self):
        self.assertIn("/banco", correr("mkdir banco", "cd banco", "pwd", "exit"))
        self.assertIn("banco/", correr("mkdir banco", "ls", "exit"))

    def test_mkdir_duplicado_no_rompe_el_shell(self):
        out = correr("mkdir home", "exit")
        self.assertIn("ya existe", out)
        self.assertIn("Apagando", out)

    def test_comando_desconocido(self):
        self.assertIn("comando no encontrado", correr("foo", "exit"))

    def test_archivos_y_permisos(self):
        out = correr('cd var', 'escribir log "tx 1"', "login ana Ana#2026", "cd var", "cat log", "exit")
        self.assertIn("permiso denegado", out)
        self.assertIn("ana@sim:/var$", out)

    def test_cifrado_desde_el_shell(self):
        out = correr("login ana Ana#2026", "cd home", "cd ana", 'escribir s "saldo 1500"',
                     "cifrar s asimetrico", "descifrar s.enc", "firmar s", "verificar s", "exit")
        self.assertIn("saldo 1500", out)
        self.assertIn("VÁLIDA", out)

    def test_comandos_de_es_seguridad_y_red(self):
        out = correr("es", "bitacora", "asignacion", "virtualizacion", "rpc", "red_segura",
                     "logout", "useradd x y Clave#123", "auditoria", "exit")
        for texto in ("Menor uso de CPU: dma", "APP DETENIDA", "RECHAZADO", "contenedor",
                      "con dedup.", "replay", "solo root crea usuarios", "solo root o el grupo auditoria"):
            self.assertIn(texto, out)

    def test_errores_de_los_modulos_no_rompen_el_shell(self):
        out = correr("cat nada", "rpc 10 100", "es abc", "login ana", "verificar x", "exit")
        self.assertEqual(out.count("error:"), 4)
        self.assertIn("Apagando", out)


if __name__ == "__main__":
    unittest.main()
