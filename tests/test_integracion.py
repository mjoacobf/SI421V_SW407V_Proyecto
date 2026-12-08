import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from procesos import Estado  # noqa: E402
from shell import Shell  # noqa: E402


class TestTransferencia(unittest.TestCase):
    def setUp(self):
        self.salida = io.StringIO()
        self.shell = Shell(io.StringIO(), self.salida)

    def correr(self, *lineas: str) -> str:
        self.salida.seek(0)
        self.salida.truncate()
        for linea in lineas:
            self.shell.ejecutar_linea(linea)
        return self.salida.getvalue()

    def test_recorre_los_modulos_y_cobra_una_sola_vez(self):
        out = self.correr("login ana Ana#2026", "transferir 001 002 500")
        for etiqueta in ("[M1", "[M2", "[M3", "[M4", "[M5", "[M6"):
            self.assertIn(etiqueta, out)
        cuentas = self.shell.banco.central.cuentas
        self.assertEqual((cuentas["001"], cuentas["002"]), (4500, 1500))
        self.assertIs(self.shell.gestor.obtener(1).estado, Estado.TERMINADO)
        self.assertEqual(self.shell.mem_paginada.marcos_libres(), 16)
        self.assertEqual([e.accion for e in self.shell.seguridad.eventos], ["login", "transferir"])

    def test_la_bitacora_solo_la_lee_auditoria(self):
        self.correr("login ana Ana#2026", "transferir 001 002 500", "cd var")
        self.assertIn("permiso denegado", self.correr("cat bitacora.log"))
        out = self.correr("login luis Audit#2026", "cd var", "cat bitacora.log")
        self.assertIn("tx-001 ana 001>002 S/500", out)

    def test_sin_permiso_o_sin_saldo_no_se_crea_nada(self):
        self.assertIn("permiso denegado", self.correr("login luis Audit#2026", "transferir 001 002 5"))
        self.assertIn("saldo insuficiente", self.correr("login root Root#2026", "transferir 002 001 99999"))
        self.assertFalse(self.shell.gestor.tabla)

    def test_con_la_cpu_ocupada_no_toca_al_otro_proceso(self):
        self.correr("crear otro 5", "despachar", "transferir 001 002 10")
        self.assertIs(self.shell.gestor.obtener(1).estado, Estado.EJECUCION)

    def test_si_falla_el_disco_no_se_cobra_y_se_libera_todo(self):
        disco = self.shell.fs.disco
        disco.datos = [b"x"] * disco.num_bloques
        self.assertIn("disco lleno", self.correr("transferir 001 002 500"))
        self.assertEqual(self.shell.banco.central.cuentas["001"], 5000)
        self.assertEqual(self.shell.mem_paginada.marcos_libres(), 16)

    def test_planificar_ignora_los_bloqueados(self):
        out = self.correr("crear a 24", "crear b 3", "despachar", "bloquear 1", "planificar fcfs")
        self.assertIn("Gantt: 0 | P2 | 3", out)

    def test_invitado_no_administra_procesos(self):
        out = self.correr("crear a 5", "logout", "kill 1")
        self.assertIn("permiso denegado", out)
        self.assertIs(self.shell.gestor.obtener(1).estado, Estado.LISTO)


if __name__ == "__main__":
    unittest.main()
