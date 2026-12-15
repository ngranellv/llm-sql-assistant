# llm-sql-assistant
# Asistente de consultas en lenguaje natural a SQL

Aplicación en Python que traduce preguntas en español a consultas SQL con un modelo de lenguaje (Gemini), las valida, las ejecuta sobre una base de datos SQLite en modo solo lectura y muestra el resultado en una interfaz web.

**Proyecto en desarrollo.** El núcleo y la interfaz funcionan; la evaluación sistemática del modelo está en preparación (ver [Estado](#estado-y-próximos-pasos)).

<!-- Cuando añadas una captura en docs/demo.png, descomenta la línea siguiente -->
<!-- ![Interfaz de la aplicación](docs/demo.png) -->

## Qué hace

Se escribe una pregunta en español y la aplicación devuelve el SQL que ha generado el modelo junto con el resultado, en tabla y, si el resultado es una categoría con un valor numérico, también en gráfico de barras. Mostrar siempre el SQL permite revisar lo que se ha ejecutado en lugar de fiarse a ciegas del modelo.

Ejemplos de preguntas sobre la base de datos de prueba (Chinook, una tienda de música):

- ¿Cuántos clientes hay de España?
- ¿Cuántos clientes hay por país?
- ¿Qué géneros musicales tienen más de 100 canciones?
- ¿Cuáles son los 5 artistas que más ingresos han generado?

## Tecnologías

Python · SQLite · API de Gemini (SDK `google-genai`) · pandas · Streamlit

## Cómo funciona

```mermaid
flowchart LR
    A["Pregunta en español"] --> B["Prompt con el esquema de la base de datos"]
    B --> C["Gemini genera el SQL"]
    C --> D{"Validación"}
    D -- "rechazada" --> X["Mensaje de error"]
    D -- "válida" --> E["Ejecución en solo lectura"]
    E -- "error de SQLite" --> F["Se devuelve el error al modelo (máx. 3 intentos)"]
    F --> C
    E -- "correcta" --> G["Tabla y gráfico"]
```

### Decisiones de diseño

- **El esquema se lee de la propia base de datos.** Se envían al modelo las sentencias `CREATE TABLE` completas, con tipos y claves foráneas, de modo que puede deducir los `JOIN` sin que yo mantenga una descripción a mano.
- **Seguridad en dos capas.** La validación solo admite una consulta que empiece por `SELECT` o `WITH` y rechaza palabras como `DROP`, `DELETE` o `UPDATE`, ignorando lo que aparece dentro de textos entre comillas (para no rechazar, por ejemplo, `LIKE '%Update%'`). Además, la base de datos se abre en modo solo lectura (`mode=ro`), de modo que SQLite se negaría a escribir aunque algo superase la validación.
- **Autocorrección acotada.** Si SQLite devuelve un error, se envía al modelo su consulta fallida junto con el mensaje de error, hasta 3 intentos. Los rechazos de seguridad nunca se reintentan.
- **Tolerancia a picos de demanda de la API.** Ante errores temporales (500, 503, 504) se reintenta con esperas crecientes de 2, 4 y 8 segundos. Los demás errores no se reintentan, porque repetirlos no los arregla.
- **Motor separado de la interfaz.** `llm_sql.py` contiene toda la lógica y lo reutilizan la interfaz web, la terminal y el script de evaluación.

## Instalación y uso

Requiere Python 3.10 o superior y una clave de API de Gemini (se obtiene en [Google AI Studio](https://aistudio.google.com)).

```bash
git clone https://github.com/ngranellv/llm-sql-assistant.git
cd llm-sql-assistant

python -m venv venv
venv\Scripts\activate          # en macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Crea un archivo `.env` a partir de `.env.example` y escribe tu clave:

```
GOOGLE_API_KEY=tu_clave_aqui
```

Interfaz web:

```bash
streamlit run app.py
```

O por terminal:

```bash
python llm_sql.py
```

El nombre del modelo está en la constante `MODELO` de `llm_sql.py`. Los modelos de Google cambian de nombre con frecuencia, así que si aparece un error de "modelo no encontrado" habrá que actualizarla.

## Estructura del proyecto

```
llm-sql-assistant/
├── app.py                 # Interfaz web (Streamlit)
├── llm_sql.py             # Motor: pregunta → SQL → validación → ejecución
├── evaluacion.py          # Mide el acierto del asistente
├── casos_evaluacion.py    # Preguntas con su SQL correcto
├── ejercicios_sql.txt     # Consultas SQL de práctica
├── chinook.db             # Base de datos de ejemplo
├── requirements.txt
└── .env.example
```

## Evaluación

`casos_evaluacion.py` contiene preguntas con su SQL correcto, escrito y verificado a mano. `evaluacion.py` pasa cada pregunta por el asistente y compara el resultado con el de la consulta correcta. Compara los resultados y no el texto del SQL, porque dos consultas distintas pueden ser equivalentes. Se ignoran los nombres de columna, su orden y, salvo que el caso lo indique, el orden de las filas. Al terminar guarda `resultados.csv` y muestra el porcentaje de acierto total y por tipo de pregunta.

```bash
python evaluacion.py
```

**Resultados:** todavía no publicados. La primera tanda de casos propios está en preparación y las cifras aparecerán aquí cuando existan.

## Limitaciones conocidas

- **Una consulta válida puede responder mal y nadie lo nota.** Si el modelo usa la tabla equivocada para calcular ingresos, o un `JOIN` duplica filas, no hay ningún error que lo delate. Solo la evaluación contra consultas de referencia lo detecta.
- **Chinook es una base de datos muy conocida.** El modelo puede haberla visto durante su entrenamiento, lo que podría inflar el acierto frente a un esquema desconocido.
- **La validación es conservadora.** Rechaza consultas con palabras como `UPDATE` o `DROP` fuera de textos entre comillas, aunque en algún caso fueran legítimas (por ejemplo, una columna sin comillas con ese nombre).
- **Depende de una API externa en nivel gratuito**, con límites de uso y posibles picos de demanda.
- **Cada pregunta es independiente:** el asistente no recuerda las anteriores.
- **Solo está probado con SQLite y Chinook.** Usarlo con otra base de datos exigiría adaptar la conexión.

## Estado y próximos pasos

- [x] Traducción de pregunta a SQL con validación y base de datos de solo lectura
- [x] Autocorrección de errores de SQL y reintentos ante picos de demanda
- [x] Interfaz web con Streamlit
- [x] Script de evaluación
- [ ] Primera tanda de casos de evaluación propios y publicación de resultados
- [ ] Mejoras del prompt (valores de ejemplo, descripciones de las tablas), medidas con la evaluación
- [ ] Dashboard en Power BI sobre la misma base de datos (planeado)

## Desarrollo y créditos

Este proyecto se ha desarrollado con la asistencia de un modelo de lenguaje (Claude, de Anthropic) como herramienta de apoyo. Las decisiones de diseño, las pruebas y la evaluación son mías.

La base de datos de ejemplo es [Chinook](https://github.com/lerocha/chinook-database); su licencia y condiciones de uso están en el repositorio original.
