
import os
import json
import math
import logging
import threading
import time

from datetime import datetime

import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from pymongo import MongoClient, DESCENDING

from telegram import Update
from telegram.constants import ChatType
from telegram.request import HTTPXRequest
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)


# =====================================================
# CONFIGURACIÓN GENERAL
# =====================================================

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_ALLOWED_CHAT_ID")

BROKER = "localhost"
PUERTO = 1883

TOPICO = "emergentes/microinvernadero/ambiente/sim_ambiente_01"

TIEMPO_MAXIMO_MQTT = 30

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017/"
)

MONGO_BASE_DATOS = "microinvernadero_ea3"
MONGO_COLECCION = "mediciones"


# =====================================================
# CONFIGURACIÓN DE REGISTROS
# =====================================================

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Evita que HTTPX muestre las URL que contienen el token.
logging.getLogger("httpx").setLevel(logging.WARNING)


# =====================================================
# CONEXIÓN CON MONGODB
# =====================================================

cliente_mongo = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000,
    tz_aware=True
)

base_datos = cliente_mongo[MONGO_BASE_DATOS]
coleccion_mediciones = base_datos[MONGO_COLECCION]


def iniciar_mongodb():

    try:
        cliente_mongo.admin.command("ping")

        coleccion_mediciones.create_index(
            [("fecha_recepcion", DESCENDING)]
        )

        coleccion_mediciones.create_index(
            [("fuente", 1), ("fecha_recepcion", DESCENDING)]
        )

        logging.info("Conexión con MongoDB establecida.")
        logging.info(
            "Base de datos: %s | Colección: %s",
            MONGO_BASE_DATOS,
            MONGO_COLECCION
        )

    except Exception as error:
        logging.error("Error al conectar con MongoDB: %s", error)
        raise


def guardar_medicion(fuente, temperatura, humedad, luz=None):

    documento = {
        "fuente": fuente,
        "temperatura_c": temperatura,
        "humedad_pct": humedad,
        "fecha_recepcion": datetime.now().astimezone()
    }

    # La luz solo se almacena cuando viene de MQTT.
    if luz is not None:
        documento["luz_lux"] = luz

    resultado = coleccion_mediciones.insert_one(documento)

    logging.info(
        "Medición guardada en MongoDB. Fuente: %s | ID: %s",
        fuente,
        resultado.inserted_id
    )

    return documento


def obtener_ultima_medicion(fuente):

    return coleccion_mediciones.find_one(
        {"fuente": fuente},
        sort=[("fecha_recepcion", DESCENDING)]
    )


def formato_fecha(fecha):

    if fecha is None:
        return "Fecha no disponible"

    if fecha.tzinfo is None:
        fecha = fecha.astimezone()

    return fecha.astimezone().strftime("%Y-%m-%d %H:%M:%S")


# =====================================================
# ALMACENAMIENTO DE ESTADO
# =====================================================

bloqueo = threading.Lock()

ultima_mqtt = None
ultima_telegram = None

ultima_mqtt_recibida = None


def fecha_actual():

    return datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


# =====================================================
# VALIDACIÓN DE MEDICIONES
# =====================================================

def validar_medicion(temperatura, humedad):

    if not math.isfinite(temperatura):
        raise ValueError(
            "La temperatura debe ser un número finito."
        )

    if not math.isfinite(humedad):
        raise ValueError(
            "La humedad debe ser un número finito."
        )

    if not 0 <= humedad <= 100:
        raise ValueError(
            "La humedad debe estar entre 0 y 100 %."
        )


# =====================================================
# CONEXIÓN MQTT
# =====================================================

def al_conectar(cliente, userdata, flags, reason_code, properties):

    if reason_code == 0:

        logging.info("Conexión MQTT establecida.")

        cliente.subscribe(TOPICO)

        logging.info(
            "Suscrito al tópico: %s",
            TOPICO
        )

    else:

        logging.error(
            "No fue posible conectar con MQTT: %s",
            reason_code
        )


def al_recibir_mqtt(cliente, userdata, mensaje):

    global ultima_mqtt, ultima_mqtt_recibida

    try:

        datos = json.loads(
            mensaje.payload.decode("utf-8")
        )

        temperatura = float(datos["temperatura_c"])
        humedad = float(datos["humedad_pct"])

        validar_medicion(temperatura, humedad)

        luz = datos.get("luz_lux")

        if luz is not None:

            luz = float(luz)

            if not math.isfinite(luz) or luz < 0:
                raise ValueError(
                    "El valor de luz MQTT no es válido."
                )

        # Primero se guarda en MongoDB.
        guardar_medicion(
            fuente="mqtt",
            temperatura=temperatura,
            humedad=humedad,
            luz=luz
        )

        lectura = {
            "temperatura": temperatura,
            "humedad": humedad,
            "luz": luz,
            "fecha": fecha_actual()
        }

        # Solo se actualiza el estado si se guardó correctamente.
        with bloqueo:

            ultima_mqtt = lectura
            ultima_mqtt_recibida = time.monotonic()

        logging.info(
            "Lectura MQTT recibida y almacenada: %s",
            lectura
        )

    except (
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError
    ) as error:

        logging.error(
            "Mensaje MQTT inválido: %s",
            error
        )

    except Exception as error:

        logging.error(
            "No fue posible guardar la lectura MQTT: %s",
            error
        )


def iniciar_mqtt():

    cliente = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="central_microinvernadero"
    )

    cliente.on_connect = al_conectar
    cliente.on_message = al_recibir_mqtt

    cliente.connect(BROKER, PUERTO, 60)

    cliente.loop_start()

    return cliente


# =====================================================
# SEGURIDAD: SOLO CHAT PRIVADO AUTORIZADO
# =====================================================

def usuario_autorizado(update: Update):

    chat = update.effective_chat

    if chat is None or chat.type != ChatType.PRIVATE:
        return False

    return chat.id == int(CHAT_ID)


# =====================================================
# COMANDO /AYUDA
# =====================================================

async def ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not usuario_autorizado(update):
        return

    mensaje = (
        "SISTEMA CENTRAL DEL MICROINVERNADERO\n\n"
        "Comandos disponibles:\n\n"

        "/medir temperatura humedad\n"
        "Registra una lectura manual.\n\n"

        "Ejemplo: /medir 24.5 68\n\n"

        "/estado\n"
        "Muestra las últimas lecturas guardadas "
        "de MQTT y Telegram.\n\n"

        "/ayuda\n"
        "Muestra los comandos disponibles."
    )

    await update.message.reply_text(mensaje)


# =====================================================
# COMANDO /MEDIR
# =====================================================

async def medir(update: Update, context: ContextTypes.DEFAULT_TYPE):

    global ultima_telegram

    if not usuario_autorizado(update):
        return

    if len(context.args) != 2:

        await update.message.reply_text(
            "Formato incorrecto.\n"
            "Usa: /medir temperatura humedad\n"
            "Ejemplo: /medir 24.5 68"
        )

        return

    try:

        temperatura = float(context.args[0])
        humedad = float(context.args[1])

        validar_medicion(temperatura, humedad)

    except ValueError as error:

        await update.message.reply_text(
            f"Lectura no válida: {error}\n"
            "No se modificó la última lectura registrada."
        )

        return

    try:

        # Guardar primero la lectura en MongoDB.
        guardar_medicion(
            fuente="telegram",
            temperatura=temperatura,
            humedad=humedad
        )

        lectura = {
            "temperatura": temperatura,
            "humedad": humedad,
            "fecha": fecha_actual()
        }

        with bloqueo:
            ultima_telegram = lectura

        await update.message.reply_text(
            "Lectura manual registrada correctamente.\n\n"
            f"Temperatura: {temperatura} °C\n"
            f"Humedad: {humedad} %\n"
            "Fuente: Telegram\n"
            "Almacenada en MongoDB."
        )

    except Exception as error:

        logging.error(
            "Error al guardar lectura de Telegram: %s",
            error
        )

        await update.message.reply_text(
            "No fue posible guardar la lectura en MongoDB. "
            "La última lectura registrada no fue modificada."
        )


# =====================================================
# COMANDO /ESTADO
# =====================================================

async def estado(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not usuario_autorizado(update):
        return

    with bloqueo:
        momento_recepcion = ultima_mqtt_recibida

    mensaje = "ESTADO DEL MICROINVERNADERO\n\n"

    # FUENTE MQTT

    mensaje += "FUENTE MQTT (sim_ambiente_01)\n"

    try:

        lectura_mqtt = obtener_ultima_medicion("mqtt")

        if lectura_mqtt:

            edad_mqtt = (
                time.monotonic() - momento_recepcion
                if momento_recepcion is not None
                else None
            )

            if (
                edad_mqtt is not None
                and edad_mqtt <= TIEMPO_MAXIMO_MQTT
            ):

                mensaje += "Estado: CONEXIÓN ACTIVA\n"

                mensaje += (
                    f"Última recepción hace "
                    f"{int(edad_mqtt)} segundos.\n"
                )

            else:

                mensaje += "Estado: SIN DATOS RECIENTES\n"

                mensaje += (
                    "Se conserva la última lectura guardada, "
                    "pero puede estar desactualizada.\n"
                )

            mensaje += (
                f"\nTemperatura: "
                f"{lectura_mqtt['temperatura_c']} °C\n"

                f"Humedad: "
                f"{lectura_mqtt['humedad_pct']} %\n"

                f"Fecha: "
                f"{formato_fecha(lectura_mqtt['fecha_recepcion'])}\n"
            )

            if lectura_mqtt.get("luz_lux") is not None:

                mensaje += (
                    f"Luz: {lectura_mqtt['luz_lux']} lux\n"
                )

        else:

            mensaje += "Sin datos recibidos todavía.\n"

    except Exception as error:

        logging.error(
            "Error consultando última lectura MQTT: %s",
            error
        )

        mensaje += "No fue posible consultar MongoDB.\n"

    # FUENTE TELEGRAM

    mensaje += "\nFUENTE TELEGRAM (lectura manual)\n"

    try:

        lectura_telegram = obtener_ultima_medicion("telegram")

        if lectura_telegram:

            mensaje += (
                f"Temperatura: "
                f"{lectura_telegram['temperatura_c']} °C\n"

                f"Humedad: "
                f"{lectura_telegram['humedad_pct']} %\n"

                f"Fecha: "
                f"{formato_fecha(lectura_telegram['fecha_recepcion'])}\n"
            )

        else:

            mensaje += "Sin datos recibidos todavía.\n"

    except Exception as error:

        logging.error(
            "Error consultando última lectura Telegram: %s",
            error
        )

        mensaje += "No fue posible consultar MongoDB.\n"

    await update.message.reply_text(mensaje)


# =====================================================
# FUNCIÓN PRINCIPAL
# =====================================================

def main():

    if not TOKEN or not CHAT_ID:

        raise ValueError(
            "Faltan TELEGRAM_BOT_TOKEN o "
            "TELEGRAM_ALLOWED_CHAT_ID en el archivo .env."
        )

    try:
        int(CHAT_ID)

    except ValueError:

        raise ValueError(
            "TELEGRAM_ALLOWED_CHAT_ID debe ser un número entero."
        )

    # Iniciar MongoDB antes de recibir mediciones.
    iniciar_mongodb()

    # Iniciar conexión MQTT.
    cliente_mqtt = iniciar_mqtt()

    # Configuración de tiempos de espera de Telegram.
    solicitud_telegram = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
        pool_timeout=30
    )

    solicitud_actualizaciones = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
        pool_timeout=30
    )

    # Crear aplicación de Telegram.
    aplicacion = (
        Application.builder()
        .token(TOKEN)
        .request(solicitud_telegram)
        .get_updates_request(solicitud_actualizaciones)
        .build()
    )

    # Registrar comandos.
    aplicacion.add_handler(
        CommandHandler("ayuda", ayuda)
    )

    aplicacion.add_handler(
        CommandHandler("medir", medir)
    )

    aplicacion.add_handler(
        CommandHandler("estado", estado)
    )

    logging.info("Programa central EA3 iniciado.")

    logging.info(
        "Esperando mensajes MQTT y comandos de Telegram..."
    )

    try:

        aplicacion.run_polling()

    finally:

        cliente_mqtt.loop_stop()
        cliente_mqtt.disconnect()

        cliente_mongo.close()

        logging.info("Programa central detenido.")


if __name__ == "__main__":
    main()
