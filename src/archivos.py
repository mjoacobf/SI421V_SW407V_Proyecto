"""Sistema de archivos simplificado (Módulo 4): asignación de bloques y permisos.

El disco es una lista de bloques de tamaño fijo. Un archivo puede ubicarse con
tres métodos:

* contigua: bloques consecutivos (acceso directo en 1 lectura; sufre
  fragmentación externa).
* enlazada: bloques dispersos, cada uno guarda un puntero al siguiente (sin
  fragmentación externa; llegar al bloque k exige k+1 lecturas).
* indexada: un bloque índice guarda los punteros (acceso directo en 2 lecturas;
  gasta un bloque extra y limita el tamaño del archivo).

Los permisos siguen el modelo Unix: lectura/escritura/ejecución para dueño,
grupo y otros, expresados en octal (p. ej. 640). El superusuario ``root`` los
puede todos.
"""
from __future__ import annotations

from dataclasses import dataclass, field

METODOS = ("contigua", "enlazada", "indexada")
TAM_PUNTERO = 4  # B que ocupa un número de bloque


class ErrorSistemaArchivos(Exception):
    """Error al operar sobre el sistema de archivos simulado."""


class PermisoDenegado(ErrorSistemaArchivos):
    """El usuario no tiene el permiso necesario."""


@dataclass(frozen=True)
class Identidad:
    usuario: str
    grupo: str

    @property
    def es_root(self) -> bool:
        return self.usuario == "root"


ROOT = Identidad("root", "root")


# ---------------------------------------------------------------------------
# Disco y métodos de asignación
# ---------------------------------------------------------------------------
@dataclass
class Asignacion:
    metodo: str
    bloques: list[int]               # bloques de datos, en orden lógico
    bloque_indice: int | None = None

    @property
    def total_bloques(self) -> int:
        return len(self.bloques) + (0 if self.bloque_indice is None else 1)


class DiscoSimulado:
    def __init__(self, num_bloques: int = 64, tam_bloque: int = 64) -> None:
        if num_bloques <= 0 or tam_bloque <= TAM_PUNTERO:
            raise ValueError("geometría de disco inválida")
        self.num_bloques = num_bloques
        self.tam_bloque = tam_bloque
        self.datos: list[bytes | None] = [None] * num_bloques   # None = libre
        self.siguiente: dict[int, int | None] = {}              # punteros (enlazada)
        self.indices: dict[int, list[int]] = {}                 # bloques índice

    # -- consulta ---------------------------------------------------------
    def libres(self) -> list[int]:
        return [i for i, d in enumerate(self.datos) if d is None]

    def hueco_mayor(self) -> int:
        mayor = actual = 0
        for d in self.datos:
            actual = actual + 1 if d is None else 0
            mayor = max(mayor, actual)
        return mayor

    def capacidad_util(self, metodo: str) -> int:
        """Bytes de datos que caben en cada bloque según el método."""
        return self.tam_bloque - TAM_PUNTERO if metodo == "enlazada" else self.tam_bloque

    def max_punteros_indice(self) -> int:
        return self.tam_bloque // TAM_PUNTERO

    # -- escritura / lectura ---------------------------------------------
    def asignar(self, contenido: bytes, metodo: str) -> Asignacion:
        """Reserva bloques para ``contenido``. Es atómica: o cabe todo o no se toca nada."""
        if metodo not in METODOS:
            raise ValueError(f"método de asignación desconocido: {metodo} {METODOS}")
        util = self.capacidad_util(metodo)
        necesarios = max(1, -(-len(contenido) // util))
        libres = self.libres()
        extra = 1 if metodo == "indexada" else 0
        if metodo == "indexada" and necesarios > self.max_punteros_indice():
            raise ErrorSistemaArchivos(
                f"archivo demasiado grande para un bloque índice "
                f"({necesarios} bloques, máximo {self.max_punteros_indice()})")
        if len(libres) < necesarios + extra:
            raise ErrorSistemaArchivos(
                f"disco lleno: se necesitan {necesarios + extra} bloques, libres {len(libres)}")
        if metodo == "contigua":
            inicio = self._primer_hueco(necesarios)
            if inicio is None:
                raise ErrorSistemaArchivos(
                    f"fragmentación externa en disco: hay {len(libres)} bloques libres "
                    f"pero el mayor hueco contiguo es de {self.hueco_mayor()} (se piden {necesarios})")
            asignacion = Asignacion(metodo, list(range(inicio, inicio + necesarios)))
        elif metodo == "indexada":
            asignacion = Asignacion(metodo, libres[1:necesarios + 1], libres[0])
            self.datos[libres[0]] = b""
            self.indices[libres[0]] = list(asignacion.bloques)
        else:
            asignacion = Asignacion(metodo, libres[:necesarios])
        for n, bloque in enumerate(asignacion.bloques):
            self.datos[bloque] = contenido[n * util:(n + 1) * util]
            if metodo == "enlazada":
                ultimo = n == len(asignacion.bloques) - 1
                self.siguiente[bloque] = None if ultimo else asignacion.bloques[n + 1]
        return asignacion

    def _primer_hueco(self, n: int) -> int | None:
        racha = 0
        for i, d in enumerate(self.datos):
            racha = racha + 1 if d is None else 0
            if racha == n:
                return i - n + 1
        return None

    def liberar(self, asignacion: Asignacion) -> None:
        for b in asignacion.bloques:
            self.datos[b] = None
            self.siguiente.pop(b, None)
        if asignacion.bloque_indice is not None:
            self.datos[asignacion.bloque_indice] = None
            self.indices.pop(asignacion.bloque_indice, None)

    def leer(self, asignacion: Asignacion) -> bytes:
        return b"".join(self.datos[b] or b"" for b in asignacion.bloques)

    @staticmethod
    def lecturas_para_bloque(asignacion: Asignacion, k: int) -> int:
        """Accesos a disco necesarios para leer solo el bloque lógico ``k``."""
        if not 0 <= k < len(asignacion.bloques):
            raise ErrorSistemaArchivos(f"el archivo no tiene el bloque lógico {k}")
        return {"contigua": 1, "indexada": 2, "enlazada": k + 1}[asignacion.metodo]


# ---------------------------------------------------------------------------
# Árbol de directorios y archivos
# ---------------------------------------------------------------------------
@dataclass
class Nodo:
    dueno: str
    grupo: str
    modo: int


@dataclass
class Directorio(Nodo):
    hijos: dict[str, "Directorio | Archivo"] = field(default_factory=dict)


@dataclass
class Archivo(Nodo):
    asignacion: Asignacion = None  # type: ignore[assignment]
    tamano: int = 0


def modo_texto(modo: int) -> str:
    return "".join(letra if modo & (1 << (8 - i)) else "-" for i, letra in enumerate("rwx" * 3))


class SistemaArchivos:
    """Árbol de directorios con archivos guardados en un ``DiscoSimulado``.

    ``identidad`` es el usuario en sesión: todas las operaciones se validan contra él.
    """

    def __init__(self, disco: DiscoSimulado | None = None) -> None:
        self.disco = disco or DiscoSimulado()
        self.identidad = ROOT
        self.metodo = "indexada"
        self.raiz = Directorio("root", "root", 0o755)
        self.ruta: list[str] = []
        for nombre in ("bin", "home", "var", "tmp"):
            self.raiz.hijos[nombre] = Directorio("root", "root", 0o777 if nombre == "tmp" else 0o755)

    # -- permisos ---------------------------------------------------------
    def permite(self, nodo: Nodo, permiso: str, identidad: Identidad | None = None) -> bool:
        quien = identidad or self.identidad
        if quien.es_root:
            return True
        if quien.usuario == nodo.dueno:
            desplazamiento = 6
        elif quien.grupo == nodo.grupo:
            desplazamiento = 3
        else:
            desplazamiento = 0
        return bool((nodo.modo >> desplazamiento) & {"r": 4, "w": 2, "x": 1}[permiso])

    def _exigir(self, nodo: Nodo, permiso: str, que: str) -> None:
        if not self.permite(nodo, permiso):
            accion = {"r": "lectura", "w": "escritura", "x": "acceso"}[permiso]
            raise PermisoDenegado(f"permiso denegado: {self.identidad.usuario} no tiene {accion} sobre '{que}'")

    # -- navegación -------------------------------------------------------
    def _dir_actual(self) -> Directorio:
        nodo = self.raiz
        for parte in self.ruta:
            nodo = nodo.hijos[parte]  # type: ignore[assignment]
        return nodo

    @property
    def pwd(self) -> str:
        return "/" + "/".join(self.ruta)

    @staticmethod
    def _validar_nombre(nombre: str) -> None:
        if not nombre or "/" in nombre or nombre in (".", ".."):
            raise ErrorSistemaArchivos(f"nombre inválido: '{nombre}'")

    def buscar(self, nombre: str) -> "Directorio | Archivo":
        actual = self._dir_actual()
        self._exigir(actual, "x", self.pwd)
        if nombre not in actual.hijos:
            raise ErrorSistemaArchivos(f"no existe '{nombre}'")
        return actual.hijos[nombre]

    def _archivo(self, nombre: str) -> Archivo:
        nodo = self.buscar(nombre)
        if not isinstance(nodo, Archivo):
            raise ErrorSistemaArchivos(f"'{nombre}' es un directorio")
        return nodo

    def ls(self) -> list[str]:
        actual = self._dir_actual()
        self._exigir(actual, "r", self.pwd)
        return [n + ("/" if isinstance(h, Directorio) else "") for n, h in sorted(actual.hijos.items())]

    def ls_largo(self) -> list[str]:
        actual = self._dir_actual()
        self._exigir(actual, "r", self.pwd)
        lineas = []
        for nombre, h in sorted(actual.hijos.items()):
            es_dir = isinstance(h, Directorio)
            tamano = "-" if es_dir else f"{h.tamano} B"
            lineas.append(f"{'d' if es_dir else '-'}{modo_texto(h.modo)} {h.dueno:<8} {h.grupo:<10} "
                          f"{tamano:>8}  {nombre}{'/' if es_dir else ''}")
        return lineas

    def mkdir(self, nombre: str) -> None:
        self._validar_nombre(nombre)
        actual = self._dir_actual()
        self._exigir(actual, "w", self.pwd)
        if nombre in actual.hijos:
            raise ErrorSistemaArchivos(f"'{nombre}' ya existe")
        actual.hijos[nombre] = Directorio(self.identidad.usuario, self.identidad.grupo, 0o755)

    def cd(self, destino: str) -> None:
        if destino == "/":
            self.ruta = []
        elif destino == "..":
            if self.ruta:
                self.ruta.pop()
        else:
            actual = self._dir_actual()
            nodo = actual.hijos.get(destino)
            if not isinstance(nodo, Directorio):
                raise ErrorSistemaArchivos(f"no existe el directorio '{destino}'")
            self._exigir(nodo, "x", destino)
            self.ruta.append(destino)

    # -- archivos ---------------------------------------------------------
    def escribir(self, nombre: str, contenido: bytes, metodo: str | None = None,
                 anexar: bool = False) -> Archivo:
        """Crea o sobrescribe (o extiende, con ``anexar``) un archivo."""
        self._validar_nombre(nombre)
        actual = self._dir_actual()
        self._exigir(actual, "x", self.pwd)
        previo = actual.hijos.get(nombre)
        if previo is None:
            self._exigir(actual, "w", self.pwd)
            asignacion = self.disco.asignar(contenido, metodo or self.metodo)
            archivo = Archivo(self.identidad.usuario, self.identidad.grupo, 0o640, asignacion, len(contenido))
            actual.hijos[nombre] = archivo
            return archivo
        if not isinstance(previo, Archivo):
            raise ErrorSistemaArchivos(f"'{nombre}' es un directorio")
        self._exigir(previo, "w", nombre)
        anterior = self.disco.leer(previo.asignacion)
        if anexar:
            contenido = anterior + contenido
        metodo_previo = previo.asignacion.metodo
        self.disco.liberar(previo.asignacion)
        try:
            previo.asignacion = self.disco.asignar(contenido, metodo or metodo_previo)
        except ErrorSistemaArchivos:
            previo.asignacion = self.disco.asignar(anterior, metodo_previo)  # se conserva lo que había
            raise
        previo.tamano = len(contenido)
        return previo

    def anexar_bitacora(self, linea: str, nombre: str, grupo: str) -> None:
        """Escritura del *núcleo* en /var: el usuario en sesión no necesita (ni obtiene) permisos.

        El archivo queda como ``root:<grupo>`` 640, así que solo ese grupo y root lo leen.
        """
        identidad, ruta = self.identidad, self.ruta
        self.identidad, self.ruta = ROOT, ["var"]
        try:
            self.escribir(nombre, (linea + "\n").encode(), anexar=True).grupo = grupo
        finally:
            self.identidad, self.ruta = identidad, ruta

    def leer(self, nombre: str) -> bytes:
        archivo = self._archivo(nombre)
        self._exigir(archivo, "r", nombre)
        return self.disco.leer(archivo.asignacion)

    def borrar(self, nombre: str) -> None:
        nodo = self.buscar(nombre)
        actual = self._dir_actual()
        self._exigir(actual, "w", self.pwd)
        # como el "sticky bit": en un directorio compartido solo borra el dueño
        if actual.modo & 0o002 and not self.identidad.es_root and nodo.dueno != self.identidad.usuario:
            raise PermisoDenegado(f"permiso denegado: '{nombre}' pertenece a {nodo.dueno}")
        if isinstance(nodo, Directorio):
            if nodo.hijos:
                raise ErrorSistemaArchivos(f"el directorio '{nombre}' no está vacío")
        else:
            self.disco.liberar(nodo.asignacion)
        del actual.hijos[nombre]

    def chmod(self, modo: str, nombre: str) -> None:
        if len(modo) != 3 or any(c not in "01234567" for c in modo):
            raise ErrorSistemaArchivos(f"modo inválido '{modo}' (tres dígitos octales, p. ej. 640)")
        nodo = self.buscar(nombre)
        if not (self.identidad.es_root or nodo.dueno == self.identidad.usuario):
            raise PermisoDenegado("permiso denegado: solo el dueño o root cambian permisos")
        nodo.modo = int(modo, 8)

    def chown(self, usuario: str, grupo: str, nombre: str) -> None:
        if not self.identidad.es_root:
            raise PermisoDenegado("permiso denegado: solo root cambia el dueño")
        nodo = self.buscar(nombre)
        nodo.dueno, nodo.grupo = usuario, grupo

    def info(self, nombre: str) -> str:
        nodo = self.buscar(nombre)
        base = f"{nombre}: dueño {nodo.dueno}, grupo {nodo.grupo}, permisos {modo_texto(nodo.modo)} ({nodo.modo:03o})"
        if isinstance(nodo, Directorio):
            return base + ", directorio"
        a = nodo.asignacion
        detalle = f"\n  {nodo.tamano} B, asignación {a.metodo}, bloques de datos: {a.bloques}"
        if a.bloque_indice is not None:
            detalle += f", bloque índice: {a.bloque_indice}"
        ultimo = len(a.bloques) - 1
        detalle += (f"\n  lecturas de disco para llegar al último bloque: "
                    f"{self.disco.lecturas_para_bloque(a, ultimo)}")
        return base + detalle

    def mapa_disco(self) -> str:
        d = self.disco
        indices = set(d.indices)
        celdas = "".join("." if x is None else ("I" if i in indices else "#") for i, x in enumerate(d.datos))
        lineas = [f"Disco: {d.num_bloques} bloques x {d.tam_bloque} B, libres {len(d.libres())}, "
                  f"mayor hueco contiguo {d.hueco_mayor()} bloques"]
        lineas += [f"  {i:>4}  {celdas[i:i + 16]}" for i in range(0, len(celdas), 16)]
        lineas.append("  Leyenda: . libre, # datos, I bloque índice")
        return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Comparación cuantitativa de los métodos de asignación
# ---------------------------------------------------------------------------
@dataclass
class ResultadoAsignacion:
    metodo: str
    aceptado: bool
    bloques_usados: int
    lecturas_ultimo: int
    desperdicio: int      # B reservados que no contienen datos del archivo
    detalle: str = ""


def comparar_asignacion(tam_archivo: int = 600, num_bloques: int = 32,
                        tam_bloque: int = 64) -> list[ResultadoAsignacion]:
    """Fragmenta un disco de la misma forma para cada método y guarda un archivo en él.

    Primero se llena el disco con archivos de 4 bloques y se borra uno de cada
    dos, de modo que queda la mitad libre pero sin más de 4 bloques seguidos.
    """
    if tam_archivo <= 0:
        raise ValueError("el tamaño del archivo debe ser positivo")
    resultados = []
    for metodo in METODOS:
        disco = DiscoSimulado(num_bloques, tam_bloque)
        relleno = [disco.asignar(b"x" * (4 * tam_bloque), "contigua") for _ in range(num_bloques // 4)]
        for a in relleno[::2]:
            disco.liberar(a)
        try:
            a = disco.asignar(b"d" * tam_archivo, metodo)
        except ErrorSistemaArchivos as e:
            resultados.append(ResultadoAsignacion(metodo, False, 0, 0, 0, str(e)))
            continue
        resultados.append(ResultadoAsignacion(
            metodo, True, a.total_bloques, disco.lecturas_para_bloque(a, len(a.bloques) - 1),
            a.total_bloques * tam_bloque - tam_archivo))
    return resultados


def reporte_asignacion(resultados: list[ResultadoAsignacion], tam_archivo: int) -> str:
    lineas = [f"Asignación de un archivo de {tam_archivo} B en un disco fragmentado",
              f"{'MÉTODO':<10}{'BLOQUES':>9}{'LECT. ÚLTIMO':>14}{'DESPERDICIO (B)':>17}"]
    for r in resultados:
        if r.aceptado:
            lineas.append(f"{r.metodo:<10}{r.bloques_usados:>9}{r.lecturas_ultimo:>14}{r.desperdicio:>17}")
        else:
            lineas.append(f"{r.metodo:<10}  RECHAZADO: {r.detalle}")
    lineas.append("Leyenda: LECT. ÚLTIMO = lecturas de disco para llegar al último bloque; B = bytes")
    return "\n".join(lineas)
