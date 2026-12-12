import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from distribuido import (CanalSeguro, ErrorRed, NodoCentral, Red, RelojLamport, Sucursal,  # noqa: E402
                         comparar_rpc, demo_nodos, simular_rpc)

CLAVE = bytes(range(32))


class TestRPC(unittest.TestCase):
    def test_sin_perdidas(self):
        for r in comparar_rpc(50, 0.0):
            self.assertEqual((r.confirmadas, r.duplicadas, r.mensajes), (50, 0, 100))
            self.assertEqual(r.latencia_promedio_ms, 40)
            self.assertEqual(r.saldo_final, r.saldo_correcto)

    def test_con_perdidas_la_deduplicacion_evita_cobros_dobles(self):
        sin, con = comparar_rpc(100, 0.1)
        self.assertEqual((sin.duplicadas, con.duplicadas), (17, 0))
        self.assertLess(sin.saldo_final, sin.saldo_correcto)
        self.assertEqual(con.saldo_final, con.saldo_correcto)

    def test_determinista(self):
        self.assertEqual(simular_rpc(60, 0.2, False).log, simular_rpc(60, 0.2, False).log)

    def test_consulta_y_errores_remotos(self):
        sucursal = Sucursal("lima", Red(), NodoCentral({"a": 100, "b": 0}))
        self.assertEqual(sucursal.llamar("saldo", cuenta="a").respuesta["valor"], 100)
        r = sucursal.llamar("transferir", origen="a", destino="b", monto=500)
        self.assertEqual(r.respuesta, {"ok": False, "error": "saldo insuficiente", "reloj": r.respuesta["reloj"]})
        self.assertFalse(sucursal.llamar("borrar").respuesta["ok"])

    def test_reloj_de_lamport(self):
        a, b = RelojLamport(), RelojLamport()
        marca = a.evento()
        for _ in range(5):
            b.evento()
        self.assertEqual(b.recibir(marca), 6)
        self.assertEqual(a.recibir(6), 7)


class TestCanal(unittest.TestCase):
    def test_confidencialidad_integridad_y_repeticion(self):
        emisor, receptor = CanalSeguro(CLAVE), CanalSeguro(CLAVE)
        trama = emisor.sellar({"monto": 500})
        self.assertNotIn(b"monto", trama)
        self.assertEqual(receptor.abrir(trama), {"monto": 500})
        with self.assertRaisesRegex(ErrorRed, "replay"):
            receptor.abrir(trama)
        mala = emisor.sellar({"monto": 1})
        with self.assertRaisesRegex(ErrorRed, "alterado"):
            receptor.abrir(mala[:-1] + bytes([mala[-1] ^ 1]))
        with self.assertRaises(ErrorRed):
            CanalSeguro(bytes(32)).abrir(emisor.sellar({}))


class TestProcesosReales(unittest.TestCase):
    def test_nodos_en_procesos_distintos(self):
        r = demo_nodos(2, 3)
        self.assertEqual((r.mensajes, r.total), (6, 600))
        self.assertEqual(len(set(r.pids_sucursales) | {r.pid_central}), 3)


if __name__ == "__main__":
    unittest.main()
