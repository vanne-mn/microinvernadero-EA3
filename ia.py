
import os
import json
from collections import defaultdict
from statistics import mean

import pandas as pd
from dotenv import load_dotenv
from google import genai


# ==========================================
# CONFIGURACIÓN DE GEMINI
# ==========================================

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

# Modelo estable y ligero de Gemini
MODELO_IA = "gemini-3.5-flash-lite"


# ==========================================
# CALCULAR ESTADÍSTICAS
# ==========================================

def calcular_estadisticas(mediciones):
    """
    Calcula estadísticas de temperatura y humedad,
    separadas por fuente: MQTT y Telegram.

    Recibe un DataFrame de Pandas o una lista
    de diccionarios.
    """

    if mediciones is None:
        return None

    # Convertir DataFrame a lista de diccionarios
    if isinstance(mediciones, pd.DataFrame):
        if mediciones.empty:
            return None

        registros = mediciones.to_dict(orient="records")

    else:
        registros = mediciones

    if not registros:
        return None

    grupos = defaultdict(list)

    for medicion in registros:
        fuente = str(
            medicion.get("fuente", "desconocida")
        ).lower()

        grupos[fuente].append(medicion)

    estadisticas = {}

    for fuente, grupo in grupos.items():

        temperaturas = [
            float(r["temperatura_c"])
            for r in grupo
            if r.get("temperatura_c") is not None
        ]

        humedades = [
            float(r["humedad_pct"])
            for r in grupo
            if r.get("humedad_pct") is not None
        ]

        datos_fuente = {
            "cantidad_mediciones": len(grupo)
        }

        if temperaturas:
            datos_fuente["temperatura"] = {
                "minima": round(min(temperaturas), 2),
                "maxima": round(max(temperaturas), 2),
                "promedio": round(mean(temperaturas), 2)
            }

        if humedades:
            datos_fuente["humedad"] = {
                "minima": round(min(humedades), 2),
                "maxima": round(max(humedades), 2),
                "promedio": round(mean(humedades), 2)
            }

        estadisticas[fuente] = datos_fuente

    return estadisticas


# ==========================================
# GENERAR RESUMEN CON GEMINI
# ==========================================

def generar_resumen_ia(mediciones):
    """
    Genera un resumen en español mediante Gemini,
    utilizando exclusivamente las estadísticas
    calculadas previamente en Python.
    """

    # Calcular estadísticas
    estadisticas = calcular_estadisticas(mediciones)

    if not estadisticas:
        return (
            "No hay mediciones disponibles "
            "para generar un resumen."
        )

    # Verificar clave de API
    if not API_KEY:
        raise ValueError(
            "No se encontró GEMINI_API_KEY en el archivo .env."
        )

    # Crear cliente de Gemini
    cliente = genai.Client(api_key=API_KEY)

    # Convertir estadísticas a JSON
    datos = json.dumps(
        estadisticas,
        ensure_ascii=False,
        indent=2
    )

    # Instrucciones para la inteligencia artificial
    instrucciones = f"""
Actúa como asistente de monitoreo de un microinvernadero.

Elabora un resumen breve y claro en español para el operador,
utilizando exclusivamente las estadísticas proporcionadas.

REGLAS OBLIGATORIAS:

1. No inventes mediciones, tendencias, causas ni condiciones ambientales.
2. No afirmes que los valores están bien o mal si los datos no permiten concluirlo.
3. Diferencia claramente las fuentes MQTT y Telegram.
4. Menciona la cantidad de mediciones de cada fuente.
5. Resume los promedios de temperatura y humedad.
6. Puedes mencionar los valores mínimos y máximos.
7. Utiliza las unidades °C y %.
8. Si una fuente no aparece en los datos, no inventes información sobre ella.
9. No agregues recomendaciones que no estén justificadas por los datos.
10. Utiliza un lenguaje sencillo y conciso.

ESTADÍSTICAS CALCULADAS PREVIAMENTE EN PYTHON:

{datos}
"""

    # Solicitar resumen a Gemini
    try:
        respuesta = cliente.models.generate_content(
            model=MODELO_IA,
            contents=instrucciones
        )

        # Validar respuesta
        if not respuesta.text:
            raise RuntimeError(
                "Gemini no devolvió un resumen."
            )

        return respuesta.text.strip()

    except Exception as error:
        raise RuntimeError(
            f"No fue posible generar el resumen con Gemini: {error}"
        ) from error
