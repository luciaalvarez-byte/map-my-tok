# Map My Tok

## Descripción

Map My Tok es una aplicación web desarrollada en Python que permite organizar y visualizar en un mapa interactivo lugares descubiertos a través de vídeos de TikTok. A partir de la URL de un vídeo, la aplicación tratará de identificar y geolocalizar el lugar mencionado, permitiendo al usuario almacenarlo, clasificarlo y consultarlo posteriormente.

## Objetivos

- Desarrollar una aplicación web interactiva basada en un mapa.
- Extraer información de vídeos de TikTok a partir de su URL.
- Identificar y geolocalizar automáticamente los lugares mencionados.
- Clasificar los lugares mediante técnicas de Machine Learning.
- Permitir la organización mediante categorías, colecciones, filtros y estados.
- Facilitar el acceso posterior al vídeo original y a la ubicación en Google Maps.

## Plan de trabajo inicial

1. Desarrollo de la estructura básica de la aplicación y del mapa interactivo.
2. Integración de URLs de TikTok y extracción de información.
3. Implementación de la detección y geolocalización de lugares.
4. Incorporación de categorías, colecciones, filtros y almacenamiento de datos.
5. Desarrollo y evaluación del modelo de clasificación.
6. Mejora de la interfaz, pruebas y despliegue de la aplicación.

## Ejecutar en local

En VS Code, selecciona el intérprete del entorno Conda `map-my-tok` (Python 3.11).
Abre una terminal integrada y ejecuta:

```sh
conda activate map-my-tok
python -m pip install -r requirements.txt
python entrenar_modelo.py
python app.py
```

Abre http://127.0.0.1:8050. Pega un enlace de vídeo y pulsa **Leer descripción**.
Revisa la pista, indica el nombre y la ciudad, y busca la ubicación. Selecciona
un resultado o introduce las coordenadas a mano. Elige una categoría y pulsa
**Confirmar ubicación y guardar**. Puedes asignar una colección existente o
escribir un nombre nuevo para crearla al guardar. Usa los filtros del mapa
para combinar categoría, colección, estado y valoración. Selecciona un
marcador o una ficha para ver sus enlaces, editarla o borrarla.

La base local se crea en `mapmytok.db`. Si la descripción no está disponible,
puedes completar el formulario a mano. Cuando yt-dlp puede resolver un enlace
corto, se guarda la URL del vídeo para reconocer duplicados. Si la resolución
falla, solo se pueden detectar repeticiones de ese mismo enlace corto.

### Búsqueda de ubicaciones

[Política de uso del Nominatim público](https://operations.osmfoundation.org/policies/nominatim/).
La búsqueda se ejecuta solo cuando se pulsa el botón. La aplicación local usa un
User-Agent identificable, reutiliza resultados en memoria y espacia las
peticiones más de un segundo. El servicio es para uso moderado y requiere
atribución a OpenStreetMap. Evita enviar datos personales o confidenciales.
Puedes indicar otra URL de búsqueda compatible mediante `NOMINATIM_URL`.

## Desplegar la demo en Render

1. Revisa el commit de despliegue y sube a GitHub la rama que lo contiene.
   Si conservas la rama y el remoto actuales, ejecuta `git push origin main`.
2. En el panel de Render, selecciona **+ New → Blueprint**. Conecta tu cuenta de
   GitHub si hace falta y pulsa **Connect** junto al repositorio de MapMyTok.
3. Elige un nombre para el Blueprint, selecciona la rama que subiste y deja
   `render.yaml` como ruta del Blueprint.
4. Confirma que la vista previa muestra un único servicio web Python llamado
   `mapmytok` con plan **Free**. Pulsa **Deploy Blueprint**.
5. Abre el servicio, revisa los logs del primer despliegue y abre su URL
   `onrender.com`. Comprueba que carga el mapa y prueba con un lugar de ejemplo.
   El primer acceso tras un periodo de inactividad puede tardar mientras el
   servicio gratuito vuelve a arrancar.

Render selecciona Python 3.11 mediante `.python-version` e instala las
dependencias y entrena una vez por compilación con
`pip install -r requirements.txt && python entrenar_modelo.py`. Inicia Gunicorn con un
worker con dos hilos y sin el modo debug de Dash. Así puede responder a otra
petición mientras una consulta externa está en curso:

```sh
gunicorn --bind "0.0.0.0:$PORT" --workers 1 --threads 2 --timeout 60 --no-control-socket app:server
```

`PORT` lo proporciona Render. El entorno Conda es solo para desarrollo local.
Para probar el mismo arranque en local, instala las dependencias y usa
`PORT=8050` al ejecutar el comando. La extracción de TikTok y la búsqueda
geográfica dependen de sus servicios externos. Si fallan, puedes completar el
formulario y las coordenadas manualmente.

[Crear un Blueprint en Render](https://render.com/docs/infrastructure-as-code) ·
[Versión de Python](https://render.com/docs/python-version)

### SQLite y persistencia

La aplicación crea la tabla al arrancar si aún no existe. Puedes elegir dónde
guardar SQLite con `MAPMYTOK_DB_PATH`. En local, el valor predeterminado es
`mapmytok.db` junto a `app.py`. El Blueprint usa
`/tmp/mapmytok/mapmytok.db`.

**En Render Free, SQLite es temporal.** Los lugares guardados pueden perderse
cuando el servicio se reinicia, se suspende por inactividad o se vuelve a
desplegar. La demo usa una base común: cualquiera con acceso puede ver, editar
y borrar los registros. Usa solo datos de demostración.

Para conservar los datos, puedes usar un plan de Render que admita un disco
persistente y apuntar `MAPMYTOK_DB_PATH` a un archivo dentro del volumen. Otra
opción es utilizar PostgreSQL gestionado y adaptar la capa de almacenamiento.

[Limitaciones de Render Free](https://render.com/docs/free) ·
[Discos persistentes de Render](https://render.com/docs/disks)

## Uso de IA en el desarrollo

Se utilizó OpenAI Codex como asistente para revisar el código, implementar
funcionalidades, preparar el despliegue y redactar documentación. También se
usó para diseñar y ejecutar comprobaciones locales. MapMyTok no llama a un
servicio externo de IA durante su ejecución. Usa un clasificador local de
scikit-learn entrenado con ejemplos sintéticos generados para el proyecto.


## Clasificación automática

El CSV `datos/lugares_etiquetados.csv` contiene 150 ejemplos escritos en español,
25 por categoría. Todos están marcados como `Sintético` en la columna `origen`.
Los nombres incluidos son ejemplos inventados y la columna `nombre` es opcional.

El pipeline usa TF-IDF de palabras y pares de palabras y regresión logística
multiclase. TF-IDF pondera las expresiones según su frecuencia y la regresión
logística aprende cómo distinguir las seis categorías. Se usa la misma
preparación del texto al entrenar y al predecir, combinando la descripción con
el nombre del lugar si está disponible.

`python entrenar_modelo.py` usa una partición estratificada con semilla 42
(120 ejemplos de entrenamiento y 30 de prueba, cinco de cada categoría).
Imprime las métricas y genera `artefactos_ml/evaluacion.json` y
`artefactos_ml/clasificador.pkl`. Después de medir, vuelve a entrenar el
clasificador de la aplicación con los 150 ejemplos. Reinicia Dash después
de regenerar los archivos. El proceso de Dash carga el clasificador entrenado
cuando se necesita y reutiliza esa instancia para las predicciones.

La evaluación inicial obtuvo 19 de 30 aciertos (63,3 % de exactitud, 67,8 %
de precisión macro, 63,3 % de recall macro y 63,6 % de F1 macro). La sección
**Cómo funciona la clasificación automática** muestra la distribución, las
métricas por categoría y la matriz de confusión del informe generado.
Las métricas macro promedian el resultado de las seis categorías con el mismo
peso. Las predicciones de la evaluación siempre eligen una categoría. En el
formulario se omite la sugerencia si la descripción es demasiado breve o
tiene poco vocabulario conocido. Con suficiente texto, una puntuación máxima
inferior a 0,28 se muestra como una sugerencia de baja confianza. La puntuación
no se interpreta como probabilidad de acierto en vídeos reales. Con cinco ejemplos sintéticos de prueba por clase, la evaluación es
exploratoria y no permite estimar de forma fiable el rendimiento en producción.

Para probarlo, inicia la aplicación tras entrenar y pega la URL de un vídeo
público en español cuya descripción mencione detalles del lugar o la actividad.
Puedes escribir su nombre antes de pulsar **Leer descripción**. Si hay una
sugerencia, se selecciona en **Categoría** y puedes cambiarla. Una categoría
ya seleccionada se conserva. Si no hay sugerencia, selecciona la categoría
manualmente y continúa con el guardado.
