# Microinvernadero Ambiental — EA2

## 1. Descripción del proyecto

Desarrollamos un programa central en Python que permite recibir mediciones ambientales automáticas mediante MQTT y registrar mediciones manuales a través de un bot de Telegram.

El sistema integra dos fuentes de información independientes:

- **MQTT:** recibe automáticamente temperatura, humedad e iluminación desde el nodo ambiental `sim_ambiente_01`, desarrollado en EA1.
- **Telegram:** permite al operador ingresar manualmente valores de temperatura y humedad desde su teléfono.

El programa central almacena la última lectura de cada fuente por separado y permite consultarlas mediante el comando `/estado`.

## 2. Objetivos

- Integrar el nodo ambiental desarrollado en EA1 sin modificarlo.
- Recibir mediciones ambientales mediante el protocolo MQTT.
- Registrar mediciones manuales mediante Telegram.
- Validar los valores ingresados por el operador.
- Consultar las últimas mediciones de cada fuente de forma independiente.

## 3. Tecnologías utilizadas

- Python 3.
- MQTT.
- Mosquitto.
- Paho MQTT.
- Telegram Bot API.
- python-telegram-bot.
- python-dotenv.

## 4. Arquitectura

El proyecto cuenta con dos rutas de adquisición de datos:

**Ruta automática:**

`sim_ambiente_01` → Mosquitto → Suscriptor MQTT → Programa central.

**Ruta manual:**

`Operador` → Telegram → Programa central.

Ambas rutas llegan al programa central, donde las últimas lecturas se almacenan en memoria de manera independiente.

## 5. Estructura del proyecto

```text
EA2_Programa_Central/
│
├── central.py
├── requirements.txt
├── README.md
├── .env.example
└── .gitignore
```

## 6. Requisitos previos

- Tener Python instalado.
- Tener Mosquitto instalado y ejecutándose localmente.
- Contar con el nodo `sim_ambiente_01` de EA1.
- Tener un bot de Telegram creado y configurado.

## 7. Instalación

1. Descargar o clonar el repositorio.
2. Abrir una terminal en la carpeta del proyecto.
3. Instalar las dependencias:

```bash
pip install -r requirements.txt
```

4. Crear un archivo `.env` tomando como referencia `.env.example`.
5. Configurar las variables necesarias:

```env
TELEGRAM_BOT_TOKEN=tu_token_del_bot
TELEGRAM_ALLOWED_CHAT_ID=tu_id_de_telegram
```

**Importante:** el archivo `.env` contiene información privada y no debe publicarse en GitHub.

## 8. Ejecución

1. Iniciar el servicio Mosquitto.
2. Abrir una terminal en la carpeta `EA2_Programa_Central`.
3. Ejecutar el programa central:

```bash
python central.py
```

4. Abrir una segunda terminal y dirigirse a la carpeta de EA1:

```bash
cd "../EA1_Procesamiento_MQTT"
```

5. Ejecutar el nodo ambiental:

```bash
python sim_ambiente_01.py
```

El nodo publica mediciones ambientales cada 10 segundos.

## 9. Tema MQTT

El programa central se suscribe al siguiente tema:

```text
emergentes/microinvernadero/ambiente/sim_ambiente_01
```

Los mensajes contienen información de temperatura, humedad, iluminación y fecha de medición.

## 10. Comandos de Telegram

| Comando | Descripción |
|---|---|
| `/ayuda` | Muestra las instrucciones de uso. |
| `/medir 24.5 68` | Registra una medición manual. |
| `/estado` | Consulta las últimas lecturas MQTT y Telegram por separado. |

## 11. Validación de datos

El programa valida las mediciones manuales para garantizar que:

- La temperatura y la humedad sean valores numéricos.
- Los valores sean finitos.
- La humedad se encuentre entre 0 y 100.
- Los datos inválidos sean rechazados sin modificar la última lectura válida.

## 12. Estado de las conexiones

El programa conserva la última lectura MQTT recibida. Si pasan más de 30 segundos sin recibir nuevos datos, informa que no existen datos recientes, pero conserva los últimos valores registrados.

Cuando vuelve a recibir información del nodo, el estado cambia nuevamente a conexión activa.

## 13. Seguridad

- El token del bot se almacena en variables de entorno.
- Se restringe el acceso al chat autorizado.
- El archivo `.env` no debe subirse al repositorio.
- Los datos de MQTT y Telegram se conservan de forma independiente.

## 14. Almacenamiento

Las últimas lecturas se mantienen en memoria mientras el programa central está en ejecución. No se utiliza una base de datos en esta actividad.

## 15. Integrantes

- [Nombre de la integrante 1]
- [Nombre de la integrante 2]

## 16. Actividad académica

**EA2 — Mediciones automáticas y manuales con Telegram**

Proyecto: Microinvernadero Ambiental.