import json
import re
import subprocess
import sys
from urllib.parse import urlsplit

DOMINIOS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com",
            "vm.tiktok.com", "vt.tiktok.com"}


def normalizar_url(url):
    try:
        enlace = urlsplit((url or "").strip())
        if (enlace.scheme not in {"http", "https"} or enlace.hostname not in DOMINIOS
                or enlace.username or enlace.password or enlace.port is not None):
            return None
    except ValueError:
        return None

    ruta = enlace.path.rstrip("/")
    if video := re.fullmatch(r"/(@[\w.-]+)/video/([0-9]+)", ruta):
        return f"https://www.tiktok.com/{video[1]}/video/{video[2]}"
    if enlace.hostname in {"vm.tiktok.com", "vt.tiktok.com"} and re.fullmatch(r"/[A-Za-z0-9]+", ruta):
        return f"https://{enlace.hostname}{ruta}/"
    if re.fullmatch(r"/t/[A-Za-z0-9]+", ruta):
        return f"https://www.tiktok.com{ruta}/"
    return None


def extraer_metadatos(url):
    url = normalizar_url(url)
    if not url:
        return None, None
    try:
        resultado = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--ignore-config", "--skip-download",
             "--no-playlist", "--dump-single-json", "--", url],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=True, timeout=20
        )
        datos = json.loads(resultado.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None, url
    return datos.get("description"), normalizar_url(datos.get("webpage_url")) or url


def obtener_descripcion(url):
    descripcion, _ = extraer_metadatos(url)
    return descripcion


# Probar la función con un vídeo real
if __name__ == "__main__":
    url = "https://www.tiktok.com/@marcia_ur/video/7643657957426597142"

    descripcion = obtener_descripcion(url)

    if descripcion:
        print(descripcion)
    else:
        print("No se ha podido obtener la descripción.")
