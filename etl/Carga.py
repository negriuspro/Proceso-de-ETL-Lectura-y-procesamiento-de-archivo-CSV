from sqlalchemy import create_engine, text
import logging
import json


def cargar_datos(conjuntos_datos, ruta_config_bd, ruta_config_tablas):
    """
    Carga los datos transformados en la base de datos.
    """

    logging.info("Paso 3: Carga - Leyendo archivos de configuración...")

    try:
       
        with open(ruta_config_bd, "r") as f:
            config_bd = json.load(f)

        with open(ruta_config_tablas, "r") as f:
            config_tablas = json.load(f)

     
        cadena_conexion = (
            f"mssql+pyodbc://@{config_bd['server']}/"
            f"{config_bd['database']}?"
            f"driver={config_bd['driver'].replace(' ', '+')}"
        )

        logging.info(
            f"Conectando a {config_bd['server']} / {config_bd['database']}..."
        )

        engine = create_engine(cadena_conexion)

        
        with engine.connect() as conn:
            logging.info("Limpiando datos existentes (orden dinámico)...")

            for tabla in config_tablas["cleanup_order"]:
                logging.info(f"Eliminando datos de {tabla}...")
                conn.execute(text(f"DELETE FROM {tabla}"))

        
            if "metadata" in config_tablas:
                meta = config_tablas["metadata"]

                logging.info("Verificando tabla de metadatos...")

                resultado = conn.execute(
                    text(
                        "SELECT COUNT(*) FROM information_schema.tables "
                        "WHERE table_name = :table"
                    ),
                    {"table": meta["table"]}
                )

                if resultado.scalar() > 0:
                    cantidad = conn.execute(
                        text(
                            f"SELECT COUNT(*) FROM {meta['table']} "
                            f"WHERE {meta['pk']} = :pk_value"
                        ),
                        {"pk_value": meta["pk_value"]}
                    ).scalar()

                    if cantidad == 0:
                        logging.info("Inicializando registro de metadatos...")
                        conn.execute(text(f"SET IDENTITY_INSERT {meta['table']} ON"))
                        conn.execute(
                            text(
                                f"INSERT INTO {meta['table']} "
                                f"({meta['pk']}, {meta['name_col']}, {meta['type_col']}) "
                                f"VALUES (:pk, :name, :type)"
                            ),
                            {
                                "pk": meta["pk_value"],
                                "name": meta["name_value"],
                                "type": meta["type_value"]
                            }
                        )
                        conn.execute(text(f"SET IDENTITY_INSERT {meta['table']} OFF"))

            conn.commit()


        for clave, df in conjuntos_datos.items():
            if clave not in config_tablas["loads"]:
                logging.warning(
                    f"El conjunto de datos '{clave}' no está asociado a ninguna tabla. Se omite."
                )
                continue

            nombre_tabla = config_tablas["loads"][clave]
            logging.info(f"Insertando {len(df)} registros en {nombre_tabla}...")
            df.to_sql(nombre_tabla, engine, if_exists="append", index=False)

        logging.info("Carga de datos completada correctamente.")

    except Exception as e:
        logging.error("ERROR CRÍTICO durante la carga en la base de datos.")
        logging.error(f"Detalles: {e}")
        raise
