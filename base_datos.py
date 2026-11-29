import os
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from buscar_coordenadas import validar_coordenadas
from probar_tiktok import normalizar_url

RUTA_BD = Path(os.environ.get("MAPMYTOK_DB_PATH") or
               Path(__file__).resolve().parent / "mapmytok.db").expanduser()
CATEGORIAS = ("Restaurantes", "Cafeterías", "Naturaleza", "Cultura", "Ocio", "Tiendas")
ESTADOS = ("Pendiente", "Visitado")
CAMPOS = ("nombre", "latitud", "longitud", "url_tiktok", "categoria",
          "coleccion", "estado", "valoracion", "comentarios")


class VideoDuplicado(ValueError):
    pass


@contextmanager
def conectar():
    with closing(sqlite3.connect(RUTA_BD)) as conexion, conexion:
        conexion.row_factory = sqlite3.Row
        yield conexion


def crear_base_datos():
    RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    with conectar() as conexion:
        conexion.execute("""
        CREATE TABLE IF NOT EXISTS lugares (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            latitud REAL NOT NULL,
            longitud REAL NOT NULL,
            url_tiktok TEXT,
            categoria TEXT,
            coleccion TEXT,
            estado TEXT DEFAULT 'Pendiente',
            valoracion INTEGER,
            comentarios TEXT
        )
        """)


def consultar_lugares():
    with conectar() as conexion:
        return [dict(fila) for fila in conexion.execute("SELECT * FROM lugares ORDER BY id DESC")]


def clave_video(url):
    url = normalizar_url(url)
    video = re.search(r"/video/([0-9]+)$", url or "")
    return video[1] if video else url


def guardar_lugar(nombre, latitud, longitud, url_tiktok, categoria,
                  coleccion="", estado="Pendiente", valoracion=None, comentarios="", *, id_lugar=None):
    nombre = (nombre or "").strip()
    url = normalizar_url(url_tiktok)
    if not nombre or not url:
        raise ValueError("Introduce un nombre y una URL válida de un vídeo de TikTok.")
    if not validar_coordenadas(latitud, longitud):
        raise ValueError("Comprueba las coordenadas.")
    if categoria not in CATEGORIAS or estado not in ESTADOS:
        raise ValueError("Elige una categoría y un estado.")
    if valoracion is not None and valoracion not in range(1, 6):
        raise ValueError("La valoración debe estar entre 1 y 5.")

    datos = (nombre, latitud, longitud, url, categoria, (coleccion or "").strip(),
             estado, valoracion, (comentarios or "").strip())
    with conectar() as conexion:
        # Serializa la comprobación y escritura, incluso con dos instancias locales.
        conexion.execute("BEGIN IMMEDIATE")
        clave = clave_video(url)
        for fila in conexion.execute("SELECT id, url_tiktok FROM lugares"):
            if fila["id"] != id_lugar and clave_video(fila["url_tiktok"]) == clave:
                raise VideoDuplicado("Ya hay un lugar guardado con ese vídeo.")
        if id_lugar is None:
            columnas = ", ".join(CAMPOS)
            parametros = ", ".join("?" for _ in CAMPOS)
            return conexion.execute(
                f"INSERT INTO lugares ({columnas}) VALUES ({parametros})", datos
            ).lastrowid
        asignaciones = ", ".join(f"{campo} = ?" for campo in CAMPOS)
        cursor = conexion.execute(f"UPDATE lugares SET {asignaciones} WHERE id = ?", (*datos, id_lugar))
        if not cursor.rowcount:
            raise ValueError("El lugar ya no está disponible.")
        return id_lugar


def eliminar_lugar(id_lugar):
    with conectar() as conexion:
        if not conexion.execute("DELETE FROM lugares WHERE id = ?", (id_lugar,)).rowcount:
            raise ValueError("El lugar ya no está disponible.")


if __name__ == "__main__":
    crear_base_datos()
    print("Base de datos creada correctamente.")
