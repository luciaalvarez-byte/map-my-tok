from dash import dcc, html

from base_datos import CATEGORIAS, ESTADOS

COLORES = dict(zip(CATEGORIAS, ("#b54738", "#946126", "#2a7753", "#7354aa", "#21678e", "#a23c73")))
ETIQUETAS_LISTA = {
    "search": "Buscar",
    "clear_search": "Limpiar búsqueda",
    "clear_selection": "Quitar selección",
    "no_options_found": "No hay opciones",
}
CONTROLES_MAPA = {
    "displaylogo": False,
    "locale": "es",
    "locales": {"es": {"dictionary": {
        "Download plot as a PNG": "Descargar mapa en PNG",
        "Pan": "Mover mapa",
        "Zoom in": "Acercar",
        "Zoom out": "Alejar",
        "Reset view": "Restablecer vista",
        "Box Select": "Selección rectangular",
        "Lasso Select": "Selección libre",
    }}},
}


def opciones_valoracion():
    return [{"label": f"{n} {'estrella' if n == 1 else 'estrellas'}", "value": n}
            for n in range(1, 6)]


def valoracion_estrellas():
    opciones = [
        {"label": html.Span([
            html.Span(className="estrella", **{"aria-hidden": "true"}),
            html.Span(opcion["label"], className="solo-lectura"),
        ]), "value": opcion["value"]}
        for opcion in opciones_valoracion()
    ]
    opciones.append({"label": "Sin valoración", "value": 0})
    return html.Div([
        html.Span("Valoración", id="etiqueta-valoracion", className="etiqueta-campo"),
        dcc.RadioItems(opciones, 0, id="valoracion", className="estrellas"),
    ], className="campo", role="group", **{"aria-labelledby": "etiqueta-valoracion"})


def campo(etiqueta, componente):
    if isinstance(componente, dcc.Dropdown):
        componente.labels = ETIQUETAS_LISTA
    return html.Div([html.Label(etiqueta, htmlFor=componente.id), componente], className="campo")


def ficha(lugar):
    categoria = lugar["categoria"] or "Sin categoría"
    estado = lugar["estado"] or "Pendiente"
    valoracion = lugar["valoracion"]
    return html.Span([
        html.Span(categoria, className="ficha-categoria",
                  style={"color": COLORES.get(categoria, "#475550")}),
        html.Span(lugar["nombre"], className="ficha-nombre"),
        html.Span(lugar["coleccion"], className="ficha-coleccion") if lugar["coleccion"] else None,
        html.Span([
            html.Span(estado, className="estado visitado" if estado == "Visitado" else "estado"),
            html.Span(f"★ {valoracion}/5" if valoracion else "Sin valoración", className="nota"),
        ], className="ficha-meta"),
    ], className="ficha-contenido")


def lista_lugares(lugares=(), seleccionado=None):
    return [
        html.Button(
            ficha(lugar), id={"tipo": "ficha-lugar", "id": lugar["id"]}, n_clicks=0,
            **{"aria-pressed": "true" if lugar["id"] == seleccionado else "false"},
        )
        for lugar in lugares
    ]


def panel_filtros():
    return html.Section([
        html.Div([
            html.H2("Filtros"),
            html.Button("Limpiar filtros", id="boton-limpiar-filtros", className="boton-texto"),
        ], className="fila-titulo"),
        html.Div([
            campo("Categoría", dcc.Dropdown(CATEGORIAS, id="filtro-categoria", placeholder="Todas")),
            campo("Colección", dcc.Dropdown(id="filtro-coleccion", placeholder="Todas")),
            campo("Estado", dcc.Dropdown(ESTADOS, id="filtro-estado", placeholder="Todos")),
            campo("Valoración", dcc.Dropdown(opciones_valoracion(), id="filtro-valoracion", placeholder="Todas")),
        ], className="cuadricula-filtros"),
    ], className="panel filtros")


def ficha_ubicacion(lugar):
    localidad = ", ".join(dict.fromkeys(filter(None, (lugar.get("ciudad"), lugar.get("pais")))))
    return html.Span([
        html.Span(className="icono-ubicacion", **{"aria-hidden": "true"}),
        html.Span([
            html.Strong(lugar["nombre"]),
            html.Span(lugar["direccion"]) if lugar.get("direccion") else None,
            html.Span(localidad) if localidad else None,
        ], className="datos-ubicacion"),
    ], className="ficha-ubicacion")


def formulario():
    return html.Section([
        html.H2(id="titulo-formulario", children="Añadir un lugar"),
        html.Div([
            html.Fieldset([
                html.Legend("Vídeo de TikTok"),
                campo("URL del vídeo", dcc.Input(id="url-tiktok", type="url", placeholder="https://www.tiktok.com/…")),
                html.Button("Leer descripción", id="boton-anadir"),
                html.Div(id="mensaje-url", role="status", className="aviso"),
            ]),
            html.Fieldset([
                html.Legend("Ubicación"),
                html.Div([
                    campo("Nombre del lugar",
                          dcc.Input(id="direccion-busqueda", type="text",
                                    placeholder="Ej. Brunch Electronik")),
                    campo("Dirección o ubicación",
                          dcc.Input(id="direccion-ubicacion", type="search",
                                    placeholder="Calle, número o recinto")),
                    campo("Ciudad", dcc.Input(id="ciudad", type="text", placeholder="Ej. Madrid")),
                    html.Button("Buscar ubicación", id="boton-buscar"),
                ], className="buscador-ubicacion"),
                html.Div(id="resultado-busqueda", role="status", className="aviso"),
                dcc.RadioItems(id="opciones-ubicacion", className="opciones-ubicacion",
                               labelClassName="opcion-ubicacion"),
                html.Div(id="ubicacion-seleccionada", role="status", className="ubicacion-seleccionada"),
                html.Details([
                    html.Summary("Opciones avanzadas"),
                    html.P("Introduce las coordenadas si no encuentras el lugar. Si hay resultados, "
                           "selecciona «Usar opciones avanzadas» para utilizar estos valores."),
                    html.Div([
                        campo("Latitud", dcc.Input(id="latitud", type="number", min=-90, max=90, step="any")),
                        campo("Longitud", dcc.Input(id="longitud", type="number", min=-180, max=180, step="any")),
                    ], className="campos-dobles"),
                ]),
                html.A("Datos de ubicación © OpenStreetMap",
                       href="https://www.openstreetmap.org/copyright", className="atribucion"),
            ]),
            html.Fieldset([
                html.Legend("Datos del lugar"),
                campo("Categoría", dcc.Dropdown(CATEGORIAS, id="categoria", placeholder="Elige una categoría")),
                campo("Colección", dcc.Dropdown(id="coleccion", placeholder="Sin colección")),
                campo("O crea una colección al guardar",
                      dcc.Input(id="nueva-coleccion", type="text", placeholder="Ej. Viaje a Londres")),
                campo("Estado", dcc.Dropdown(ESTADOS, "Pendiente", id="estado", clearable=False)),
                valoracion_estrellas(),
                campo("Comentarios", dcc.Textarea(id="comentarios", placeholder="¿Qué quieres recordar de este lugar?")),
            ]),
        ], className="pasos"),
        html.Div([
            html.Button("Confirmar ubicación y guardar", id="boton-confirmar", className="boton-primario"),
            html.Button("Nuevo lugar", id="boton-nuevo"),
            html.Div(id="mensaje-confirmacion", role="status", className="aviso"),
        ], className="acciones pie-formulario"),
    ], id="editor", className="panel editor")


def crear_interfaz(mapa):
    return html.Div([
        html.Header(html.Div([
            html.A([html.Span("↗", className="marca-icono", **{"aria-hidden": "true"}), "MapMyTok"],
                   href="#inicio", className="marca"),
            html.A("＋ Añadir lugar", id="abrir-editor", href="#editor", className="boton boton-cabecera"),
        ], className="contenedor barra"), className="cabecera"),
        html.Main([
            html.Div([
                html.H1("Tus lugares, en el mapa"),
                html.P("Guarda los sitios que descubres en TikTok y organiza tu próxima visita."),
            ], className="introduccion"),
            panel_filtros(),
            html.Div([
                html.Section([
                    html.Div([
                        html.H2("Mapa de lugares"),
                        html.P(id="mensaje-lista", role="status", className="contador"),
                    ], className="fila-titulo titulo-mapa"),
                    dcc.Graph(id="mapa-lugares", figure=mapa, config=CONTROLES_MAPA),
                    html.Ul([
                        html.Li([html.Span(style={"backgroundColor": color}), categoria])
                        for categoria, color in COLORES.items()
                    ], className="leyenda", **{"aria-label": "Colores de las categorías"}),
                ], className="panel panel-mapa"),
                html.Aside([
                    html.Div([
                        html.H2("Lugares guardados"),
                        html.Button("Mostrar todos", id="boton-mostrar-todos", className="boton-texto"),
                    ], className="fila-titulo"),
                    html.Div(id="lista-lugares", className="fichas"),
                    html.Div(id="detalle-lugar", className="detalle", **{"aria-live": "polite"}),
                    html.Div([
                        html.Button("Cargar para editar", id="boton-editar", disabled=True),
                        dcc.ConfirmDialogProvider(
                            html.Button("Eliminar", id="control-eliminar", className="boton-peligro", disabled=True),
                            id="boton-eliminar", message="¿Quieres eliminar el lugar seleccionado?",
                        ),
                    ], className="acciones acciones-lista"),
                ], className="panel panel-lugares"),
            ], className="zona-mapa"),
            formulario(),
            html.P("MapMyTok puede sugerir una categoría a partir de la descripción del TikTok. "
                   "Puedes cambiarla antes de guardar.", className="aviso-clasificacion"),
        ], id="inicio", className="contenedor principal"),
        *[dcc.Store(id=identificador) for identificador in
          ("lugar-editado", "video-extraido", "ubicacion-encontrada", "nuevo-lugar-guardado",
           "url-formulario", "resultado-guardado", "selector-lugar", "solicitud-seleccion", "estado-mapa")],
        dcc.Store(id="actualizacion", data=0),
    ])
