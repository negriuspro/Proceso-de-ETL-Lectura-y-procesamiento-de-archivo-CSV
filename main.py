import logging
import sys
import os
import json
from sqlalchemy import create_engine, text


sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from etl.Extraccion import extraer_datos
from etl.Transformacion import transformar_datos
from etl.Carga import cargar_datos

# Configure logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("etl_process.log")
    ]
)


def asegurar_fuente_datos(db_config_path):
    """Asegura que exista la FuenteID=1 en FuentesDatos para evitar error de FK"""
    try:
        with open(db_config_path, "r") as f:
            config = json.load(f)
            
        conn_str = (
            f"mssql+pyodbc://@{config['server']}/"
            f"{config['database']}?"
            f"driver={config['driver'].replace(' ', '+')}"
        )
        engine = create_engine(conn_str)
        
        with engine.connect() as conn:
            # Verificar si existe FuenteID = 1
            result = conn.execute(text("SELECT COUNT(*) FROM FuentesDatos WHERE FuenteID = 1")).scalar()
            
            if result == 0:
                logging.info("Creando fuente de datos ID=1 para evitar error de FK...")
                # Insertar (ajusta el nombre de columnas según tu tabla real, asumo FuenteID y Nombre)
                # Si falla por nombres de columna, el usuario verá el error específico
                conn.execute(text("SET IDENTITY_INSERT FuentesDatos ON"))
                conn.execute(text("INSERT INTO FuentesDatos (FuenteID, NombreFuente) VALUES (1, 'Sistema Legacy')"))
                conn.execute(text("SET IDENTITY_INSERT FuentesDatos OFF"))
                conn.commit()
            else:
                logging.info("FuenteID 1 ya existe. Continuando...")
                
    except Exception as e:
        logging.warning(f"No se pudo asegurar la fuente de datos (puede que ya exista o columna incorrecta): {e}")

def run_etl():
    """
    Orchestrates the ETL process using modular components.
    """
    # Configurations
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    FILES_CONFIG = os.path.join(BASE_DIR, 'config', 'files_config.json')
    DB_CONFIG = os.path.join(BASE_DIR, 'config', 'db_config.json')
    TRANSFORM_CONFIG = os.path.join(BASE_DIR, 'config', 'transform_config.json')
    TABLES_CONFIG = os.path.join(BASE_DIR, 'config', 'tables_config.json')

    logging.info("=== INICIANDO PROCESO ETL ===")
    
    # Pre-check para FK
    asegurar_fuente_datos(DB_CONFIG)
    
    try:
        # Extract
        raw_data = extraer_datos(FILES_CONFIG)
        
        # Transform
        transformed_data = transformar_datos(raw_data, TRANSFORM_CONFIG)
        
        # Load
        cargar_datos(transformed_data, DB_CONFIG, TABLES_CONFIG)
        
        logging.info("=== PROCESO ETL COMPLETADO EXITOSAMENTE ===")
        
    except Exception as e:
        logging.error("=== PROCESO ETL FALLIDO ===")
        logging.error(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_etl()
