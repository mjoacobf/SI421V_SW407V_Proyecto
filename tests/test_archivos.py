import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from archivos import (DiscoSimulado, ErrorSistemaArchivos, Identidad, PermisoDenegado,  # noqa: E402
                      ROOT, SistemaArchivos, comparar_asignacion, modo_texto)

ANA = Identidad("ana", "cajeros")
EVA = Identidad("eva", "cajeros")
LUIS = Identidad("luis", "auditoria")


class TestAsignacion(unittest.TestCase):
    def test_los_tres_metodos_recuperan_el_contenido(self):
        datos = bytes(range(256)) * 2
        for metodo in ("contigua", "enlazada", "indexada"):
            disco = DiscoSimulado(32, 64)
            a = disco.asignar(datos, metodo)
            self.assertEqual(disco.leer(a), datos)
            disco.liberar(a)
            self.assertEqual(len(disco.libres()), 32)

    def test_comparacion_en_disco_fragmentado(self):
        r = {x.metodo: x for x in comparar_asignacion(600)}
        self.assertFalse(r["contigua"].aceptado)
        self.assertIn("fragmentación externa", r["contigua"].detalle)
        self.assertEqual((r["enlazada"].bloques_usados, r["enlazada"].lecturas_ultimo), (10, 10))
        self.assertEqual((r["indexada"].bloques_usados, r["indexada"].lecturas_ultimo), (11, 2))
        self.assertEqual(r["enlazada"].desperdicio, 40)

    def test_asignacion_atomica_con_disco_lleno(self):
        disco = DiscoSimulado(4, 64)
        with self.assertRaisesRegex(ErrorSistemaArchivos, "disco lleno"):
            disco.asignar(b"x" * 256, "indexada")      # 4 de datos + 1 índice
        self.assertEqual(len(disco.libres()), 4)

    def test_limite_del_bloque_indice(self):
        with self.assertRaisesRegex(ErrorSistemaArchivos, "bloque índice"):
            DiscoSimulado(64, 16).asignar(b"x" * 100, "indexada")

    def test_sobrescribir_sin_espacio_conserva_el_original(self):
        fs = SistemaArchivos(DiscoSimulado(4, 64))
        fs.escribir("a", b"original", "contigua")
        with self.assertRaises(ErrorSistemaArchivos):
            fs.escribir("a", b"x" * 1000)
        self.assertEqual(fs.leer("a"), b"original")

    def test_anexar_y_borrar_liberan_bloques(self):
        fs = SistemaArchivos(DiscoSimulado(8, 64))
        fs.escribir("log", b"a" * 60)
        fs.escribir("log", b"b" * 60, anexar=True)
        self.assertEqual(fs.leer("log"), b"a" * 60 + b"b" * 60)
        fs.borrar("log")
        self.assertEqual(len(fs.disco.libres()), 8)


class TestPermisos(unittest.TestCase):
    def setUp(self):
        self.fs = SistemaArchivos()
        self.fs.cd("tmp")
        self.fs.identidad = ANA
        self.fs.escribir("saldo", b"1500")

    def test_dueno_grupo_y_otros_con_640(self):
        self.fs.identidad = EVA          # mismo grupo: solo lectura
        self.assertEqual(self.fs.leer("saldo"), b"1500")
        with self.assertRaises(PermisoDenegado):
            self.fs.escribir("saldo", b"0")
        self.fs.identidad = LUIS         # otros: nada
        with self.assertRaises(PermisoDenegado):
            self.fs.leer("saldo")
        self.fs.identidad = ROOT
        self.assertEqual(self.fs.leer("saldo"), b"1500")

    def test_chmod_solo_dueno_o_root(self):
        self.fs.identidad = EVA
        with self.assertRaises(PermisoDenegado):
            self.fs.chmod("666", "saldo")
        self.fs.identidad = ANA
        self.fs.chmod("644", "saldo")
        self.fs.identidad = LUIS
        self.assertEqual(self.fs.leer("saldo"), b"1500")
        with self.assertRaises(PermisoDenegado):
            self.fs.chown("luis", "auditoria", "saldo")

    def test_directorio_compartido_no_permite_borrar_lo_ajeno(self):
        self.fs.identidad = LUIS
        with self.assertRaises(PermisoDenegado):
            self.fs.borrar("saldo")

    def test_no_se_escribe_en_la_raiz(self):
        self.fs.cd("/")
        with self.assertRaises(PermisoDenegado):
            self.fs.mkdir("x")

    def test_texto_de_permisos(self):
        self.assertEqual(modo_texto(0o640), "rw-r-----")
        with self.assertRaises(ErrorSistemaArchivos):
            self.fs.chmod("999", "saldo")


if __name__ == "__main__":
    unittest.main()
