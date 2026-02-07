import pandas as pd
import logging
import json


def transformar_datos(data, ruta_config_transformacion):
    """
    Transforma los datos crudos para su carga en SQL Server.
    Aplica limpieza, normalización y validaciones de integridad.
    """

    logging.info("Paso 2: Transformación - Limpieza y validación de datos...")

    
    with open(ruta_config_transformacion, "r") as f:
        cfg = json.load(f)

    fuente_id = cfg["fuente"]["id"]

    clientes = data[cfg["datasets"]["customers"]]
    productos = data[cfg["datasets"]["products"]]
    facturas = data[cfg["datasets"]["orders"]]
    detalle_facturas = data[cfg["datasets"]["order_details"]]

  
   
    
    logging.info("Transformando productos...")

    productos_limpios = productos.rename(columns=cfg["products"]["rename"])
    productos_limpios["Categoria"] = productos_limpios["Categoria"].str.upper()
    productos_limpios["FuenteID"] = fuente_id

    productos_sql = productos_limpios[cfg["products"]["columns"]]

  
    logging.info("Transformando clientes...")

    clientes_limpios = clientes.rename(columns=cfg["customers"]["rename"])
    clientes_limpios["FechaRegistro"] = pd.Timestamp.now().date()
    clientes_limpios["FuenteID"] = fuente_id

    clientes_sql = clientes_limpios[cfg["customers"]["columns"]]


    logging.info("Transformando facturas...")

    facturas_limpias = facturas.rename(columns=cfg["orders"]["rename"])
    facturas_limpias["FechaFactura"] = pd.to_datetime(
        facturas_limpias["FechaFactura"]
    )

    detalle_enriquecido = detalle_facturas.merge(
        productos_sql[["ProductoID", "Precio"]],
        left_on=cfg["relations"]["order_product_fk"],
        right_on="ProductoID"
    )

    # Calcular total por línea primero para evitar advertencias de pandas y mejorar rendimiento
    detalle_enriquecido["TotalLinea"] = detalle_enriquecido["Quantity"] * detalle_enriquecido["Precio"]

    totales_factura = (
        detalle_enriquecido
        .groupby(cfg["relations"]["order_fk"])["TotalLinea"]
        .sum()
        .reset_index(name="Total")
    )

    facturas_sql = facturas_limpias.merge(
        totales_factura,
        left_on="FacturaID",
        right_on=cfg["relations"]["order_fk"],
        how="left"
    ).fillna(0)

    facturas_sql = facturas_sql[cfg["orders"]["columns"]]


    logging.info("Transformando detalle de ventas...")

    ventas_limpias = detalle_facturas.rename(columns=cfg["ventas"]["rename"])

    ventas_limpias = ventas_limpias.merge(
        productos_sql[["ProductoID", "Precio"]],
        on="ProductoID"
    ).rename(columns={"Precio": "PrecioUnitario"})

    ventas_sql = ventas_limpias[cfg["ventas"]["columns"]]


    logging.info("Ejecutando validaciones de integridad...")

    clientes_sql = clientes_sql.drop_duplicates(
        subset=cfg["keys"]["customer_pk"]
    )
    productos_sql = productos_sql.drop_duplicates(
        subset=cfg["keys"]["product_pk"]
    )
    facturas_sql = facturas_sql.drop_duplicates(
        subset=cfg["keys"]["order_pk"]
    )


    facturas_sql = facturas_sql[
        facturas_sql[cfg["keys"]["customer_fk"]]
        .isin(clientes_sql[cfg["keys"]["customer_pk"]])
    ]


    ventas_sql = ventas_sql[
        ventas_sql[cfg["keys"]["order_fk"]]
        .isin(facturas_sql[cfg["keys"]["order_pk"]])
    ]

    ventas_sql = ventas_sql[
        ventas_sql[cfg["keys"]["product_fk"]]
        .isin(productos_sql[cfg["keys"]["product_pk"]])
    ]

    return {
        "customers": clientes_sql,
        "products": productos_sql,
        "orders": facturas_sql,
        "ventas": ventas_sql
    }
