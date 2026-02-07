import pandas as pd
import logging
import os
import json


def extraer_datos(ruta_config):
    """
    Extrae datos desde archivos CSV.
    """
    logging.info("Paso 1: Extracción - Leyendo archivos CSV...")
    datos = {}


    try:
        with open(ruta_config, "r") as f:
            configuracion = json.load(f)
    except Exception as e:
        logging.error(f"No se pudo cargar el archivo de configuración {ruta_config}: {e}")
        raise

    carpeta_datos = configuracion.get("data_folder", "")

    archivos = configuracion.get("files", {})

    for clave, nombre_archivo in archivos.items():

        raiz_proyecto = os.path.dirname(os.path.dirname(ruta_config))
        ruta_completa = os.path.join(raiz_proyecto, carpeta_datos, nombre_archivo)

        if os.path.exists(ruta_completa):
            try:
                datos[clave] = pd.read_csv(ruta_completa)
                logging.info(f"Cargado {clave} desde {ruta_completa}")
            except Exception as e:
                logging.error(f"Error al leer {ruta_completa}: {e}")
                raise
        else:
            logging.error(f"Archivo no encontrado: {ruta_completa}")
            raise FileNotFoundError(f"Archivo faltante: {ruta_completa}")

    return datos
