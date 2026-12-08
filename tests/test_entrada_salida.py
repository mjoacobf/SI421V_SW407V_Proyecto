import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from entrada_salida import (comparar_bitacora, comparar_es, reporte_bitacora, reporte_es,  # noqa: E402
                            simular_bitacora, simular_es)


class TestES(unittest.TestCase):
    def test_valores_dispositivo_lento(self):
        r = {x.tecnica: x for x in comparar_es(4096, 100)}
        self.assertEqual(r["sondeo"].cpu_ocupada_us, 1024 * 101)
        self.assertEqual(r["interrupciones"].cpu_ocupada_us, 1024 * 6)
        self.assertEqual(r["dma"].cpu_ocupada_us, 15)
        self.assertEqual(r["sondeo"].cpu_libre, 0)

    def test_interrupciones_pierden_en_tiempo_con_dispositivo_rapido(self):
        r = {x.tecnica: x for x in comparar_es(4096, 2)}
        self.assertGreater(r["interrupciones"].tiempo_total_us, r["sondeo"].tiempo_total_us)
        self.assertLess(r["dma"].tiempo_total_us, r["sondeo"].tiempo_total_us)

    def test_dma_una_interrupcion_por_bloque(self):
        self.assertEqual(simular_es("dma", 4096 * 3 + 1, 10).interrupciones, 4)

    def test_bitacora(self):
        r = {x.estrategia: x for x in comparar_bitacora(1000)}
        self.assertEqual(r["sin_bufer"].accesos_disco, 1000)
        self.assertEqual(r["simple"].accesos_disco, 32)     # 1000 / (4096 // 128)
        self.assertEqual(r["doble"].accesos_disco, 32)
        self.assertLess(r["simple"].tiempo_total_us, r["sin_bufer"].tiempo_total_us)
        self.assertLess(r["doble"].bloqueo_app_us, r["simple"].bloqueo_app_us)

    def test_reportes_con_unidades(self):
        self.assertIn("(ms)", reporte_es(comparar_es(64, 10)))
        self.assertIn("APP DETENIDA (ms)", reporte_bitacora(comparar_bitacora(10)))

    def test_errores(self):
        with self.assertRaises(ValueError):
            simular_es("magia", 10, 10)
        with self.assertRaises(ValueError):
            simular_es("dma", 0, 10)
        with self.assertRaises(ValueError):
            simular_bitacora("simple", 10, tam_registro=100, tam_bufer=50)


if __name__ == "__main__":
    unittest.main()
