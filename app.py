import sqlite3
from time import time_ns
from urllib.parse import urlencode

from dash import ALL, Dash, Input, Output, State, ctx, dcc, html, no_update
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from requests import RequestException

from base_datos import (
    clave_coleccion, consultar_colecciones, consultar_lugares, crear_base_datos,
    eliminar_lugar, guardar_lugar,
)
from buscar_coordenadas import buscar_lugar, clave_texto, validar_coordenadas
from interfaz import COLORES, crear_interfaz, ficha_ubicacion, lista_lugares
from modelo_lugares import sugerir_categoria
from probar_tiktok import extraer_metadatos, normalizar_url
from procesar_texto import extraer_ciudad, extraer_lugar_y_direccion

app = Dash(__name__, title="MapMyTok", update_title="Actualizando…")
app.index_string = app.index_string.replace("<html>", '<html lang="es">', 1)
server = app.server
crear_base_datos()
MADRID = {"lat": 40.4168, "lon": -3.7038}


def crear_mapa(lugares):
    if not lugares:
        # Plotly necesita una traza para crear el mapa aunque aún no haya registros.
        figura = go.Figure(go.Scattermap(
            lat=[MADRID["lat"]], lon=[MADRID["lon"]], mode="markers",
            marker={"opacity": 0}, hoverinfo="skip", showlegend=False,
        ))
        figura.update_layout(map_center=MADRID, map_zoom=12, map_style="carto-positron")
        return ajustar_mapa(figura)

    datos = pd.DataFrame(lugares, columns=["id", "nombre", "latitud", "longitud", "categoria"])
    datos["categoria"] = datos["categoria"].fillna("Sin categoría")
    vista = {}
    if datos["latitud"].nunique() == datos["longitud"].nunique() == 1:
        vista = {"center": {"lat": datos.iloc[0]["latitud"], "lon": datos.iloc[0]["longitud"]},
                 "zoom": 12}
    figura = px.scatter_map(
        datos, lat="latitud", lon="longitud", hover_name="nombre", color="categoria",
        color_discrete_map=COLORES, custom_data=["id"], map_style="carto-positron", **vista
    )
    figura.update_traces(marker={"size": 13}, hovertemplate="<b>%{hovertext}</b><extra></extra>")
    return ajustar_mapa(figura)


def ajustar_mapa(figura):
    return figura.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0}, showlegend=False,
        paper_bgcolor="#e8eee9", font={"family": "system-ui, sans-serif"},
    )


def filtrar_lugares(lugares, categoria, coleccion, estado, valoracion):
    filtros = {"categoria": categoria, "coleccion": coleccion,
               "estado": estado, "valoracion": valoracion}
    return [lugar for lugar in lugares
            if all(valor is None or lugar[campo] == valor for campo, valor in filtros.items())]


app.layout = crear_interfaz(crear_mapa([]))


def coincide_url(url, url_formulario, video):
    if url == url_formulario:
        return True
    return bool(url and url_formulario and video
                and {url, url_formulario} <= {video["original"], video["canonica"]})


def formulario_nuevo(url=no_update, url_formulario=None):
    return (
        "", None, "Añadir un lugar", None, url, "", "", None, None, None,
        None, "Pendiente", 0, "", "", "", url_formulario,
    )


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
    Output("direccion-ubicacion", "value"),
    Output("url-formulario", "data"),
    Input("boton-anadir", "n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    Input("abrir-editor", "n_clicks"),
    Input("nuevo-lugar-guardado", "data"),
    Input("url-tiktok", "value"),
    State("selector-lugar", "data"),
    State("direccion-busqueda", "value"),
    State("categoria", "value"),
    State("direccion-ubicacion", "value"),
    State("ciudad", "value"),
    State("video-extraido", "data"),
    State("url-formulario", "data"),
    State("lugar-editado", "data"),
    prevent_initial_call=True,
)
def preparar_formulario(n_extraer, n_editar, n_nuevo, n_abrir, nuevo_guardado,
                        url, seleccionado, nombre, categoria, direccion, ciudad, video_anterior,
                        url_formulario, editado):
    accion = "boton-anadir" if "boton-anadir.n_clicks" in ctx.triggered_prop_ids else ctx.triggered_id
    url = normalizar_url(url)
    cambio_video = (url_formulario is not None or editado is not None) and not coincide_url(
        url, url_formulario, video_anterior
    )
    if accion == "url-tiktok":
        if not url or coincide_url(url, url_formulario, video_anterior):
            return (no_update,) * 17
        if cambio_video:
            return formulario_nuevo(url_formulario=url)
        return *([no_update] * 16), url

    if accion == "boton-anadir":
        if not url:
            return "Introduce un enlace a un vídeo de TikTok.", *([no_update] * 16)
        if cambio_video:
            nombre = direccion = ciudad = categoria = video_anterior = None
        descripcion, canonica = extraer_metadatos(url)
        nombre_detectado, direccion_detectada = extraer_lugar_y_direccion(descripcion)
        ciudad_detectada = extraer_ciudad(descripcion, direccion_detectada)
        sugeridos = {}
        if video_anterior and url in (video_anterior["original"], video_anterior["canonica"]):
            sugeridos = dict.fromkeys(video_anterior.get("campos_sugeridos", []))
        valores = {}
        for campo, actual, detectado in (
            ("nombre", nombre, nombre_detectado),
            ("direccion", direccion, direccion_detectada),
            ("ciudad", ciudad, ciudad_detectada),
        ):
            valores[campo] = no_update
            if not actual and detectado and campo not in sugeridos:
                valores[campo] = detectado
                sugeridos[campo] = None
        sugerencia = sugerir_categoria(descripcion, nombre or nombre_detectado) if not categoria else None
        if descripcion:
            aviso = ("Revisa los datos de ubicación sugeridos."
                     if nombre_detectado or direccion_detectada or ciudad_detectada
                     else "Introduce el nombre del lugar o su dirección.")
            mensajes = [html.H4("Descripción del vídeo"), html.P(descripcion), html.P(aviso)]
            if sugerencia:
                mensajes.append(html.P(f"Categoría sugerida: {sugerencia[0]}. Puedes cambiarla antes de guardar."))
            elif not categoria:
                mensajes.append(html.P("Elige la categoría manualmente."))
            mensaje = html.Div(mensajes)
        else:
            mensaje = "No se obtuvo la descripción. Introduce el nombre del lugar y su ciudad."
        video = {"original": url, "canonica": canonica, "campos_sugeridos": list(sugeridos)}
        if cambio_video:
            return (
                mensaje, video, "Añadir un lugar", None, no_update,
                nombre_detectado, ciudad_detectada, None, None, sugerencia[0] if sugerencia else None,
                None, "Pendiente", 0, "", "", direccion_detectada, url,
            )
        return (mensaje, video, no_update, no_update,
                no_update, valores["nombre"], valores["ciudad"], no_update, no_update,
                sugerencia[0] if sugerencia else no_update, *([no_update] * 5),
                valores["direccion"], url if url_formulario is None else no_update)

    if ctx.triggered_id == "boton-editar":
        try:
            lugar = next((lugar for lugar in consultar_lugares() if lugar["id"] == seleccionado), None)
        except sqlite3.Error:
            return "No se pudo leer la base de datos.", *([no_update] * 16)
        if lugar is None:
            return "Selecciona un lugar guardado para editarlo.", *([no_update] * 16)
        return (
            "", None, f"Editar {lugar['nombre']}", lugar["id"], lugar["url_tiktok"],
            lugar["nombre"], None, lugar["latitud"], lugar["longitud"], lugar["categoria"],
            lugar["coleccion"] or None, lugar["estado"] or "Pendiente",
            lugar["valoracion"] if lugar["valoracion"] is not None else 0,
            lugar["comentarios"], None, lugar["direccion"], normalizar_url(lugar["url_tiktok"]),
        )

    return formulario_nuevo(url="")


def referencia_ubicacion(direccion, ciudad):
    return [clave_texto(direccion or ""), clave_texto(ciudad or "")]


def resultado_seleccionado(busqueda, opcion):
    if busqueda and type(opcion) is int and 0 <= opcion < len(busqueda["resultados"]):
        return busqueda["resultados"][opcion]
    return None


@app.callback(
    Output("resultado-busqueda", "children"),
    Output("ubicacion-encontrada", "data"),
    Output("opciones-ubicacion", "options"),
    Output("opciones-ubicacion", "value"),
    Input("boton-buscar", "n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    Input("abrir-editor", "n_clicks"),
    Input("nuevo-lugar-guardado", "data"),
    Input("url-formulario", "data"),
    State("direccion-busqueda", "value"),
    State("direccion-ubicacion", "value"),
    State("ciudad", "value"),
    State("ubicacion-encontrada", "data"),
    State("lugar-editado", "data"),
    prevent_initial_call=True,
)
def buscar_ubicacion(n_buscar, n_editar, n_nuevo, n_abrir, nuevo_guardado,
                     url_formulario, nombre, direccion, ciudad, busqueda_anterior, editado):
    if (set(ctx.triggered_prop_ids) == {"url-formulario.data"} and url_formulario
            and busqueda_anterior and busqueda_anterior.get("sin_video") is True
            and busqueda_anterior["referencia"] == referencia_ubicacion(direccion, ciudad)):
        # La primera URL identifica el borrador que ya tenía una ubicación elegida.
        return no_update, {**busqueda_anterior, "url": url_formulario, "sin_video": False}, no_update, no_update
    if ctx.triggered_id != "boton-buscar":
        return "", None, [], None
    nombre, direccion, ciudad = ((valor or "").strip() for valor in (nombre, direccion, ciudad))
    if not (nombre or direccion):
        return "Escribe el nombre o la dirección del lugar. Puedes añadir la ciudad.", None, [], None
    try:
        resultados = buscar_lugar(nombre, direccion, ciudad)
    except (RequestException, ValueError, KeyError, TypeError):
        return "La búsqueda no está disponible. Inténtalo de nuevo o abre Opciones avanzadas.", None, [], None
    if not resultados:
        if nombre and not direccion:
            return ("No hemos podido identificar la ubicación exacta. Escribe el recinto o la dirección "
                    "en «Dirección o ubicación» y vuelve a buscar."), None, [], None
        return "No encontramos coincidencias. Prueba con otro nombre, una dirección o la ciudad.", None, [], None
    opciones = [{"label": ficha_ubicacion(lugar), "value": i}
                for i, lugar in enumerate(resultados)]
    opciones.append({"label": "Usar opciones avanzadas", "value": "manual"})
    return "Selecciona la ubicación correcta.", {
        "referencia": referencia_ubicacion(direccion, ciudad), "resultados": resultados,
        "url": url_formulario,
        "sin_video": url_formulario is None and editado is None,
    }, opciones, None


@app.callback(
    Output("ubicacion-seleccionada", "children"),
    Input("opciones-ubicacion", "value"),
    Input("ubicacion-encontrada", "data"),
    Input("direccion-busqueda", "value"),
    Input("direccion-ubicacion", "value"),
    Input("ciudad", "value"),
    Input("latitud", "value"),
    Input("longitud", "value"),
)
def mostrar_ubicacion_seleccionada(opcion, busqueda, nombre, direccion, ciudad, latitud, longitud):
    lugar = resultado_seleccionado(busqueda, opcion)
    if lugar and busqueda["referencia"] != referencia_ubicacion(direccion, ciudad):
        return "La dirección o ciudad cambió. Busca de nuevo y confirma la ubicación."
    if lugar:
        latitud, longitud = lugar["latitud"], lugar["longitud"]
    elif busqueda and opcion != "manual":
        return ""

    if not validar_coordenadas(latitud, longitud):
        return "Abre Opciones avanzadas para revisar la ubicación manual." if opcion == "manual" else ""

    figura = go.Figure(go.Scattermap(
        lat=[latitud], lon=[longitud], mode="markers", marker={"size": 13, "color": "#225a43"},
        hoverinfo="skip",
    ))
    figura.update_layout(map_center={"lat": latitud, "lon": longitud}, map_zoom=16,
                         map_style="carto-positron", height=190)
    return [
        html.Strong("Ubicación seleccionada"),
        html.Span(nombre.strip() if nombre and nombre.strip() else "Introduce el nombre del lugar."),
        ficha_ubicacion(lugar) if lugar else html.Span(direccion or "Ubicación manual o guardada"),
        html.Small("Ubicación aproximada. Comprueba el punto: la búsqueda no confirma el establecimiento.")
        if lugar and lugar.get("aproximada") else None,
        dcc.Graph(figure=ajustar_mapa(figura), config={"displayModeBar": False}),
    ]


@app.callback(
    Output("resultado-guardado", "data"),
    Output("actualizacion", "data"),
    Output("nuevo-lugar-guardado", "data"),
    Input("boton-confirmar", "n_clicks"),
    Input("boton-eliminar", "submit_n_clicks"),
    Input("boton-editar", "n_clicks"),
    Input("boton-nuevo", "n_clicks"),
    Input("abrir-editor", "n_clicks"),
    State("actualizacion", "data"),
    State("lugar-editado", "data"),
    State("selector-lugar", "data"),
    State("url-tiktok", "value"),
    State("url-formulario", "data"),
    State("video-extraido", "data"),
    State("direccion-busqueda", "value"),
    State("direccion-ubicacion", "value"),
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
    State("filtro-categoria", "value"),
    State("filtro-coleccion", "value"),
    State("filtro-estado", "value"),
    State("filtro-valoracion", "value"),
    prevent_initial_call=True,
    running=[(Output("boton-confirmar", "disabled"), True, False)],
)
def gestionar_lugar(n_guardar, n_eliminar, n_editar, n_nuevo, n_abrir, actualizacion, editado, seleccionado,
                    url, url_formulario, video, nombre, direccion, ciudad, busqueda, opcion, latitud, longitud,
                    categoria, coleccion, nueva_coleccion, estado, valoracion, comentarios,
                    filtro_categoria, filtro_coleccion, filtro_estado, filtro_valoracion):
    accion = ctx.triggered_id
    if accion in {"boton-editar", "boton-nuevo", "abrir-editor"}:
        return "", no_update, no_update
    try:
        if accion == "boton-eliminar":
            if seleccionado is None:
                return "Selecciona un lugar guardado para eliminarlo.", no_update, no_update
            eliminar_lugar(seleccionado)
            return "Lugar eliminado.", actualizacion + 1, no_update
        url = normalizar_url(url)
        if not url:
            return "Introduce un enlace a un vídeo de TikTok.", no_update, no_update
        if not coincide_url(url, url_formulario, video) or (busqueda and busqueda.get("url") != url_formulario):
            return "El enlace ha cambiado. Revisa los datos del nuevo lugar antes de guardar.", no_update, no_update
        if busqueda and opcion is None:
            return "Selecciona un resultado o elige «Usar opciones avanzadas».", no_update, no_update
        direccion = (direccion or "").strip()
        if isinstance(opcion, int):
            lugar = resultado_seleccionado(busqueda, opcion)
            if not lugar or busqueda["referencia"] != referencia_ubicacion(direccion, ciudad):
                return "La búsqueda ha cambiado. Vuelve a buscar la ubicación.", no_update, no_update
            latitud, longitud = lugar["latitud"], lugar["longitud"]
            if not direccion:
                direccion = ", ".join(dict.fromkeys(filter(None, (
                    lugar.get("direccion"), lugar.get("ciudad"), lugar.get("pais"),
                ))))
        elif editado is not None and opcion != "manual":
            anterior = next((lugar for lugar in consultar_lugares() if lugar["id"] == editado), None)
            if (anterior and clave_texto(direccion) != clave_texto(anterior["direccion"])
                    and (latitud, longitud) == (anterior["latitud"], anterior["longitud"])):
                return "La dirección cambió. Busca y confirma su ubicación o revisa Opciones avanzadas.", no_update, no_update
        if not validar_coordenadas(latitud, longitud):
            return "Selecciona una ubicación o revisa los valores en Opciones avanzadas.", no_update, no_update
        if video and url == video["original"]:
            url = video["canonica"]
        coleccion = (nueva_coleccion or "").strip() or coleccion
        guardar_lugar(nombre, latitud, longitud, url, categoria, coleccion, estado,
                      None if valoracion == 0 else valoracion, comentarios,
                      id_lugar=editado, direccion=direccion)
        if editado is not None:
            return "Lugar actualizado.", actualizacion + 1, no_update
        datos = {"categoria": categoria, "coleccion": clave_coleccion(coleccion),
                 "estado": estado, "valoracion": valoracion or None}
        coleccion_activa = clave_coleccion(filtro_coleccion) if filtro_coleccion is not None else None
        mensaje = "Lugar guardado correctamente."
        if not filtrar_lugares([datos], filtro_categoria, coleccion_activa, filtro_estado, filtro_valoracion):
            mensaje += " Los filtros activos lo ocultan."
        return mensaje, actualizacion + 1, actualizacion + 1
    except ValueError as error:
        return str(error), no_update, no_update
    except sqlite3.Error:
        return "No se pudo guardar el cambio en SQLite. Inténtalo de nuevo.", no_update, no_update


@app.callback(
    Output("mensaje-confirmacion", "children"),
    Input("resultado-guardado", "data"),
    Input("url-formulario", "data"),
    prevent_initial_call=True,
)
def mostrar_mensaje_guardado(mensaje, url_formulario):
    if "resultado-guardado.data" in ctx.triggered_prop_ids:
        return mensaje
    return "" if url_formulario else no_update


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
    Output("solicitud-seleccion", "data"),
    Input({"tipo": "ficha-lugar", "id": ALL}, "n_clicks"),
    Input("mapa-lugares", "clickData"),
    prevent_initial_call=True,
)
def solicitar_seleccion(n_fichas, click):
    disparador = ctx.triggered_id
    if isinstance(disparador, dict):
        pulsacion = next((entrada["value"] for entrada in ctx.inputs_list[0]
                          if entrada["id"] == disparador), None)
        if not pulsacion:
            return no_update
        id_lugar = disparador["id"]
    else:
        puntos = (click or {}).get("points") or []
        if not puntos or not puntos[0].get("customdata"):
            return no_update
        id_lugar = puntos[0]["customdata"][0]
    return {"id": id_lugar, "evento": time_ns()}


@app.callback(
    Output("mapa-lugares", "figure"),
    Output("lista-lugares", "children"),
    Output("selector-lugar", "data"),
    Output("filtro-coleccion", "options"),
    Output("coleccion", "options"),
    Output("mensaje-lista", "children"),
    Output("estado-mapa", "data"),
    Input("actualizacion", "data"),
    Input("filtro-categoria", "value"),
    Input("filtro-coleccion", "value"),
    Input("filtro-estado", "value"),
    Input("filtro-valoracion", "value"),
    Input("solicitud-seleccion", "data"),
    State("selector-lugar", "data"),
    State("estado-mapa", "data"),
)
def actualizar_mapa(actualizacion, categoria, coleccion, estado, valoracion, solicitud,
                    seleccionado, estado_mapa):
    cambios = set(ctx.triggered_prop_ids)
    estado_actual = [actualizacion, categoria, coleccion, estado, valoracion]
    if solicitud and "solicitud-seleccion.data" in cambios:
        seleccionado = solicitud["id"]
    try:
        colecciones = consultar_colecciones()
        lugares = consultar_lugares()
    except sqlite3.Error:
        return (no_update,) * 5 + ("No se pudo abrir la base de datos.", no_update)
    visibles = filtrar_lugares(lugares, categoria, coleccion, estado, valoracion)
    seleccion = seleccionado if any(lugar["id"] == seleccionado for lugar in visibles) else None
    lista = lista_lugares(visibles, seleccion)
    if cambios == {"solicitud-seleccion.data"} and estado_mapa == estado_actual:
        return no_update, lista, seleccion, no_update, no_update, no_update, no_update
    if not lugares:
        mensaje = "Todavía no hay lugares guardados."
    elif not visibles:
        mensaje = "Ningún lugar coincide con los filtros."
    else:
        mensaje = "1 lugar en el mapa" if len(visibles) == 1 else f"{len(visibles)} lugares en el mapa"
    return crear_mapa(visibles), lista, seleccion, colecciones, colecciones, mensaje, estado_actual


@app.callback(
    Output("detalle-lugar", "children"),
    Output("boton-editar", "disabled"),
    Output("control-eliminar", "disabled"),
    Input("selector-lugar", "data"),
    Input("actualizacion", "data"),
)
def mostrar_detalle(id_lugar, actualizacion):
    if id_lugar is None:
        return "", True, True
    try:
        lugar = next((lugar for lugar in consultar_lugares() if lugar["id"] == id_lugar), None)
    except sqlite3.Error:
        return "No se pudo consultar el lugar.", True, True
    if not lugar:
        return "", True, True
    destino = urlencode({"api": 1, "query": f"{lugar['latitud']},{lugar['longitud']}"})
    url = normalizar_url(lugar["url_tiktok"])
    return html.Div([
        html.H3(lugar["nombre"]),
        html.P(lugar["direccion"]) if lugar["direccion"] else None,
        html.P(lugar["comentarios"]) if lugar["comentarios"] else None,
        html.Div([
            html.A("Ver en TikTok ↗", href=url, target="_blank", rel="noopener noreferrer") if url else None,
            html.A("Google Maps ↗", href=f"https://www.google.com/maps/search/?{destino}",
                   target="_blank", rel="noopener noreferrer"),
        ], className="acciones enlaces"),
        html.A("Ir al formulario", href="#editor", className="atribucion"),
    ]), False, False



if __name__ == "__main__":
    app.run(debug=True)
