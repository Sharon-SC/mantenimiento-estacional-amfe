"""Genera las figuras del articulo a partir del modelo (amfe_estacional.py).

Ya no hay cifras escritas a mano: todo se calcula con el mismo modelo que usa
el panel Streamlit, asi articulo, codigo y app son consistentes.
Salida: carpeta ./figuras (PNG, 220 dpi).
"""
import os

import matplotlib.pyplot as plt
import numpy as np

from amfe_estacional import (NPR_CRITICO, calcular_amfe, indicadores,
                             pareto_fallas, INTERVALO_BASE_KM)

os.makedirs("figuras", exist_ok=True)
AZUL, ROJO, VERDE, GRIS, NARANJA = "#5B9BD5", "#D9534F", "#27AE60", "#95A5A6", "#E67E22"
plt.rcParams.update({"font.size": 6.5, "axes.spines.top": False, "axes.spines.right": False})

df = calcular_amfe(1.0)
sist = [s.replace(" y ", "\ny ") for s in df["Sistema"]]


def guardar(fig, nombre):
    fig.tight_layout()
    fig.savefig(f"figuras/{nombre}.png", dpi=220)
    plt.close(fig)


# Figura 1: NPR seca vs lluvia
fig, ax = plt.subplots(figsize=(3.4, 2.3))
x, w = np.arange(len(df)), 0.36
r1 = ax.bar(x - w / 2, df["NPR_seca"], w, label="Temporada seca", color=AZUL)
r2 = ax.bar(x + w / 2, df["NPR_lluvia"], w, label="Temporada lluviosa", color=ROJO)
ax.axhline(NPR_CRITICO, color="#A94442", ls="--", lw=1.2, label=f"Umbral crítico (NPR ≥ {NPR_CRITICO})")
for r in list(r1) + list(r2):
    ax.annotate(int(r.get_height()), (r.get_x() + r.get_width() / 2, r.get_height()),
                xytext=(0, 3), textcoords="offset points", ha="center", fontsize=5.8, fontweight="bold")
ax.set_xticks(x, sist)
ax.set_ylabel("NPR = S × O × D")
ax.set_ylim(0, 335)
ax.grid(axis="y", ls=":", alpha=.6)
ax.legend(fontsize=5.8, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False)
guardar(fig, "fig_npr")

# Figura 2: Pareto
p = pareto_fallas()
fig, ax = plt.subplots(figsize=(3.4, 2.3))
ax.bar(p["Sistema"].str.replace(" y ", "\ny "), p["Incidencia_pct"], color=[ROJO, NARANJA, AZUL, GRIS])
ax.set_ylabel("Incidencia de fallas (%)")
ax.set_ylim(0, 105)
ax2 = ax.twinx()
ax2.plot(p["Sistema"].str.replace(" y ", "\ny "), p["Acumulado_pct"], "o-", color="#1B365D")
ax2.axhline(80, color="#1B365D", ls=":", lw=1)
ax2.set_ylim(0, 105)
ax2.set_ylabel("% acumulado")
ax2.spines["right"].set_visible(True)
for i, (v, a) in enumerate(zip(p["Incidencia_pct"], p["Acumulado_pct"])):
    ax.text(i, v + 1.5, f"{v}%", ha="center", fontweight="bold", fontsize=5.8)
    if i > 0:
        ax2.text(i, a + 3, f"{a}%", ha="center", color="#1B365D", fontsize=5.8)
guardar(fig, "fig_pareto")

# Figura 3: intervalos
fig, ax = plt.subplots(figsize=(3.4, 2.3))
y, h = np.arange(len(df)), 0.36
b1 = ax.barh(y + h / 2, df["Intervalo_base_km"], h, label="Tradicional (km rígido)", color=GRIS)
b2 = ax.barh(y - h / 2, df["Intervalo_km"], h, label="Modelo Python estacional", color=VERDE)
for b in list(b1) + list(b2):
    ax.annotate(f"{int(b.get_width()):,} km", (b.get_width(), b.get_y() + b.get_height() / 2),
                xytext=(4, 0), textcoords="offset points", va="center", fontsize=5.8, fontweight="bold")
ax.set_yticks(y, sist)
ax.invert_yaxis()
ax.set_xlim(0, INTERVALO_BASE_KM * 1.25)
ax.set_xlabel("Intervalo de inspección preventiva (km)")
ax.grid(axis="x", ls=":", alpha=.6)
ax.legend(fontsize=5.8, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
guardar(fig, "fig_intervalos")

# Figura 4: impacto operativo (pico de lluvias)
ind = indicadores(1.0)
fig, axs = plt.subplots(1, 2, figsize=(3.4, 2.0))
for a, titulo, v1, v2, u, lim in [
        (axs[0], "Inoperatividad (h/mes/bus)", ind["h_trad"], ind["h_modelo"], "h", 60),
        (axs[1], "Disponibilidad mecánica (%)", ind["disp_trad"], ind["disp_modelo"], "%", 110)]:
    bars = a.bar(["Tradicional", "Modelo\nPython"], [v1, v2], color=[ROJO, VERDE], width=0.55)
    for b in bars:
        a.annotate(f"{b.get_height():g}{u}", (b.get_x() + b.get_width() / 2, b.get_height()),
                   xytext=(0, 3), textcoords="offset points", ha="center", fontweight="bold")
    a.set_title(titulo, fontsize=9, fontweight="bold")
    a.set_ylim(0, lim)
    a.grid(axis="y", ls=":", alpha=.6)
guardar(fig, "fig_impacto")

# Figura 1 (flujo metodologico) - 2 filas para ancho de columna
fig, ax = plt.subplots(figsize=(3.4, 2.0))
ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
cajas = [(0.02, 0.58, "Fase 1\nCuestionario\nLikert"), (0.35, 0.58, "Fase 2\nMatriz AMFE\nNPR = S×O×D"),
         (0.68, 0.58, "Pareto y\nclasificación\nde riesgo"), (0.185, 0.08, "Fase 3\nModelo Python\n(pandas)"),
         (0.515, 0.08, "Plan estacional\n4 000 / 6 000 /\n10 000 km")]
for k, (x, y, t) in enumerate(cajas):
    ax.add_patch(plt.Rectangle((x, y), 0.30, 0.34, fc="#E8F6EE" if k == 4 else "#EAF1FB", ec="#1B365D", lw=0.8))
    ax.text(x + 0.15, y + 0.17, t, ha="center", va="center", fontsize=6)
for (x1, y1, x2, y2) in [(0.32, 0.75, 0.35, 0.75), (0.65, 0.75, 0.68, 0.75), (0.83, 0.58, 0.34, 0.42), (0.485, 0.25, 0.515, 0.25)]:
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#1B365D", lw=0.8))
guardar(fig, "fig_flujo")
print("Figuras generadas en ./figuras")
