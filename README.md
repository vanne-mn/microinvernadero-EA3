# Microinvernadero Ambiental — EA3

## 1. Descripción del proyecto

Desarrollamos un sistema de monitoreo ambiental para un microinvernadero que integra mediciones automáticas mediante MQTT y mediciones manuales a través de Telegram.

El sistema almacena las mediciones en una base de datos MongoDB y permite consultar su historial mediante un dashboard desarrollado en Python con Streamlit.

Adicionalmente, incorpora inteligencia artificial mediante Gemini para generar resúmenes de las mediciones seleccionadas y permite enviar esos análisis al operador a través de Telegram.

El proyecto amplía las funcionalidades desarrolladas en EA1 y EA2, integrando adquisición de datos, almacenamiento, visualización y análisis inteligente.

## 2. Objetivos

- Integrar el nodo ambiental desarrollado en EA1 sin modificarlo.
- Recibir mediciones automáticas mediante MQTT.
- Registrar mediciones manuales mediante Telegram.
- Validar los datos recibidos antes de almacenarlos.
- Guardar las mediciones históricas en MongoDB.
- Consultar los registros mediante filtros de fechas y fuente.
- Visualizar las mediciones mediante gráficas y tablas.
- Generar resúmenes de las mediciones utilizando inteligencia artificial.
- Enviar los análisis generados al operador mediante Telegram.

## 3. Tecnologías utilizadas

- Python 3.
- MQTT.
- Mosquitto.
- Paho MQTT.
- Telegram Bot API.
- python-telegram-bot.
- MongoDB.
- PyMongo.
- Streamlit.
- Pandas.
- Plotly.
- Google Gemini.
- Google Gen AI SDK.
- python-dotenv.

## 4. Arquitectura del sistema

El sistema cuenta con dos fuentes independientes de adquisición de datos.

**Ruta automática:**

`sim_ambiente_01` → Mosquitto → Programa central → MongoDB → Dashboard.

**Ruta manual:**

`Operador` → Telegram → Programa central → MongoDB → Dashboard.

**Ruta de análisis inteligente:**

`MongoDB` → Dashboard → Estadísticas en Python → Gemini → Resumen en el dashboard y Telegram.

Las mediciones de ambas fuentes se almacenan identificando su procedencia para facilitar su consulta y comparación.

## 5. Estructura del proyecto

```text
EA3_Dashboard_Microinvernadero/
│
├── central.py
├── dashboard.py
├── ia.py
├── prueba_mongodb.py
├── requirements.txt
├── README.md
├── .env
├── .env.example
├── .gitignore
│
└── Evidencias/
```

El archivo `.env` contiene las credenciales privadas y no debe publicarse en GitHub.

## 6. Requisitos previos

- Tener Python instalado.
- Tener MongoDB instalado y ejecutándose localmente.
- Tener Mosquitto instalado y ejecutándose.
- Contar con el nodo ambiental `sim_ambiente_01` desarrollado en EA1.
- Tener un bot de Telegram configurado.
- Contar con una clave de API de Google Gemini.

## 7. Instalación

1. Descargar o clonar el repositorio.
2. Abrir una terminal en la carpeta del proyecto.
3. Instalar las dependencias:

```bash
pip install -r requirements.txt
```

4. Crear el archivo `.env` tomando como referencia `.env.example`.
5. Configurar las variables de entorno:

```env
MONGO_URI=mongodb://localhost:27017/
TELEGRAM_BOT_TOKEN=tu_token_del_bot
TELEGRAM_ALLOWED_CHAT_ID=tu_id_de_telegram
GEMINI_API_KEY=tu_clave_de_gemini
```

**Importante:** las credenciales son privadas y no deben compartirse ni publicarse en GitHub.

## 8. Base de datos MongoDB

El sistema utiliza la base de datos:

`microinvernadero_ea3`

Y la colección:

`mediciones`

Cada medición válida almacena información como:

- Fuente de origen: MQTT o Telegram.
- Temperatura en grados Celsius.
- Humedad en porcentaje.
- Fecha y hora de recepción.
- Iluminación en lux, únicamente cuando el dato es suministrado por MQTT.

La información permanece almacenada en MongoDB incluso después de detener o reiniciar el programa.

## 9. Ejecución del sistema

Se deben iniciar los servicios de MongoDB y Mosquitto.

**Primera terminal: programa central**

```bash
python central.py
```

Este programa recibe las mediciones MQTT y los registros manuales de Telegram, valida los datos y los almacena en MongoDB.

**Segunda terminal: nodo ambiental EA1**

Desde la carpeta del nodo:

```bash
python sim_ambiente_01.py
```

El nodo publica mediciones ambientales automáticamente cada 10 segundos.

**Tercera terminal: dashboard**

Desde la carpeta EA3:

```bash
streamlit run dashboard.py
```

Streamlit inicia la interfaz web para consultar el historial, visualizar las gráficas y generar los análisis con inteligencia artificial.

## 10. Tema MQTT

El programa central se suscribe al siguiente tema:

```text
emergentes/microinvernadero/ambiente/sim_ambiente_01
```

El nodo ambiental transmite información de temperatura, humedad, iluminación y otros datos de identificación de la medición.

## 11. Comandos de Telegram

| Comando | Descripción |
|---|---|
| `/ayuda` | Muestra las instrucciones de uso. |
| `/medir 24.5 68` | Registra una medición manual de temperatura y humedad. |
| `/estado` | Consulta las últimas mediciones disponibles de MQTT y Telegram. |

El bot permite el acceso únicamente al operador autorizado mediante el identificador configurado.

## 12. Validación de datos

El sistema valida las mediciones recibidas antes de almacenarlas.

- La temperatura y la humedad deben ser valores numéricos y finitos.
- La humedad debe encontrarse entre 0 y 100 %.
- Los datos inválidos son rechazados.
- Las mediciones rechazadas no se almacenan en MongoDB.
- Una lectura inválida no reemplaza la última medición válida.

## 13. Dashboard y visualización

El dashboard desarrollado con Streamlit permite:

- Consultar el historial de mediciones almacenadas.
- Filtrar los registros por fecha inicial y final.
- Seleccionar todas las fuentes o consultar MQTT y Telegram por separado.
- Visualizar gráficas históricas de temperatura y humedad.
- Diferenciar las fuentes mediante las series de las gráficas.
- Consultar una tabla detallada con fecha, hora, fuente y valores registrados.
- Visualizar indicadores de cantidad de mediciones y promedios.

Cuando no existen registros para el periodo seleccionado, el sistema informa que no se encontraron mediciones y no genera estadísticas ficticias.

## 14. Análisis con inteligencia artificial

El sistema integra Google Gemini para generar resúmenes en español a partir de las mediciones seleccionadas.

Antes de enviar los datos a Gemini, Python calcula estadísticas como:

- Cantidad de mediciones por fuente.
- Temperatura mínima, máxima y promedio.
- Humedad mínima, máxima y promedio.

Gemini utiliza estas estadísticas para generar un resumen que diferencia las fuentes MQTT y Telegram.

El resultado se presenta en el dashboard y puede enviarse al operador mediante el bot de Telegram.

Cuando no existen mediciones disponibles, no se solicita el análisis a la inteligencia artificial.

## 15. Seguridad

- Las credenciales se almacenan en variables de entorno.
- El archivo `.env` no debe subirse al repositorio.
- El acceso al bot de Telegram está restringido al operador autorizado.
- Las mediciones inválidas son rechazadas antes de su almacenamiento.
- Se utiliza un archivo `.env.example` como plantilla de configuración sin credenciales reales.

## 16. Evidencias y pruebas

Se realizan pruebas para comprobar:

- Recepción de mediciones automáticas mediante MQTT.
- Registro de mediciones manuales mediante Telegram.
- Almacenamiento de información en MongoDB.
- Rechazo de mediciones inválidas.
- Conservación de los datos después de reiniciar el programa.
- Consulta de mediciones mediante filtros de fechas y fuentes.
- Visualización de gráficas y tablas.
- Generación de resúmenes con Gemini.
- Envío del resumen generado al operador mediante Telegram.
- Comportamiento del dashboard cuando no existen mediciones para el periodo seleccionado.

Las capturas de las pruebas se encuentran organizadas en la carpeta `Evidencias`.

## 17. Integrantes

- [Nombre de la integrante 1]
- [Nombre de la integrante 2]

## 18. Actividad académica

**EA3 — Dashboard del microinvernadero con MQTT, Telegram, MongoDB e IA.**

Proyecto: Microinvernadero Ambiental.