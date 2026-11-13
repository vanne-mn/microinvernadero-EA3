
import os
import json
import math
import logging
import threading
import time

from datetime import datetime

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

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

# Tiempo máximo sin recibir datos MQTT (segundos)
TIEMPO_MAXIMO_MQTT = 30

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# =====================================================
# ALMACENAMIENTO INDEPENDIENTE DE LAS LECTURAS
# =====================================================

bloqueo = threading.Lock()

ultima_mqtt = None
ultima_telegram = None

# Momento exacto de recepción de la última lectura MQTT
ultima_mqtt_recibida = None


def fecha_actual():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")


# =====================================================
# CONEXIÓN MQTT
# =====================================================

def al_conectar(cliente, userdata, flags, reason_code, properties):

    if reason_code == 0:
        logging.info("Conexión MQTT establecida.")

        cliente.subscribe(TOPICO)

        logging.info("Suscrito al tópico: %s", TOPICO)

    else:
        logging.error(
            "No fue posible conectar con MQTT: %s",
            reason_code
        )


def al_recibir_mqtt(cliente, userdata, mensaje):

    global ultima_mqtt, ultima_mqtt_recibida

    try:
        datos = json.loads(mensaje.payload.decode("utf-8"))

        temperatura = float(datos["temperatura_c"])
        humedad = float(datos["humedad_pct"])

        if not math.isfinite(temperatura) or not math.isfinite(humedad):
            raise ValueError("Los valores MQTT no son finitos.")

        if not 0 <= humedad <= 100:
            raise ValueError(
                "La humedad MQTT está fuera del rango permitido."
            )

        luz = datos.get("luz_lux")

        if luz is not None:
            luz = float(luz)

            if not math.isfinite(luz) or luz < 0:
                raise ValueError("El valor de luz MQTT no es válido.")

        lectura = {
            "temperatura": temperatura,
            "humedad": humedad,
            "luz": luz,
            "fecha": datos.get("timestamp", fecha_actual())
        }

        with bloqueo:
            ultima_mqtt = lectura
            ultima_mqtt_recibida = time.monotonic()

        logging.info("Lectura MQTT recibida: %s", lectura)

    except (
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError
    ) as error:

        logging.error("Mensaje MQTT inválido: %s", error)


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
        "🌱 SISTEMA CENTRAL DEL MICROINVERNADERO\n\n"
        "Comandos disponibles:\n\n"

        "/medir temperatura humedad\n"
        "Registra una lectura manual.\n\n"

        "Ejemplo: /medir 24.5 68\n\n"

        "/estado\n"
        "Muestra las últimas lecturas de MQTT y Telegram.\n"
        "También indica si los datos MQTT están actualizados.\n\n"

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
            "❌ Formato incorrecto.\n"
            "Usa: /medir temperatura humedad\n"
            "Ejemplo: /medir 24.5 68"
        )

        return

    try:
        temperatura = float(context.args[0])
        humedad = float(context.args[1])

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

    except ValueError as error:

        await update.message.reply_text(
            f"❌ Lectura no válida: {error}\n"
            "No se modificó la última lectura registrada."
        )

        return

    lectura = {
        "temperatura": temperatura,
        "humedad": humedad,
        "fecha": fecha_actual()
    }

    with bloqueo:
        ultima_telegram = lectura

    await update.message.reply_text(
        "✅ Lectura manual registrada correctamente.\n\n"
        f"Temperatura: {temperatura} °C\n"
        f"Humedad: {humedad} %"
    )


# =====================================================
# COMANDO /ESTADO
# =====================================================

async def estado(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not usuario_autorizado(update):
        return

    # Obtener una copia segura de las lecturas
    with bloqueo:

        lectura_mqtt = ultima_mqtt.copy() if ultima_mqtt else None

        lectura_telegram = (
            ultima_telegram.copy() if ultima_telegram else None
        )

        momento_recepcion = ultima_mqtt_recibida

    mensaje = "🌱 ESTADO DEL MICROINVERNADERO\n\n"

    # -------------------------------------------------
    # FUENTE MQTT
    # -------------------------------------------------

    mensaje += "📡 FUENTE MQTT (sim_ambiente_01)\n"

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

            mensaje += "🟢 Estado: CONEXIÓN ACTIVA\n"

            mensaje += (
                f"Última recepción hace "
                f"{int(edad_mqtt)} segundos.\n"
            )

        else:

            segundos = (
                int(edad_mqtt)
                if edad_mqtt is not None
                else 0
            )

            mensaje += "⚠️ Estado: SIN DATOS RECIENTES\n"

            mensaje += (
                f"Última lectura recibida hace "
                f"{segundos} segundos.\n"
            )

            mensaje += (
                "Se conserva el último dato recibido, "
                "pero puede estar desactualizado.\n"
            )

        mensaje += (
            f"\nTemperatura: {lectura_mqtt['temperatura']} °C\n"
            f"Humedad: {lectura_mqtt['humedad']} %\n"
            f"Fecha: {lectura_mqtt['fecha']}\n"
        )

        if lectura_mqtt.get("luz") is not None:

            mensaje += (
                f"Luz: {lectura_mqtt['luz']} lux\n"
            )

    else:

        mensaje += "⚠️ Sin datos recibidos todavía.\n"

    # -------------------------------------------------
    # FUENTE TELEGRAM
    # -------------------------------------------------

    mensaje += "\n📱 FUENTE TELEGRAM (lectura manual)\n"

    if lectura_telegram:

        mensaje += (
            f"Temperatura: {lectura_telegram['temperatura']} °C\n"
            f"Humedad: {lectura_telegram['humedad']} %\n"
            f"Fecha: {lectura_telegram['fecha']}\n"
        )

    else:

        mensaje += "Sin datos recibidos todavía.\n"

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

    # Iniciar conexión MQTT
    cliente_mqtt = iniciar_mqtt()

    # Configuración de tiempos de espera de Telegram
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

    # Crear aplicación de Telegram
    aplicacion = (
        Application.builder()
        .token(TOKEN)
        .request(solicitud_telegram)
        .get_updates_request(solicitud_actualizaciones)
        .build()
    )

    # Registrar comandos
    aplicacion.add_handler(
        CommandHandler("ayuda", ayuda)
    )

    aplicacion.add_handler(
        CommandHandler("medir", medir)
    )

    aplicacion.add_handler(
        CommandHandler("estado", estado)
    )

    logging.info("Programa central iniciado.")

    logging.info(
        "Esperando mensajes MQTT y comandos de Telegram..."
    )

    try:

        aplicacion.run_polling()

    finally:

        cliente_mqtt.loop_stop()
        cliente_mqtt.disconnect()

        logging.info("Programa central detenido.")


if __name__ == "__main__":
    main()
