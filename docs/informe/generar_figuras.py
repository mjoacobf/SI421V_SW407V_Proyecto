"""Genera las figuras del informe de los Módulos 4 a 6 con datos del propio simulador.

Uso (desde la raíz del repositorio):  python docs/informe/generar_figuras.py
Requiere matplotlib (solo para las figuras; el simulador no lo usa).
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "..", "src"))

from archivos import comparar_asignacion  # noqa: E402
from distribuido import comparar_rpc  # noqa: E402
from entrada_salida import TECNICAS, comparar_bitacora, comparar_es  # noqa: E402
from virtualizacion import comparar_virtualizacion  # noqa: E402

GRANATE, AZUL, GRIS, TINTA, FONDO = "#7b1f2b", "#3b6ea5", "#8a8a8a", "#2b2b2b", "#f3e6e8"


def guardar(fig, nombre):
    fig.savefig(os.path.join(AQUI, "figuras", nombre), dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(nombre)


def barras(ax, etiquetas, valores, color, formato="{:.0f}"):
    b = ax.bar(etiquetas, valores, color=color)
    ax.bar_label(b, labels=[formato.format(v) for v in valores], fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)


def fig_arquitectura():
    fig, ax = plt.subplots(figsize=(8, 7.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(-14, 78)
    ax.axis("off")

    def zona(y, alto, titulo, color, fondo):
        ax.add_patch(plt.Rectangle((1, y), 98, alto, fc=fondo, ec=color, ls="--", lw=1.2))
        ax.text(2.5, y + alto - 2.5, titulo, color=color, fontsize=9, fontweight="bold", va="center")

    def caja(x, y, texto, ancho=21, negrita=False, fc=FONDO):
        ax.add_patch(FancyBboxPatch((x, y), ancho, 8.5, boxstyle="round,pad=0,rounding_size=0.8",
                                    fc=fc, ec=GRANATE, lw=1.5))
        ax.text(x + ancho / 2, y + 4.25, texto, ha="center", va="center", fontsize=8,
                color=TINTA, fontweight="bold" if negrita else "normal")

    zona(59, 18, "MODO USUARIO", GRIS, "#fafafa")
    zona(-13, 68, "NÚCLEO SIMULADO (modo kernel)", GRANATE, "#fbf3f4")
    caja(5, 61.5, "main.py\npunto de entrada")
    caja(33, 61.5, "shell.py\nCLI + tabla de comandos", 34, True)
    caja(74, 61.5, "comandos_modulos.py\ncomandos M4 a M6")
    for desde, hasta in ((26, 33), (74, 67)):
        ax.annotate("", (hasta, 65.7), (desde, 65.7), arrowprops=dict(arrowstyle="-|>", color=TINTA))
    ax.annotate("", (50, 55), (50, 61.5), arrowprops=dict(arrowstyle="-|>", color=TINTA))
    ax.text(51.5, 57, "llamadas al núcleo", fontsize=8, color=TINTA, va="center")
    filas = (
        (39, "M1 y M2", ("procesos.py\nPCB · 5 estados", "planificador.py\nFCFS·SJF·RR·Prio",
                         "demo_hilos.py\nfork vs. threading", "sincronizacion.py\nP-C · Filósofos · L-E")),
        (23, "M3 y M4", ("memoria.py\nContigua·Pág·Reempl.", "entrada_salida.py\nSondeo·IRQ·DMA·Búfer",
                         "archivos.py\nBloques · Permisos")),
        (7, "M5 y M6", ("seguridad.py\nLogin·Auditoría·Cifrado", "virtualizacion.py\nFísico·VM·Contenedor",
                        "distribuido.py\nRPC·Lamport·Procesos")),
    )
    for y, etiqueta, cajas in filas:
        ax.text(50, y + 10.5, etiqueta, ha="center", fontsize=8, color=GRANATE, fontstyle="italic")
        ancho = 22 if len(cajas) == 4 else 27
        hueco = (98 - ancho * len(cajas)) / (len(cajas) + 1)
        for i, texto in enumerate(cajas):
            caja(1 + hueco + i * (ancho + hueco), y, texto, ancho)
    ax.text(50, 3.5, "Integración", ha="center", fontsize=8, color=GRANATE, fontstyle="italic")
    caja(18, -10, "banco.py\ntransferir: M5 → M1 → M3 → M6 → M2 → M4", 64, True)
    ax.set_title("Figura 1. Arquitectura modular de NexusOS-Sim (Módulos 1 a 6)", loc="left", fontsize=11)
    guardar(fig, "fig1_arquitectura.png")


def fig_es():
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.4))
    tiempos = (1, 2, 5, 10, 20, 50, 100)
    for i, (tecnica, color, marca) in enumerate(zip(TECNICAS, (GRIS, GRANATE, AZUL), "^os")):
        r = [comparar_es(4096, t)[i] for t in tiempos]
        a.plot(tiempos, [x.cpu_libre * 100 for x in r], color=color, marker=marca, label=tecnica)
        b.plot(tiempos, [x.tiempo_total_us / 1000 for x in r], color=color, marker=marca, label=tecnica)
    for ax, titulo, eje in ((a, "CPU libre durante la transferencia", "CPU libre (%)"),
                            (b, "Duración de la transferencia", "tiempo total (ms)")):
        ax.set_xscale("log")
        ax.set_xticks(tiempos, [str(t) for t in tiempos])
        ax.set_xlabel("tiempo del dispositivo por palabra de 4 B (µs)")
        ax.set_ylabel(eje)
        ax.set_title(titulo, fontsize=9)
        ax.legend(title="Técnica", fontsize=8)
    b.set_yscale("log")
    fig.suptitle("Figura 9. Sondeo, interrupciones y DMA al transferir 4096 B", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "fig9_es.png")


def fig_bitacora():
    r = comparar_bitacora(1000)
    nombres = ["sin búfer", "búfer simple", "doble búfer"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
    barras(a, nombres, [x.tiempo_total_us / 1000 for x in r], GRANATE)
    barras(b, nombres, [x.bloqueo_app_us / 1000 for x in r], AZUL)
    for ax, titulo in ((a, "Tiempo hasta quedar en disco"), (b, "Tiempo con la aplicación detenida")):
        ax.set_title(titulo, fontsize=9)
        ax.set_xlabel("estrategia de escritura")
        ax.set_ylabel("tiempo (ms)")
    fig.suptitle("Figura 10. Bitácora de auditoría: 1000 registros de 128 B, búfer de 4096 B",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "fig10_bitacora.png")


def fig_asignacion():
    tamanos = (40, 100, 180, 250, 330, 460, 600, 700)
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
    for i, (nombre, color, marca) in enumerate((("contigua", GRIS, "^"), ("enlazada", GRANATE, "o"),
                                                ("indexada", AZUL, "s"))):
        r = [comparar_asignacion(t)[i] for t in tamanos]
        xs = [t for t, x in zip(tamanos, r) if x.aceptado]
        a.plot(xs, [x.lecturas_ultimo for x in r if x.aceptado], color=color, marker=marca, label=nombre)
        b.plot(xs, [x.desperdicio for x in r if x.aceptado], color=color, marker=marca, label=nombre)
    for ax, titulo, eje in ((a, "Lecturas para llegar al último bloque", "lecturas de disco"),
                            (b, "Espacio reservado sin datos", "desperdicio (B)")):
        ax.set_title(titulo, fontsize=9)
        ax.set_xlabel("tamaño del archivo (B)")
        ax.set_ylabel(eje)
        ax.legend(title="Método", fontsize=8)
    fig.suptitle("Figura 11. Asignación de archivos en un disco fragmentado (bloques de 64 B)",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "fig11_asignacion.png")


def fig_rpc():
    perdidas = (0, 5, 10, 20, 30)
    r = [comparar_rpc(100, p / 100) for p in perdidas]
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
    a.plot(perdidas, [x[0].duplicadas for x in r], color=GRANATE, marker="o", label="sin deduplicación")
    a.plot(perdidas, [x[1].duplicadas for x in r], color=AZUL, marker="s", label="con deduplicación")
    a.set_ylabel("transferencias aplicadas de más")
    a.set_title("Cobros duplicados (de 100 transferencias)", fontsize=9)
    a.legend(fontsize=8)
    b.plot(perdidas, [x[1].latencia_promedio_ms for x in r], color=TINTA, marker="o",
           label="latencia promedio")
    b.set_ylabel("latencia por llamada (ms)")
    b.set_title("Costo de los reintentos", fontsize=9)
    b.legend(fontsize=8)
    for ax in (a, b):
        ax.set_xlabel("probabilidad de perder un mensaje (%)")
    fig.suptitle("Figura 12. RPC sucursales–central sobre una red con pérdidas", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "fig12_rpc.png")


def fig_virtualizacion():
    r = comparar_virtualizacion(20)
    nombres = ["físico", "máquina virtual", "contenedor"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
    barras(a, nombres, [x.memoria_mb / 1024 for x in r], GRANATE, "{:.1f}")
    barras(b, nombres, [x.arranque_s for x in r], AZUL)
    for ax, titulo, eje in ((a, "Memoria total", "memoria (GB)"), (b, "Arranque secuencial", "tiempo (s)")):
        ax.set_title(titulo, fontsize=9)
        ax.set_xlabel("enfoque de despliegue")
        ax.set_ylabel(eje)
        ax.set_yscale("log")
    fig.suptitle("Figura 13. Desplegar 20 instancias (modelo con costos supuestos)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "fig13_virtualizacion.png")


if __name__ == "__main__":
    fig_arquitectura()
    fig_es()
    fig_bitacora()
    fig_asignacion()
    fig_rpc()
    fig_virtualizacion()
