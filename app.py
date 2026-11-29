import sqlite3
from urllib.parse import urlencode

from dash import Dash, Input, Output, State, ctx, dcc, html, no_update
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from requests import RequestException

from base_datos import (
    CATEGORIAS, ESTADOS, consultar_colecciones, consultar_lugares, crear_base_datos,
    eliminar_lugar, guardar_lugar,
)
from buscar_coordenadas import buscar_coordenadas, validar_coordenadas
from probar_tiktok import extraer_metadatos, normalizar_url
from procesar_texto import extraer_pista_ubicacion

app = Dash(__name__)
server = app.server
crear_base_datos()
MADRID = {"lat": 40.4168, "lon": -3.7038}
COLORES = dict(zip(CATEGORIAS, px.colors.qualitative.Plotly))


def crear_mapa(lugares):
    if not lugares:
        # Plotly necesita una traza para crear el mapa aunque aún no haya registros.
        figura = go.Figure(go.Scattermap(
            lat=[MADRID["lat"]], lon=[MADRID["lon"]], mode="markers",
            marker={"opacity": 0}, hoverinfo="skip", showlegend=False,
        ))
        return figura.update_layout(map_center=MADRID, map_zoom=12, map_style="carto-positron")

    datos = pd.DataFrame(lugares, columns=["id", "nombre", "latitud", "longitud", "categoria"])
    datos["categoria"] = datos["categoria"].fillna("Sin categoría")
    vista = {}
    if datos["latitud"].nunique() == datos["longitud"].nunique() == 1:
        vista = {"center": {"lat": datos.iloc[0]["latitud"], "lon": datos.iloc[0]["longitud"]},
                 "zoom": 12}
    return px.scatter_map(
        datos, lat="latitud", lon="longitud", hover_name="nombre", color="categoria",
        color_discrete_map=COLORES, custom_data=["id"], map_style="carto-positron", **vista
    )


def opciones_valoracion():
    return [{"label": f"{n} {'estrella' if n == 1 else 'estrellas'}", "value": n}
            for n in range(1, 6)]


def filtrar_lugares(lugares, categoria, coleccion, estado, valoracion):
    filtros = {"categoria": categoria, "coleccion": coleccion,
               "estado": estado, "valoracion": valoracion}
    return [lugar for lugar in lugares
            if all(valor is None or lugar[campo] == valor for campo, valor in filtros.items())]


app.layout = html.Div([
    html.H1("MapMyTok"),
    html.P("Organiza tus lugares guardados de TikTok en un mapa interactivo."),
    html.Section([
        html.H2("Filtros del mapa"),
        dcc.Dropdown(CATEGORIAS, id="filtro-categoria", placeholder="Todas las categorías"),
        dcc.Dropdown(id="filtro-coleccion", placeholder="Todas las colecciones"),
        dcc.Dropdown(ESTADOS, id="filtro-estado", placeholder="Todos los estados"),
        dcc.Dropdown(opciones_valoracion(), id="filtro-valoracion", placeholder="Todas las valoraciones"),
        html.Button("Mostrar todos los lugares", id="boton-mostrar-todos"),
        html.Button("Limpiar filtros", id="boton-limpiar-filtros"),
    ]),
    dcc.Graph(id="mapa-lugares", figure=crear_mapa([]), clear_on_unhover=True),
    html.Div(id="detalle-lugar"),
    html.Div(id="mensaje-lista", role="status"),
    html.H3("Lugares guardados"),
    dcc.Dropdown(id="selector-lugar", placeholder="Selecciona un lugar para gestionar"),
    html.Button("Cargar para editar", id="boton-editar"),
    html.Button("Nuevo lugar", id="boton-nuevo"),
    dcc.ConfirmDialogProvider(
        html.Button("Eliminar"), id="boton-eliminar",
        message="¿Quieres eliminar el lugar seleccionado en la lista?",
    ),
    dcc.Store(id="actualizacion", data=0),
    dcc.Store(id="lugar-editado"),
    dcc.Store(id="video-extraido"),
    html.H3(id="titulo-formulario", children="Añadir un lugar"),
    html.Label("URL del vídeo", htmlFor="url-tiktok"),
    dcc.Input(id="url-tiktok", type="url", placeholder="https://www.tiktok.com/…",
              style={"width": "350px"}),
    html.Button("Leer descripción", id="boton-anadir"),
    html.Div(id="mensaje-url", role="status"),
    html.H4("Ubicación"),
    html.Label("Nombre del lugar o dirección", htmlFor="direccion-busqueda"),
    dcc.Input(id="direccion-busqueda", type="text", placeholder="Ej. Hotel Claridge"),
    html.Label("Ciudad", htmlFor="ciudad"),
    dcc.Input(id="ciudad", type="text", placeholder="Ej. Madrid"),
    html.Button("Buscar ubicación", id="boton-buscar"),
    html.P(html.A("Datos de ubicación © OpenStreetMap", href="https://www.openstreetmap.org/copyright")),
    html.Div(id="resultado-busqueda", role="status"),
    dcc.RadioItems(id="opciones-ubicacion"),
    dcc.Store(id="ubicacion-encontrada"),
    html.P("Para usar latitud y longitud, deja la búsqueda sin seleccionar o elige «Usar coordenadas manuales»."),
    html.Label("Latitud", htmlFor="latitud"),
    dcc.Input(id="latitud", type="number", min=-90, max=90, step="any"),
    html.Label("Longitud", htmlFor="longitud"),
    dcc.Input(id="longitud", type="number", min=-180, max=180, step="any"),
    html.H4("Datos del lugar"),
    html.Label("Categoría"),
    dcc.Dropdown(CATEGORIAS, id="categoria", placeholder="Elige una categoría"),
    html.Label("Colección"),
    dcc.Dropdown(id="coleccion", placeholder="Sin colección"),
    html.Label("Nueva colección", htmlFor="nueva-coleccion"),
    dcc.Input(id="nueva-coleccion", type="text", placeholder="Ej. Viaje a Londres"),
    html.Small("Si escribes un nombre nuevo, se usará al guardar este lugar."),
    html.Label("Estado"),
    dcc.Dropdown(ESTADOS, "Pendiente", id="estado", clearable=False),
    html.Label("Valoración"),
    dcc.Dropdown(
        opciones_valoracion(),
        id="valoracion", placeholder="Opcional",
    ),
    html.Label("Comentarios", htmlFor="comentarios"),
    dcc.Textarea(id="comentarios"),
    html.Div(html.Button("Confirmar ubicación y guardar", id="boton-confirmar")),
    html.Div(id="mensaje-confirmacion", role="status"),
])


@app.callback(
    Output("mensaje-url", "children"),
    Output("video-extraido", "data"),
    Output("titulo-formulario", "children"),
    Output("lugar-editado", "data"),
    Output("url-tiktok", "value"),
    Output("direccion-busqueda", "value"),
    Output("ciudad", "value"),
    Output("latitud", "value"),
    Output("longitud", "value"),
    Output("categoria", "value"),
    Output("coleccion", "value"),
    Output("estado", "value"),
    Output("valoracion", "value"),
    Output("comentarios", "value"),
    Output("nueva-coleccion", "value"),
    Input("boton-anadir", "n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    State("url-tiktok", "value"),
    State("selector-lugar", "value"),
    prevent_initial_call=True,
)
def preparar_formulario(n_extraer, n_editar, n_nuevo, url, seleccionado):
    if ctx.triggered_id == "boton-anadir":
        url = normalizar_url(url)
        if not url:
            return "Introduce un enlace a un vídeo de TikTok.", None, *([no_update] * 13)
        descripcion, canonica = extraer_metadatos(url)
        pista = extraer_pista_ubicacion(descripcion)
        if descripcion:
            aviso = f"Posible ubicación: {pista}" if pista else "Introduce el nombre del lugar y su ciudad."
            mensaje = html.Div([html.H4("Descripción del vídeo"), html.P(descripcion), html.P(aviso)])
        else:
            mensaje = "No se obtuvo la descripción. Introduce el nombre del lugar y su ciudad."
        return (mensaje, {"original": url, "canonica": canonica}, no_update, no_update,
                no_update, pista or no_update, *([no_update] * 9))

    if ctx.triggered_id == "boton-editar":
        try:
            lugar = next((lugar for lugar in consultar_lugares() if lugar["id"] == seleccionado), None)
        except sqlite3.Error:
            return "No se pudo leer la base de datos.", *([no_update] * 14)
        if lugar is None:
            return "Selecciona un lugar guardado para editarlo.", *([no_update] * 14)
        return (
            "", None, f"Editar {lugar['nombre']}", lugar["id"], lugar["url_tiktok"],
            lugar["nombre"], None, lugar["latitud"], lugar["longitud"], lugar["categoria"],
            lugar["coleccion"] or None, lugar["estado"] or "Pendiente",
            lugar["valoracion"], lugar["comentarios"], None,
        )

    return "", None, "Añadir un lugar", None, None, None, None, None, None, None, None, "Pendiente", None, None, None


def consulta_ubicacion(nombre, ciudad):
    return ", ".join(parte.strip() for parte in (nombre, ciudad) if parte and parte.strip())


@app.callback(
    Output("resultado-busqueda", "children"),
    Output("ubicacion-encontrada", "data"),
    Output("opciones-ubicacion", "options"),
    Output("opciones-ubicacion", "value"),
    Input("boton-buscar", "n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    Input("direccion-busqueda", "value"),
    Input("ciudad", "value"),
    prevent_initial_call=True,
)
def buscar_ubicacion(n_buscar, n_editar, n_nuevo, nombre, ciudad):
    if ctx.triggered_id != "boton-buscar":
        return "", None, [], None
    if not (nombre or "").strip():
        return "Introduce el nombre o dirección del lugar y su ciudad.", None, [], None
    consulta = consulta_ubicacion(nombre, ciudad)
    try:
        resultados = buscar_coordenadas(consulta)
    except (RequestException, ValueError, KeyError, TypeError):
        return "El servicio de ubicaciones no está disponible. Puedes introducir coordenadas.", None, [], None
    if not resultados:
        return "Sin resultados. Introduce las coordenadas manualmente.", None, [], None
    opciones = [{"label": f"{lugar['nombre']} ({lugar['latitud']}, {lugar['longitud']})", "value": i}
                for i, lugar in enumerate(resultados)]
    opciones.append({"label": "Usar coordenadas manuales", "value": "manual"})
    return "Selecciona la ubicación correcta.", {"consulta": consulta, "resultados": resultados}, opciones, None


@app.callback(
    Output("mensaje-confirmacion", "children"),
    Output("actualizacion", "data"),
    Input("boton-confirmar", "n_clicks"),
    Input("boton-eliminar", "submit_n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    State("actualizacion", "data"),
    State("lugar-editado", "data"),
    State("selector-lugar", "value"),
    State("url-tiktok", "value"),
    State("video-extraido", "data"),
    State("direccion-busqueda", "value"),
    State("ciudad", "value"),
    State("ubicacion-encontrada", "data"),
    State("opciones-ubicacion", "value"),
    State("latitud", "value"),
    State("longitud", "value"),
    State("categoria", "value"),
    State("coleccion", "value"),
    State("nueva-coleccion", "value"),
    State("estado", "value"),
    State("valoracion", "value"),
    State("comentarios", "value"),
    prevent_initial_call=True,
)
def gestionar_lugar(n_guardar, n_eliminar, n_editar, n_nuevo, actualizacion, editado, seleccionado,
                    url, video, nombre, ciudad, busqueda, opcion, latitud, longitud,
                    categoria, coleccion, nueva_coleccion, estado, valoracion, comentarios):
    accion = ctx.triggered_id
    if accion in {"boton-editar", "boton-nuevo"}:
        return "", no_update
    try:
        if accion == "boton-eliminar":
            if seleccionado is None:
                return "Selecciona un lugar guardado para eliminarlo.", no_update
            eliminar_lugar(seleccionado)
            return "Lugar eliminado.", actualizacion + 1
        if busqueda and opcion is None:
            return "Selecciona un resultado o elige «Usar coordenadas manuales».", no_update
        if isinstance(opcion, int):
            if (not busqueda or busqueda["consulta"] != consulta_ubicacion(nombre, ciudad)
                    or not 0 <= opcion < len(busqueda["resultados"])):
                return "La búsqueda ha cambiado. Vuelve a buscar la ubicación.", no_update
            lugar = busqueda["resultados"][opcion]
            latitud, longitud = lugar["latitud"], lugar["longitud"]
        if not validar_coordenadas(latitud, longitud):
            return "Selecciona una ubicación o introduce latitud y longitud válidas.", no_update
        url = normalizar_url(url)
        if video and url == video["original"]:
            url = video["canonica"]
        coleccion = (nueva_coleccion or "").strip() or coleccion
        guardar_lugar(nombre, latitud, longitud, url, categoria, coleccion, estado,
                      valoracion, comentarios, id_lugar=editado)
        return "Lugar actualizado." if editado else "Lugar guardado.", actualizacion + 1
    except ValueError as error:
        return str(error), no_update
    except sqlite3.Error:
        return "No se pudo guardar el cambio en SQLite. Inténtalo de nuevo.", no_update


@app.callback(
    Output("filtro-categoria", "value"),
    Output("filtro-coleccion", "value"),
    Output("filtro-estado", "value"),
    Output("filtro-valoracion", "value"),
    Input("boton-mostrar-todos", "n_clicks"),
    Input("boton-limpiar-filtros", "n_clicks"),
    prevent_initial_call=True,
)
def limpiar_filtros(n_mostrar, n_limpiar):
    return None, None, None, None


@app.callback(
    Output("mapa-lugares", "figure"),
    Output("selector-lugar", "options"),
    Output("selector-lugar", "value"),
    Output("filtro-coleccion", "options"),
    Output("coleccion", "options"),
    Output("mensaje-lista", "children"),
    Input("actualizacion", "data"),
    Input("filtro-categoria", "value"),
    Input("filtro-coleccion", "value"),
    Input("filtro-estado", "value"),
    Input("filtro-valoracion", "value"),
    State("selector-lugar", "value"),
)
def actualizar_mapa(actualizacion, categoria, coleccion, estado, valoracion, seleccionado):
    try:
        colecciones = consultar_colecciones()
        lugares = consultar_lugares()
    except sqlite3.Error:
        return no_update, no_update, no_update, no_update, no_update, "No se pudo abrir la base de datos."
    opciones = [{"label": lugar["nombre"], "value": lugar["id"]} for lugar in lugares]
    seleccion = seleccionado if any(item["value"] == seleccionado for item in opciones) else None
    visibles = filtrar_lugares(lugares, categoria, coleccion, estado, valoracion)
    if not lugares:
        mensaje = "Todavía no hay lugares guardados."
    elif not visibles:
        mensaje = "Ningún lugar coincide con los filtros."
    else:
        mensaje = "1 lugar en el mapa" if len(visibles) == 1 else f"{len(visibles)} lugares en el mapa"
    return crear_mapa(visibles), opciones, seleccion, colecciones, colecciones, mensaje


@app.callback(
    Output("detalle-lugar", "children"),
    Input("mapa-lugares", "clickData"),
    Input("actualizacion", "data"),
    Input("filtro-categoria", "value"),
    Input("filtro-coleccion", "value"),
    Input("filtro-estado", "value"),
    Input("filtro-valoracion", "value"),
    prevent_initial_call=True,
)
def mostrar_detalle(click, actualizacion, categoria, coleccion, estado, valoracion):
    if not click or ctx.triggered_id != "mapa-lugares":
        return ""
    puntos = click.get("points") or []
    if not puntos or not puntos[0].get("customdata"):
        return ""
    id_lugar = puntos[0]["customdata"][0]
    try:
        lugar = next((lugar for lugar in consultar_lugares() if lugar["id"] == id_lugar), None)
    except sqlite3.Error:
        return "No se pudo consultar el lugar."
    if not lugar:
        return "El lugar ya no está disponible."
    destino = urlencode({"api": 1, "query": f"{lugar['latitud']},{lugar['longitud']}"})
    url = normalizar_url(lugar["url_tiktok"])
    return html.Div([
        html.H3(lugar["nombre"]),
        html.P(" · ".join(filter(None, (lugar["categoria"], lugar["coleccion"])))),
        html.P([html.Strong("Estado: "), lugar["estado"] or "Pendiente"]),
        html.P([html.Strong("Valoración: "),
                f"{'★' * lugar['valoracion']} {lugar['valoracion']}/5" if lugar["valoracion"] else "Sin valoración"]),
        html.P(lugar["comentarios"]) if lugar["comentarios"] else None,
        html.A("Ver TikTok", href=url, target="_blank", rel="noopener noreferrer") if url else None,
        " · " if url else None,
        html.A("Abrir en Google Maps", href=f"https://www.google.com/maps/search/?{destino}",
               target="_blank", rel="noopener noreferrer"),
    ])


if __name__ == "__main__":
    app.run(debug=True)
