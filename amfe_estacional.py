"""Modelo AMFE estacional en Python para Transportes Turismo Virgen del Carmen E.I.R.L.

Ruta: Cajamarca - Celendin (Quillimbash) - Chachapoyas - Tarapoto.

Este modulo es el NUCLEO del modelo. Lo usan:
  * app_mantenimiento.py -> panel interactivo (Streamlit)
  * graficos_amfe.py     -> figuras del articulo

Metodologia (resumen):
  1. Cada modo de falla tiene Severidad (S), Ocurrencia en seca (O_seca),
     Ocurrencia en lluvia (O_lluvia) y Deteccion (D), escala 1-10.
  2. Un factor climatico f en [0, 1] interpola la ocurrencia:
         O(f) = round_half_up(O_seca + (O_lluvia - O_seca) * f)
  3. NPR = S x O x D. Se clasifica con umbrales unicos (NPR_CRITICO, NPR_ALTO)
     y se asigna el intervalo de inspeccion (4,000 / 6,000 / 10,000 km).
  4. Indicadores operativos (horas de inoperatividad, disponibilidad) y
     ahorro economico se calibran en los extremos f = 0 (seca) y f = 1 (pico
     de lluvias) con los valores reportados en el articulo (48 h -> 12 h,
     74 % -> 92 %).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# PARAMETROS UNICOS DEL MODELO (una sola fuente de verdad)
# --------------------------------------------------------------------------
NPR_CRITICO = 250  # NPR >= 250  -> CRÍTICO  -> inspeccion cada 4,000 km
NPR_ALTO = 150     # NPR >= 150  -> ALTO     -> inspeccion cada 6,000 km
INTERVALO_BASE_KM = 10_000
INTERVALOS_KM = {"CRÍTICO": 4_000, "ALTO": 6_000, "MODERADO": 10_000}

# Calibracion operativa (supuestos del modelo, validar con registros reales)
HORAS_INOP_TRADICIONAL = (12.0, 48.0)  # (f=0, f=1) horas/mes/bus
HORAS_INOP_MODELO = (8.0, 12.0)        # (f=0, f=1) horas/mes/bus
DISP_TRADICIONAL = (92.0, 74.0)        # (f=0, f=1) %
DISP_MODELO = (94.0, 92.0)             # (f=0, f=1) %

DATOS_AMFE = [
    {"Sistema": "Frenos",
     "Modo_Falla": "Pérdida de eficiencia por humedad y lodo abrasivo",
     "S": 9, "O_seca": 3, "O_lluvia": 8, "D": 4,
     "Incidencia_pct": 32, "Horas_inop_mes": 15.0},
    {"Sistema": "Suspensión",
     "Modo_Falla": "Fatiga y rotura de muelles en baches inundados",
     "S": 8, "O_seca": 3, "O_lluvia": 7, "D": 5,
     "Incidencia_pct": 28, "Horas_inop_mes": 14.0},
    {"Sistema": "Dirección",
     "Modo_Falla": "Desalineación y holgura en terminales/rótulas",
     "S": 7, "O_seca": 4, "O_lluvia": 7, "D": 4,
     "Incidencia_pct": 22, "Horas_inop_mes": 11.0},
    {"Sistema": "Neumáticos y Chasis",
     "Modo_Falla": "Cortes laterales por rocas ocultas y corrosión",
     "S": 6, "O_seca": 3, "O_lluvia": 6, "D": 3,
     "Incidencia_pct": 18, "Horas_inop_mes": 8.0},
]


# --------------------------------------------------------------------------
# 1. FACTOR CLIMATICO
# --------------------------------------------------------------------------
def factor_clima(precipitacion_mm: float = 0.0,
                 estado_via: str = "seca",
                 es_temporada_lluvias: bool = False) -> float:
    """Devuelve f en [0, 1] a partir de la lluvia semanal (mm) y el estado de la via.

    estado_via: "seca" | "humeda" | "saturada" (tramo afirmado de Quillimbash).
    """
    f = min(1.0, max(0.0, precipitacion_mm / 100.0))
    if estado_via == "saturada":
        f = max(f, 0.85)
    elif estado_via == "humeda":
        f = max(f, 0.45)
    if es_temporada_lluvias:  # enero-marzo: como minimo via saturada
        f = max(f, 0.85)
    return round(f, 2)


# --------------------------------------------------------------------------
# 2. MATRIZ AMFE + NPR + PLAN DE INSPECCION
# --------------------------------------------------------------------------
def clasificar_npr(npr: float) -> tuple[str, int, str]:
    """Nivel de riesgo, intervalo (km) y accion preventiva segun el NPR."""
    if npr >= NPR_CRITICO:
        return ("CRÍTICO", INTERVALOS_KM["CRÍTICO"],
                "Inspección urgente cada 4,000 km / post-ruta con lodo")
    if npr >= NPR_ALTO:
        return ("ALTO", INTERVALOS_KM["ALTO"],
                "Inspección reforzada cada 6,000 km (alineación/juego)")
    return ("MODERADO", INTERVALOS_KM["MODERADO"],
            "Mantenimiento estándar cada 10,000 km")


def calcular_amfe(f: float = 1.0) -> pd.DataFrame:
    """Matriz AMFE estacional para un factor climatico f (0 = seca, 1 = pico)."""
    df = pd.DataFrame(DATOS_AMFE)
    # redondeo "half up" (igual que Excel) para que app, paper y plantilla coincidan
    df["O_actual"] = np.floor(df["O_seca"] + (df["O_lluvia"] - df["O_seca"]) * f + 0.5).astype(int)
    df["NPR_seca"] = df["S"] * df["O_seca"] * df["D"]
    df["NPR_lluvia"] = df["S"] * df["O_lluvia"] * df["D"]
    df["NPR_actual"] = df["S"] * df["O_actual"] * df["D"]
    plan = df["NPR_actual"].apply(clasificar_npr)
    df["Nivel_riesgo"] = [p[0] for p in plan]
    df["Intervalo_km"] = [p[1] for p in plan]
    df["Accion"] = [p[2] for p in plan]
    df["Intervalo_base_km"] = INTERVALO_BASE_KM
    return df.sort_values("NPR_actual", ascending=False).reset_index(drop=True)


def evaluar_mantenimiento_estacional(precipitacion_mm: float,
                                     es_temporada_lluvias: bool = True,
                                     estado_via: str = "seca") -> pd.DataFrame:
    """Funcion principal (compatible con la version previa del articulo)."""
    f = factor_clima(precipitacion_mm, estado_via, es_temporada_lluvias)
    df = calcular_amfe(f)
    print(f"=== REPORTE DE MANTENIMIENTO ESTACIONAL (f = {f:.2f}) ===")
    print(f"Precipitacion semanal registrada: {precipitacion_mm} mm\n")
    return df[["Sistema", "Modo_Falla", "NPR_seca", "NPR_actual",
               "Nivel_riesgo", "Intervalo_base_km", "Intervalo_km", "Accion"]]


# --------------------------------------------------------------------------
# 3. PARETO DE FALLAS
# --------------------------------------------------------------------------
def pareto_fallas() -> pd.DataFrame:
    df = pd.DataFrame(DATOS_AMFE)[["Sistema", "Incidencia_pct", "Horas_inop_mes"]]
    df = df.sort_values("Incidencia_pct", ascending=False).reset_index(drop=True)
    df["Acumulado_pct"] = df["Incidencia_pct"].cumsum()
    return df


# --------------------------------------------------------------------------
# 4. INDICADORES OPERATIVOS Y ECONOMICOS
# --------------------------------------------------------------------------
def _interp(par: tuple[float, float], f: float) -> float:
    return par[0] + (par[1] - par[0]) * f


def indicadores(f: float) -> dict:
    """Horas de inoperatividad/mes/bus y disponibilidad (tradicional vs modelo)."""
    h_trad = round(_interp(HORAS_INOP_TRADICIONAL, f), 1)
    h_mod = round(_interp(HORAS_INOP_MODELO, f), 1)
    d_trad = round(_interp(DISP_TRADICIONAL, f), 1)
    d_mod = round(_interp(DISP_MODELO, f), 1)
    return {"h_trad": h_trad, "h_modelo": h_mod, "h_ahorradas": round(h_trad - h_mod, 1),
            "disp_trad": d_trad, "disp_modelo": d_mod,
            "disp_recuperada": round(d_mod - d_trad, 1)}


def ahorro_mensual(f: float, costo_hora_parada: float = 180.0,
                   costo_correctivo: float = 1200.0, n_buses: int = 4) -> float:
    """Ahorro bruto mensual (S/) = (horas ahorradas x costo/hora + auxilio evitado x f) x buses.

    Supuestos editables (S/180 por hora parada y S/1,200 por auxilio en ruta):
    reemplazar con datos reales de la empresa.
    """
    ind = indicadores(f)
    return (ind["h_ahorradas"] * costo_hora_parada + costo_correctivo * f) * n_buses


# --------------------------------------------------------------------------
# 5. CONTROL DE LA FLOTA (km desde la ultima revision)
# --------------------------------------------------------------------------
def evaluar_bus(km_desde_revision: float, intervalo_km: int) -> str:
    if km_desde_revision >= intervalo_km:
        return f"INGRESAR A TALLER HOY (excede limite de {intervalo_km:,} km)"
    if km_desde_revision >= 0.8 * intervalo_km:
        return f"PROGRAMAR REVISION PROXIMA (faltan {intervalo_km - km_desde_revision:,.0f} km)"
    return f"OPERATIVO EN RUTA (faltan {intervalo_km - km_desde_revision:,.0f} km)"


def evaluar_flota(flota: pd.DataFrame, intervalo_km: int) -> pd.DataFrame:
    out = flota.copy()
    out["Intervalo_exigido_km"] = intervalo_km
    out["Estado"] = out["Km_desde_ultima_rev"].apply(lambda k: evaluar_bus(k, intervalo_km))
    return out


FLOTA_DEMO = pd.DataFrame([
    {"Unidad": "Bus 01", "Ruta": "Cajamarca - Chachapoyas", "Km_desde_ultima_rev": 4250},
    {"Unidad": "Bus 02", "Ruta": "Cajamarca - Chachapoyas", "Km_desde_ultima_rev": 3100},
    {"Unidad": "Bus 03", "Ruta": "Chachapoyas - Tarapoto", "Km_desde_ultima_rev": 5800},
    {"Unidad": "Bus 04", "Ruta": "Chachapoyas - Tarapoto", "Km_desde_ultima_rev": 1950},
])


# --------------------------------------------------------------------------
# EJECUCION DE EJEMPLO
# --------------------------------------------------------------------------
if __name__ == "__main__":
    reporte = evaluar_mantenimiento_estacional(precipitacion_mm=100.0, es_temporada_lluvias=True)
    print(reporte.to_string(index=False))

    print("\n--- Sensibilidad al factor climatico ---")
    for etiqueta, f in [("Seca", 0.0), ("Transicion", 0.45), ("Lluvias", 0.85), ("Pico", 1.0)]:
        d = calcular_amfe(f)
        print(etiqueta, f, dict(zip(d["Sistema"], zip(d["NPR_actual"], d["Nivel_riesgo"]))))
        print("  ", indicadores(f), "ahorro S/", round(ahorro_mensual(f)))

    print("\n--- Pareto ---")
    print(pareto_fallas().to_string(index=False))

    interv = int(calcular_amfe(1.0)["Intervalo_km"].min())
    print("\n--- Flota (intervalo critico =", interv, "km) ---")
    print(evaluar_flota(FLOTA_DEMO, interv).to_string(index=False))