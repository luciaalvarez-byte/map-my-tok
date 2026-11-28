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
python app.py
```

Abre http://127.0.0.1:8050. Pega un enlace de vídeo y pulsa **Leer descripción**.
Revisa la pista, indica el nombre y la ciudad, y busca la ubicación. Selecciona
un resultado o introduce las coordenadas a mano. Elige una categoría y pulsa
**Confirmar ubicación y guardar**. Pulsa un marcador para ver los enlaces. Usa
la lista de lugares para cargar una ficha para editarla o para borrarla.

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
