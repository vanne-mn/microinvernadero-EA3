
import os
import asyncio
from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo

import streamlit as st
import pandas as pd
import plotly.express as px
from pymongo import MongoClient
from dotenv import load_dotenv
from telegram import Bot

from ia import generar_resumen_ia


# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "microinvernadero_ea3"
COLLECTION_NAME = "mediciones"

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_ALLOWED_CHAT_ID")

ZONA_HORARIA = ZoneInfo("America/Bogota")

st.set_page_config(
    page_title="Dashboard Microinvernadero",
    page_icon="🌱",
    layout="wide"
)


# ==========================================
# CONEXIÓN CON MONGODB
# ==========================================

@st.cache_resource
def conectar_mongodb():
    cliente = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )
    cliente.admin.command("ping")
    return cliente[DB_NAME][COLLECTION_NAME]


# ==========================================
# CONSULTAR HISTORIAL
# ==========================================

@st.cache_data(ttl=5)
def consultar_mediciones(fecha_inicio, fecha_fin, fuente):

    coleccion = conectar_mongodb()

    inicio = datetime.combine(
        fecha_inicio,
        time.min,
        tzinfo=ZONA_HORARIA
    )

    fin = datetime.combine(
        fecha_fin + timedelta(days=1),
        time.min,
        tzinfo=ZONA_HORARIA
    )

    filtro = {
        "fecha_recepcion": {
            "$gte": inicio,
            "$lt": fin
        }
    }

    if fuente != "Todas":
        filtro["fuente"] = fuente.lower()

    documentos = list(
        coleccion.find(filtro).sort("fecha_recepcion", 1)
    )

    if not documentos:
        return pd.DataFrame()

    df = pd.DataFrame(documentos)

    df["fecha_recepcion"] = (
        pd.to_datetime(df["fecha_recepcion"], utc=True)
        .dt.tz_convert("America/Bogota")
    )

    df["_id"] = df["_id"].astype(str)

    return df


# ==========================================
# ENVIAR RESUMEN POR TELEGRAM
# ==========================================

async def enviar_mensaje_telegram(mensaje):

    async with Bot(token=TOKEN) as bot:
        await bot.send_message(
            chat_id=CHAT_ID,
            text=mensaje
        )


# ==========================================
# INTERFAZ DEL DASHBOARD
# ==========================================

st.title("🌱 Dashboard del Microinvernadero")

st.subheader(
    "Monitoreo ambiental con MQTT, Telegram y MongoDB"
)

st.markdown(
    "Consulta las mediciones históricas de temperatura, "
    "humedad y luz registradas por el sistema."
)


# ==========================================
# FILTROS
# ==========================================

st.sidebar.header("Filtros de consulta")

hoy = date.today()

fecha_inicio = st.sidebar.date_input(
    "Fecha inicial",
    value=hoy - timedelta(days=7)
)

fecha_fin = st.sidebar.date_input(
    "Fecha final",
    value=hoy
)

fuente = st.sidebar.selectbox(
    "Fuente de medición",
    ["Todas", "MQTT", "Telegram"]
)

if fecha_inicio > fecha_fin:
    st.error(
        "La fecha inicial no puede ser posterior "
        "a la fecha final."
    )
    st.stop()


# ==========================================
# CONSULTA Y VISUALIZACIÓN
# ==========================================

try:

    df = consultar_mediciones(
        fecha_inicio,
        fecha_fin,
        fuente
    )

    # Identificador de los filtros seleccionados
    clave_filtros = (
        f"{fecha_inicio}_{fecha_fin}_{fuente}"
    )

    if (
        "clave_filtros" not in st.session_state
        or st.session_state["clave_filtros"] != clave_filtros
    ):
        st.session_state["clave_filtros"] = clave_filtros
        st.session_state["resumen_ia"] = None

    if df.empty:

        st.warning(
            "No se encontraron mediciones para el periodo "
            "y la fuente seleccionados. "
            "No es posible generar un resumen de IA."
        )

        st.session_state["resumen_ia"] = None

    else:

        # ==================================
        # INDICADORES
        # ==================================

        st.markdown("### Resumen de mediciones")

        total = len(df)
        promedio_temp = df["temperatura_c"].mean()
        promedio_humedad = df["humedad_pct"].mean()

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total de mediciones",
            total
        )

        col2.metric(
            "Temperatura promedio",
            f"{promedio_temp:.2f} °C"
        )

        col3.metric(
            "Humedad promedio",
            f"{promedio_humedad:.2f} %"
        )

        # ==================================
        # GRÁFICA DE TEMPERATURA
        # ==================================

        st.markdown("### Historial de temperatura")

        fig_temp = px.line(
            df,
            x="fecha_recepcion",
            y="temperatura_c",
            color="fuente",
            markers=True,
            title="Temperatura registrada por fuente",
            labels={
                "fecha_recepcion": "Fecha y hora",
                "temperatura_c": "Temperatura (°C)",
                "fuente": "Fuente"
            }
        )

        st.plotly_chart(
            fig_temp,
            use_container_width=True
        )

        # ==================================
        # GRÁFICA DE HUMEDAD
        # ==================================

        st.markdown("### Historial de humedad")

        fig_humedad = px.line(
            df,
            x="fecha_recepcion",
            y="humedad_pct",
            color="fuente",
            markers=True,
            title="Humedad registrada por fuente",
            labels={
                "fecha_recepcion": "Fecha y hora",
                "humedad_pct": "Humedad (%)",
                "fuente": "Fuente"
            }
        )

        st.plotly_chart(
            fig_humedad,
            use_container_width=True
        )

        # ==================================
        # TABLA DE MEDICIONES
        # ==================================

        st.markdown("### Historial detallado")

        columnas = [
            "fecha_recepcion",
            "fuente",
            "temperatura_c",
            "humedad_pct"
        ]

        if "luz_lux" in df.columns:
            columnas.append("luz_lux")

        tabla = df[columnas].copy()

        tabla = tabla.rename(columns={
            "fecha_recepcion": "Fecha y hora",
            "fuente": "Fuente",
            "temperatura_c": "Temperatura (°C)",
            "humedad_pct": "Humedad (%)",
            "luz_lux": "Luz (lux)"
        })

        st.dataframe(
            tabla,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"Se encontraron {total} mediciones "
            "en el periodo seleccionado."
        )

        # ==================================
        # RESUMEN CON INTELIGENCIA ARTIFICIAL
        # ==================================

        st.markdown("---")
        st.markdown("### 🤖 Análisis con inteligencia artificial")

        st.write(
            "Genera un resumen de las mediciones seleccionadas "
            "utilizando Gemini. El análisis diferencia las "
            "fuentes MQTT y Telegram."
        )

        if st.button(
            "Generar resumen con IA",
            type="primary",
            key="generar_resumen"
        ):

            try:

                with st.spinner(
                    "Gemini está analizando las estadísticas..."
                ):

                    resumen = generar_resumen_ia(df)

                    st.session_state["resumen_ia"] = resumen

                st.success("Resumen generado correctamente.")

            except Exception as error:

                st.error(
                    "No fue posible generar el resumen con Gemini."
                )

                st.exception(error)

        # Mostrar el resumen generado
        resumen_actual = st.session_state.get("resumen_ia")

        if resumen_actual:

            st.markdown("#### Resumen generado")

            st.info(resumen_actual)

            # ==================================
            # ENVIAR RESUMEN POR TELEGRAM
            # ==================================

            st.markdown("#### Enviar análisis al operador")

            if st.button(
                "Enviar resumen por Telegram",
                key="enviar_resumen"
            ):

                if not TOKEN or not CHAT_ID:

                    st.error(
                        "Faltan TELEGRAM_BOT_TOKEN o "
                        "TELEGRAM_ALLOWED_CHAT_ID en el archivo .env."
                    )

                else:

                    try:

                        with st.spinner(
                            "Enviando resumen por Telegram..."
                        ):

                            asyncio.run(
                                enviar_mensaje_telegram(
                                    resumen_actual
                                )
                            )

                        st.success(
                            "El mismo resumen generado por Gemini "
                            "fue enviado correctamente por Telegram."
                        )

                    except Exception as error:

                        st.error(
                            "No fue posible enviar el resumen por Telegram."
                        )

                        st.exception(error)


except Exception as error:

    st.error("No fue posible consultar MongoDB.")
    st.exception(error)
