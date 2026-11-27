"""Panel interactivo (Streamlit) del modelo AMFE estacional.

Ejecutar:  streamlit run app_mantenimiento.py
Usa el mismo nucleo que el articulo (amfe_estacional.py), por lo que los
resultados del panel coinciden con las Tablas y Figuras del paper.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from amfe_estacional import (FLOTA_DEMO, INTERVALO_BASE_KM, NPR_CRITICO, ahorro_mensual,
                             calcular_amfe, evaluar_flota, factor_clima, indicadores,
                             pareto_fallas)

st.set_page_config(page_title="SGM Estacional - Virgen del Carmen", page_icon="🚌", layout="wide")
st.title("🚌 Sistema de Gestión de Mantenimiento Preventivo Estacional (AMFE-Python)")
st.markdown("**Empresa:** Transportes Turismo Virgen del Carmen E.I.R.L. | **Corredor:** "
            "Cajamarca – Celendín (Quillimbash) – Chachapoyas – Tarapoto")
st.divider()

# ---------------- Barra lateral ----------------
st.sidebar.header("🌧️ 1. Condiciones climáticas y de ruta")
mes = st.sidebar.selectbox("Mes de operación:", [
    "Enero (alta precipitación)", "Febrero (alta precipitación)", "Marzo (alta precipitación)",
    "Abril - Junio (transición)", "Julio - Septiembre (temporada seca)",
    "Octubre - Diciembre (lluvias moderadas)"])
precip = st.sidebar.slider("Precipitación acumulada semanal (mm):", 0, 150, 85, 5)
via = st.sidebar.radio("Estado de la superficie afirmada (Quillimbash):",
                       ["Seca / Estable", "Húmeda con baches leves",
                        "Saturada con lodo abrasivo y escorrentía"], index=2)
estado = "saturada" if "Saturada" in via else "humeda" if "Húmeda" in via else "seca"
es_temporada = mes.split(" ")[0] in ("Enero", "Febrero", "Marzo")

st.sidebar.divider()
st.sidebar.header("💰 2. Parámetros económicos (S/)")
c_hora = st.sidebar.number_input("Costo por hora de bus inoperativo (S/):", value=180, step=10)
c_corr = st.sidebar.number_input("Sobrecosto por auxilio/falla en ruta (S/):", value=1200, step=100)
n_buses = st.sidebar.number_input("Buses de la muestra:", value=4, min_value=1, step=1)

# ---------------- Motor ----------------
f = factor_clima(precip, estado, es_temporada)
df = calcular_amfe(f)
ind = indicadores(f)
ahorro = ahorro_mensual(f, c_hora, c_corr, int(n_buses))
st.sidebar.metric("Factor climático f", f"{f:.2f}")

# ---------------- KPI ----------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("NPR máximo detectado", int(df["NPR_actual"].max()),
          f"+{int(df['NPR_actual'].max() - df['NPR_seca'].max())} vs época seca", delta_color="inverse")
k2.metric("Inoperatividad mensual / bus", f"{ind['h_modelo']} h",
          f"-{ind['h_ahorradas']} h vs tradicional ({ind['h_trad']} h)")
k3.metric("Disponibilidad mecánica", f"{ind['disp_modelo']}%", f"+{ind['disp_recuperada']}% recuperado")
k4.metric(f"Ahorro mensual estimado ({int(n_buses)} buses)", f"S/ {ahorro:,.0f}", "Por reducción de fallas")
st.divider()

tab1, tab2, tab3 = st.tabs(["📋 1. Riesgo (NPR) y matriz AMFE", "📊 2. Pareto e inoperatividad",
                            "📉 3. Frecuencias e impacto global"])

with tab1:
    izq, der = st.columns([1.3, 1])
    with izq:
        st.subheader("Matriz AMFE dinámica y reajuste de frecuencias")
        st.dataframe(df[["Sistema", "NPR_seca", "NPR_actual", "Nivel_riesgo", "Intervalo_km", "Accion"]],
                     use_container_width=True, hide_index=True)
        st.download_button("📥 Descargar plan de mantenimiento (CSV)",
                           df.to_csv(index=False).encode("utf-8-sig"),
                           "plan_mantenimiento_estacional.csv", "text/csv")
    with der:
        fig, ax = plt.subplots(figsize=(6, 3.8))
        x = np.arange(len(df)); w = 0.35
        ax.bar(x - w / 2, df["NPR_seca"], w, label="Temporada seca", color="#5B9BD5")
        ax.bar(x + w / 2, df["NPR_actual"], w, label="Escenario actual", color="#D9534F")
        ax.axhline(NPR_CRITICO, color="#A94442", ls="--", lw=1, label="Umbral crítico")
        ax.set_xticks(x, df["Sistema"], fontsize=8); ax.set_ylabel("NPR"); ax.set_ylim(0, 330)
        ax.legend(fontsize=8); ax.grid(axis="y", ls=":", alpha=.5)
        st.pyplot(fig)

with tab2:
    p = pareto_fallas()
    horas = np.round(p["Horas_inop_mes"] * (0.25 + 0.75 * f), 1)
    a, b = st.columns(2)
    with a:
        st.subheader("Pareto de fallas por sistema")
        fig, ax = plt.subplots(figsize=(5.5, 4))
        ax.bar(p["Sistema"], p["Incidencia_pct"], color="#E67E22")
        ax2 = ax.twinx(); ax2.plot(p["Sistema"], p["Acumulado_pct"], "o-", color="#1B365D")
        ax.set_ylabel("Incidencia (%)"); ax2.set_ylabel("% acumulado"); ax2.set_ylim(0, 105)
        plt.setp(ax.get_xticklabels(), fontsize=7.5)
        st.pyplot(fig)
    with b:
        st.subheader("Horas de inoperatividad mensual por componente")
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.barh(p["Sistema"], horas, color="#E67E22", height=0.55); ax.invert_yaxis()
        ax.set_xlabel("Horas mensuales de paralización por bus"); ax.grid(axis="x", ls=":", alpha=.6)
        for i, v in enumerate(horas):
            ax.text(v + 0.2, i, f"{v} h", va="center", fontsize=8.5, fontweight="bold")
        st.pyplot(fig)
        st.caption(f"Total estimado: {horas.sum():.1f} h/mes por bus (escala por factor climático).")

with tab3:
    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Reajuste de frecuencia de revisión (km)")
        fig, ax = plt.subplots(figsize=(6, 4))
        y = np.arange(len(df)); h = 0.35
        ax.barh(y + h / 2, df["Intervalo_base_km"], h, label="Tradicional", color="#95A5A6")
        ax.barh(y - h / 2, df["Intervalo_km"], h, label="Modelo Python estacional", color="#27AE60")
        ax.set_yticks(y, df["Sistema"], fontsize=8.5); ax.invert_yaxis()
        ax.set_xlim(0, INTERVALO_BASE_KM * 1.25); ax.legend(fontsize=8); ax.grid(axis="x", ls=":", alpha=.5)
        st.pyplot(fig)
    with g2:
        st.subheader("Disponibilidad vs. inoperatividad")
        fig, ax = plt.subplots(figsize=(6, 4))
        cats = ["Disponibilidad (%)", "Inoperatividad (h/mes)"]
        t = [ind["disp_trad"], ind["h_trad"]]; m = [ind["disp_modelo"], ind["h_modelo"]]
        x = np.arange(2); w = 0.35
        ra = ax.bar(x - w / 2, t, w, label="Plan tradicional", color="#E74C3C")
        rb = ax.bar(x + w / 2, m, w, label="Modelo Python", color="#2ECC71")
        for r in list(ra) + list(rb):
            ax.annotate(f"{r.get_height():g}", (r.get_x() + r.get_width() / 2, r.get_height()),
                        xytext=(0, 3), textcoords="offset points", ha="center", fontweight="bold")
        ax.set_xticks(x, cats); ax.set_ylim(0, 110); ax.legend(fontsize=8); ax.grid(axis="y", ls=":", alpha=.5)
        st.pyplot(fig)

st.divider()
st.subheader("🚍 Monitoreo operativo de la flota de muestra (4 unidades)")
flota = st.data_editor(FLOTA_DEMO, use_container_width=True, hide_index=True)
intervalo_critico = int(df["Intervalo_km"].min())
st.dataframe(evaluar_flota(flota, intervalo_critico), use_container_width=True, hide_index=True)
