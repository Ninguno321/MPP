#!/usr/bin/env python3
# =====================================================================================
#  P4 - procesar_resultados.py
#  Procesa las salidas de bandwidthTest (cuestión 2) y de vectorAdd (cuestión 4) y genera
#  las gráficas (PNG) y las tablas (LaTeX) de la memoria.
#
#  Uso:   python3 procesar_resultados.py <carpeta_con_las_salidas>
#
#  Lee todos los ficheros .txt de la carpeta (da igual cómo se llamen):
#   - bandwidthTest: vale tanto la salida normal (tabla "Transfer Size / Bandwidth") como
#     la de --csv. Cada bloque dice si es Host to Device, Device to Host o Device to Device
#     y si la memoria es PAGEABLE o PINNED.
#   - vectorAdd: la salida normal ("[Vector Addition of N Elements]", "... blocks of T
#     threads", "Elapsed Time: X (ms)"). Si una configuración se ha ejecutado varias veces,
#     se hace la media.
#
#  Genera en la misma carpeta:
#   c2_paginable.png, c2_fijada.png, c2_tabla.tex, c2_resumen.csv
#   c4_tiempos.png,   c4_tabla.tex,  c4_resumen.csv
# =====================================================================================
import os
import re
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

if len(sys.argv) != 2:
    print("Uso: python3 procesar_resultados.py <carpeta_con_las_salidas>")
    sys.exit(1)
CARPETA = sys.argv[1]

# colores (paleta categórica validada) y marcadores distintos para no depender del color
SERIES = {
    "Host to Device":   ("Host → GPU",  "#257de0", "o"),
    "Device to Host":   ("GPU → host",  "#f47230", "s"),
    "Device to Device": ("GPU → GPU",   "#00b894", "^"),
}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

# ------------------------------------------------------------------ lectura de ficheros
bw = defaultdict(list)          # (memoria, tipo) -> [(bytes, MB/s)]
va = defaultdict(list)          # (nelem, tpb) -> [ms]

re_csv = re.compile(r"bandwidthTest-(D2D|D2H|H2D)(?:-(Paged|Pinned))?.*?Bandwidth = ([\d.]+) MB/s.*?Size = (\d+) bytes")
csv_tipo = {"D2D": "Device to Device", "D2H": "Device to Host", "H2D": "Host to Device"}

for nombre in sorted(os.listdir(CARPETA)):
    if not nombre.endswith(".txt"):
        continue
    tipo = memoria = None
    nelem = tpb = None
    for linea in open(os.path.join(CARPETA, nombre), errors="ignore"):
        # --- bandwidthTest, salida normal
        m = re.search(r"(Host to Device|Device to Host|Device to Device) Bandwidth", linea)
        if m:
            tipo = m.group(1)
            continue
        m = re.search(r"(PINNED|PAGEABLE) Memory Transfers", linea)
        if m:
            memoria = "fijada" if m.group(1) == "PINNED" else "paginable"
            continue
        m = re.match(r"\s+(\d+)\s+([\d.]+)\s*$", linea)
        if m and tipo and memoria:
            bw[(memoria, tipo)].append((int(m.group(1)), float(m.group(2))))
            continue
        # --- bandwidthTest, salida --csv
        m = re_csv.search(linea)
        if m:
            t = csv_tipo[m.group(1)]
            # en D2D no se indica la memoria: se toma la del nombre del fichero
            mem = {"Paged": "paginable", "Pinned": "fijada"}.get(m.group(2)) or \
                  ("fijada" if "pinned" in nombre.lower() else "paginable")
            bw[(mem, t)].append((int(m.group(4)), float(m.group(3))))
            continue
        # --- vectorAdd
        m = re.search(r"Vector Addition of (\d+) Elements", linea)
        if m:
            nelem, tpb = int(m.group(1)), None
            continue
        m = re.search(r"blocks of (\d+) threads", linea)
        if m:
            tpb = int(m.group(1))
            continue
        m = re.search(r"Elapsed Time: ([\d.]+)", linea)
        if m and nelem and tpb:
            va[(nelem, tpb)].append(float(m.group(1)))

def media(v):
    return sum(v) / len(v)

# ------------------------------------------------------------------ cuestión 2
if bw:
    resumen = {}
    for memoria, fichero, titulo in [("paginable", "c2_paginable.png", "Memoria paginable"),
                                     ("fijada", "c2_fijada.png", "Memoria fijada (pinned)")]:
        fig, ax = plt.subplots(figsize=(7, 4.2))
        hay = False
        for tipo, (etiqueta, color, marca) in SERIES.items():
            puntos = sorted(bw.get((memoria, tipo), []))
            if not puntos:
                continue
            hay = True
            # si hay varias medidas del mismo tamaño se hace la media
            agrup = defaultdict(list)
            for b, v in puntos:
                agrup[b].append(v)
            x = [b / 2**20 for b in sorted(agrup)]                # MB
            y = [media(agrup[b]) / 1024 for b in sorted(agrup)]   # GB/s
            resumen[(memoria, tipo)] = media(y)
            ax.plot(x, y, color=color, linewidth=2, marker=marca, markersize=4,
                    markevery=max(1, len(x) // 16), label=etiqueta)
        if not hay:
            plt.close(fig)
            continue
        ax.set_yscale("log")
        ax.set_xlabel("Tamaño del bloque transferido (MB)")
        ax.set_ylabel("Ancho de banda (GB/s, escala log.)")
        ax.set_title(titulo, loc="left")
        ax.grid(True, which="major", color="#dddddd", linewidth=0.6)
        ax.legend(frameon=False, loc="center right")
        fig.tight_layout()
        fig.savefig(os.path.join(CARPETA, fichero), dpi=200)
        plt.close(fig)
        print("Generada", fichero)

    # tabla resumen con las 6 medias
    with open(os.path.join(CARPETA, "c2_resumen.csv"), "w") as f:
        f.write("memoria,tipo,media_GBs\n")
        for (mem, tipo), v in sorted(resumen.items()):
            f.write(f"{mem},{tipo},{v:.3f}\n")
    filas = []
    for tipo, (etiqueta, _, _) in SERIES.items():
        p = resumen.get(("paginable", tipo))
        q = resumen.get(("fijada", tipo))
        f = lambda v: f"{v:.2f}" if v is not None else "--"
        mejora = f"{(q / p - 1) * 100:+.0f}\\,\\%".replace("-", "$-$") if p and q else "--"
        filas.append(f"{etiqueta.replace('→', '$\\rightarrow$')} & {f(p)} & {f(q)} & {mejora} \\\\")
    with open(os.path.join(CARPETA, "c2_tabla.tex"), "w") as f:
        f.write("% >>> DATO: generada por procesar_resultados.py\n")
        f.write("\\begin{table}[htbp]\n\\centering\n\\begin{tabular}{l|cc|c}\n\\toprule\n")
        f.write("\\textbf{Transferencia} & \\textbf{Paginable (GB/s)} & \\textbf{Fijada (GB/s)} & \\textbf{Diferencia} \\\\\n\\midrule\n")
        f.write("\n".join(filas) + "\n\\bottomrule\n\\end{tabular}\n")
        f.write("\\caption{Ancho de banda medio de cada tipo de transferencia, de 1 KB a 64 MB.}\n")
        f.write("\\label{tab:c2_resumen}\n\\end{table}\n")
    print("Generada c2_tabla.tex")
    for (mem, tipo), v in sorted(resumen.items()):
        print(f"   {mem:10s} {tipo:17s} {v:8.2f} GB/s")

# ------------------------------------------------------------------ cuestión 4
if va:
    tams = sorted({n for n, _ in va})
    hilos = sorted({t for _, t in va})
    with open(os.path.join(CARPETA, "c4_resumen.csv"), "w") as f:
        f.write("nelem,tpb,bloques,media_ms,repeticiones\n")
        for (n, t) in sorted(va):
            f.write(f"{n},{t},{(n + t - 1) // t},{media(va[(n, t)]):.4f},{len(va[(n, t)])}\n")
    # tabla: una fila por tamaño, una columna por hilos por bloque
    with open(os.path.join(CARPETA, "c4_tabla.tex"), "w") as f:
        f.write("% >>> DATO: generada por procesar_resultados.py\n")
        f.write("\\begin{table}[htbp]\n\\centering\n\\small\n")
        f.write("\\begin{tabular}{r|" + "c" * len(hilos) + "}\n\\toprule\n")
        f.write("\\textbf{nelem \\textbackslash{} tpb} & " + " & ".join(f"\\textbf{{{t}}}" for t in hilos) + " \\\\\n\\midrule\n")
        for n in tams:
            vals = [va.get((n, t)) for t in hilos]
            mejor = min(media(v) for v in vals if v)
            celdas = []
            for v in vals:
                if not v:
                    celdas.append("--")
                elif media(v) == mejor:
                    celdas.append(f"\\textbf{{{media(v):.3f}}}")
                else:
                    celdas.append(f"{media(v):.3f}")
            f.write(f"{n:,}".replace(",", ".") + " & " + " & ".join(celdas) + " \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")
        f.write("\\caption{Tiempo de ejecución de vectorAdd (ms) según el número de elementos (filas) y de hilos por bloque (columnas). En negrita, el menor tiempo de cada fila.}\n")
        f.write("\\label{tab:c4_tiempos}\n\\end{table}\n")
    print("Generada c4_tabla.tex")

    # gráfica: tiempo relativo al mejor de cada tamaño, para ver el efecto de los hilos
    fig, ax = plt.subplots(figsize=(7, 4.2))
    colores = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
    marcas = ["o", "s", "^", "D", "v", "P"]
    for i, n in enumerate(tams[-6:]):
        xs = [t for t in hilos if (n, t) in va]
        if len(xs) < 2:
            continue
        mejor = min(media(va[(n, t)]) for t in xs)
        ys = [media(va[(n, t)]) / mejor for t in xs]
        ax.plot(xs, ys, color=colores[i], marker=marcas[i], markersize=5, linewidth=2,
                label=f"{n:,} elem.".replace(",", "."))
    ax.set_xscale("log", base=2)
    ax.set_xticks(hilos)
    ax.set_xticklabels([str(t) for t in hilos])
    ax.set_xlabel("Hilos por bloque")
    ax.set_ylabel("Tiempo / mejor tiempo del mismo tamaño")
    ax.set_title("vectorAdd: efecto de los hilos por bloque", loc="left")
    ax.grid(True, color="#dddddd", linewidth=0.6)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(CARPETA, "c4_tiempos.png"), dpi=200)
    plt.close(fig)
    print("Generada c4_tiempos.png")
    for (n, t) in sorted(va):
        print(f"   nelem={n:<10} tpb={t:<5} t={media(va[(n, t)]):.4f} ms  ({len(va[(n, t)])} rep.)")

if not bw and not va:
    print("No he encontrado salidas de bandwidthTest ni de vectorAdd en", CARPETA)
