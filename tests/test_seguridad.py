import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from seguridad import ErrorSeguridad, GestorSeguridad, Llavero  # noqa: E402
from virtualizacion import comparar_virtualizacion  # noqa: E402


class TestAutenticacion(unittest.TestCase):
    def setUp(self):
        self.g = GestorSeguridad(iteraciones=1000)

    def test_login_correcto_y_sin_clave_en_claro(self):
        self.assertEqual(self.g.autenticar("ana", "Ana#2026").grupo, "cajeros")
        u = self.g.usuarios["ana"]
        self.assertNotIn(b"Ana#2026", u.resumen + u.sal)

    def test_bloqueo_tras_tres_fallos_y_desbloqueo(self):
        for _ in range(3):
            with self.assertRaisesRegex(ErrorSeguridad, "incorrectos"):
                self.g.autenticar("ana", "mala")
        with self.assertRaisesRegex(ErrorSeguridad, "bloqueada"):
            self.g.autenticar("ana", "Ana#2026")
        self.g.habilitar("ana")
        self.g.autenticar("ana", "Ana#2026")

    def test_mismo_mensaje_para_usuario_inexistente(self):
        with self.assertRaisesRegex(ErrorSeguridad, "usuario o clave incorrectos"):
            self.g.autenticar("nadie", "x")

    def test_operaciones_reservadas_a_root(self):
        self.g.autenticar("ana", "Ana#2026")
        with self.assertRaises(ErrorSeguridad):
            self.g.crear_usuario("eva", "cajeros", "Clave#123")
        with self.assertRaises(ErrorSeguridad):
            self.g.auditoria_texto()
        self.g.autenticar("luis", "Audit#2026")
        self.assertIn("sin privilegio", self.g.auditoria_texto())


class TestCifrado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.llaves = Llavero()

    def test_ida_y_vuelta_en_ambos_modos(self):
        for modo in ("simetrico", "asimetrico"):
            sobre = self.llaves.cifrar(b"saldo 1500", "ana", modo)
            self.assertNotIn(b"saldo 1500", sobre)
            self.assertEqual(self.llaves.descifrar(sobre, "ana"), b"saldo 1500")

    def test_otro_usuario_no_descifra(self):
        sobre = self.llaves.cifrar(b"secreto", "ana")
        with self.assertRaisesRegex(ErrorSeguridad, "no tiene la clave"):
            self.llaves.descifrar(sobre, "luis")

    def test_alteracion_detectada(self):
        for modo in ("simetrico", "asimetrico"):
            sobre = bytearray(self.llaves.cifrar(b"secreto", "ana", modo))
            sobre[-1] ^= 1
            with self.assertRaisesRegex(ErrorSeguridad, "integridad"):
                self.llaves.descifrar(bytes(sobre), "ana")

    def test_firma(self):
        firma = self.llaves.firmar(b"transferir 500", "ana")
        self.assertTrue(self.llaves.verificar(b"transferir 500", firma, "ana"))
        self.assertFalse(self.llaves.verificar(b"transferir 900", firma, "ana"))


class TestVirtualizacion(unittest.TestCase):
    def test_contenedores_densos_pero_comparten_kernel(self):
        r = {x.perfil.nombre: x for x in comparar_virtualizacion(20)}
        self.assertEqual(r["fisico"].hosts, 20)
        self.assertEqual((r["maquina_virtual"].capacidad, r["contenedor"].capacidad), (24, 107))
        self.assertLess(r["contenedor"].memoria_mb, r["maquina_virtual"].memoria_mb)
        self.assertEqual(r["maquina_virtual"].afectadas_por_kernel, 1)
        self.assertEqual(r["contenedor"].afectadas_por_kernel, 20)


if __name__ == "__main__":
    unittest.main()
