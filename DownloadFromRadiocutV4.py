import os
import requests
import base64
import json
from datetime import datetime, timedelta
import subprocess

# ------------------------------
# Configuración inicial
# ------------------------------
radio = input("Ingrese MEDIO de Radiocut: ").strip()
fecha = input("Ingrese Fecha (yyyy-mm-dd): ").strip()
hora_inicio = input("Ingrese hora de inicio (hh:mm): ").strip()
hora_fin = input("Ingrese hora de fin (hh:mm): ").strip()
duracion = None
if not hora_fin:
    duracion = input("Ingrese duracion (hh:mm:ss): ").strip()

urlchunks_base = "https://chunkserver-do.radiocut.site/server/gec/w3w"

# Carpeta temporal y de salida
temp_folder = os.path.join(os.getcwd(), "TMP")
os.makedirs(temp_folder, exist_ok=True)
timestamp_str = datetime.now().strftime("%Y%m%d%H%M%S")
output_folder = os.path.join(os.getcwd(), f"{timestamp_str}")
os.makedirs(output_folder, exist_ok=True)
lista_union = os.path.join(temp_folder, f"{timestamp_str}.txt")

# ------------------------------
# Funciones auxiliares
# ------------------------------

def a_unix(fecha_str, hora_str):
    dt = datetime.strptime(f"{fecha_str} {hora_str}", "%Y-%m-%d %H:%M")
    return int(dt.timestamp())

def codifica_base64(radio, unix_chunk):
    texto = f"rwYe4{radio}|{unix_chunk}GDp17"
    codificado = base64.b64encode(texto.encode()).decode()
    # La versión batch hacía algo raro con "="; lo dejamos normal
    return codificado

def descargar_lista_chunk(codigo64):
    url = f"{urlchunks_base}/{codigo64}/"
    resp = requests.get(url)
    if resp.status_code != 200:
        raise Exception(f"Error al descargar lista chunk: {resp.status_code}")
    return resp.json()

def descargar_archivo(url, ruta_destino):
    with requests.get(url, stream=True) as r:
        r.raise_for_status()
        with open(ruta_destino, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

# ------------------------------
# Cálculo de tiempos
# ------------------------------
unix_inicio = a_unix(fecha, hora_inicio)

if hora_fin:
    unix_final = a_unix(fecha, hora_fin)
else:
    h, m, s = map(int, duracion.split(":"))
    delta = timedelta(hours=h, minutes=m, seconds=s)
    unix_final = unix_inicio + int(delta.total_seconds())

unix_chunk = int(str(unix_inicio)[:-4])  # similar a batch

# ------------------------------
# Descargar chunks
# ------------------------------
termino = False
lista_archivos = []

while not termino:
    codigo64 = codifica_base64(radio, unix_chunk)
    try:
        lista_json = descargar_lista_chunk(codigo64)
    except Exception:
        break  # no hay más chunks
    # Buscar baseURL y nombres de archivos
    for chunk_info in lista_json.values():
        base_url = chunk_info["baseURL"].replace("http:", "https:")
        for filename in chunk_info["chunks"]:
            nombre = filename["filename"]
            inicio_chunk = int(nombre.split(".")[0])
            if inicio_chunk < unix_inicio:
                continue
            if inicio_chunk > unix_final:
                termino = True
                break
            # Descargar archivo
            ruta_local = os.path.join(temp_folder, nombre)
            if not os.path.exists(ruta_local):
                print(f"Descargando {nombre}...")
                descargar_archivo(f"{base_url}/{nombre}", ruta_local)
            lista_archivos.append(ruta_local)
    unix_chunk += 1

# ------------------------------
# Crear lista para ffmpeg
# ------------------------------
with open(lista_union, "w", encoding="utf-8") as f:
    for archivo in lista_archivos:
        f.write(f"file '{archivo}'\n")

# ------------------------------
# Unir con ffmpeg
# ------------------------------
nombre_salida = os.path.join(output_folder, f"{radio}_{fecha.replace('-', '')}_{hora_inicio.replace(':','')}.wmv")
cmd = [
    "ffmpeg",
    "-f", "concat",
    "-safe", "0",
    "-i", lista_union,
    "-c", "copy",
    nombre_salida
]
subprocess.run(cmd, check=True)
print(f"\nArchivo final generado: {nombre_salida}")
