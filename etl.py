# Ubicación: c:\Users\je416\OneDrive\Desktop\ETL_Ventas\etl.py
import pandas as pd
from sqlalchemy import create_engine, text
import logging

# Configuración de logs
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def extract():
    logging.info("Extrayendo datos de CSV...")
    customers = pd.read_csv("Data/customers.csv")
    products = pd.read_csv("Data/products.csv")
    orders = pd.read_csv("Data/orders.csv")
    order_details = pd.read_csv("Data/order_details.csv")
    return customers, products, orders, order_details

def transform(customers, products, orders, order_details):
    logging.info("Transformando datos según esquema SQL...")
    
    # 1. Preparar PRODUCTOS
    products_clean = products.rename(columns={
        'ProductID': 'ProductoID',
        'ProductName': 'Nombre',
        'Category': 'Categoria',
        'Price': 'Precio'
    })
    products_clean['Categoria'] = products_clean['Categoria'].str.upper()
    products_clean['FuenteID'] = 1
    products_sql = products_clean[['ProductoID', 'Nombre', 'Categoria', 'Precio', 'FuenteID']]

    # 2. Preparar CLIENTES
    customers['Nombre'] = (customers['FirstName'] + ' ' + customers['LastName']).str.title()
    customers_sql = customers.rename(columns={'CustomerID': 'ClienteID', 'Email': 'Email'})
    customers_sql['FechaRegistro'] = pd.Timestamp.now().date()
    customers_sql['FuenteID'] = 1
    customers_sql = customers_sql[['ClienteID', 'Nombre', 'Email', 'FechaRegistro', 'FuenteID']]

    # 3. Preparar FACTURAS (Orders)
    orders_sql = orders.rename(columns={
        'OrderID': 'FacturaID',
        'CustomerID': 'ClienteID',
        'OrderDate': 'FechaFactura'
    })
    orders_sql['FechaFactura'] = pd.to_datetime(orders_sql['FechaFactura'])
    
    # Calcular el Total usando los precios maestros de productos
    # Unimos order_details (original) con products_sql (ya renombrado)
    details_rich = order_details.merge(products_sql[['ProductoID', 'Precio']], left_on='ProductID', right_on='ProductoID')
    order_totals = details_rich.groupby('OrderID').apply(
        lambda x: (x['Quantity'] * x['Precio']).sum(), include_groups=False
    ).reset_index(name='Total')
    
    orders_sql = orders_sql.merge(order_totals, left_on='FacturaID', right_on='OrderID', how='left').fillna(0)
    orders_sql = orders_sql[['FacturaID', 'ClienteID', 'FechaFactura', 'Total']]

    # 4. Preparar VENTAS (OrderDetails)
    ventas_sql = order_details.rename(columns={
        'OrderID': 'FacturaID',
        'ProductID': 'ProductoID',
        'Quantity': 'Cantidad'
    })
    # Obtenemos el PrecioUnitario real (Precio de la tabla Productos)
    ventas_sql = ventas_sql.merge(products_sql[['ProductoID', 'Precio']], on='ProductoID')
    ventas_sql = ventas_sql.rename(columns={'Precio': 'PrecioUnitario'})
    
    # El SubTotal es calculado por SQL Server (PERSISTED)
    ventas_sql = ventas_sql[['FacturaID', 'ProductoID', 'Cantidad', 'PrecioUnitario']]

    # --- VALIDACIONES DE INTEGRIDAD ---
    # Eliminar duplicados si los hay
    customers_sql.drop_duplicates(subset='ClienteID', inplace=True)
    products_sql.drop_duplicates(subset='ProductoID', inplace=True)
    orders_sql.drop_duplicates(subset='FacturaID', inplace=True)

    # Solo registros con padres existentes
    orders_sql = orders_sql[orders_sql['ClienteID'].isin(customers_sql['ClienteID'])]
    ventas_sql = ventas_sql[ventas_sql['FacturaID'].isin(orders_sql['FacturaID'])]
    ventas_sql = ventas_sql[ventas_sql['ProductoID'].isin(products_sql['ProductoID'])]

    return customers_sql, products_sql, orders_sql, ventas_sql

def load(customers, products, orders, ventas):
    logging.info("Cargando datos en SQL Server Express...")
    try:
        # Cadena de conexión (Asegúrese de que el servidor acepte conexiones locales)
        engine = create_engine("mssql+pyodbc://@ANGEL\SQLEXPRESS01/VentasAnaliticas?driver=ODBC+Driver+17+for+SQL+Server")
        
        with engine.connect() as conn:
            # 1. Asegurar FuenteID inicial (Manejo de Identity manual para asegurar ID 1)
            count = conn.execute(text("SELECT COUNT(*) FROM FuentesDatos WHERE FuenteID = 1")).scalar()
            if count == 0:
                logging.info("Insertando fuente de datos inicial...")
                conn.execute(text("SET IDENTITY_INSERT FuentesDatos ON"))
                conn.execute(text("INSERT INTO FuentesDatos (FuenteID, NombreFuente, TipoFuente) VALUES (1, 'Archivos CSV', 'CSV')"))
                conn.execute(text("SET IDENTITY_INSERT FuentesDatos OFF"))
                conn.commit()

        # 2. Carga coordinada (Evitando errores de FK cargando en orden)
        logging.info(f"Cargando {len(customers)} clientes...")
        customers.to_sql("Clientes", engine, if_exists="append", index=False)
        
        logging.info(f"Cargando {len(products)} productos...")
        products.to_sql("Productos", engine, if_exists="append", index=False)
        
        logging.info(f"Cargando {len(orders)} facturas...")
        orders.to_sql("Facturas", engine, if_exists="append", index=False)
        
        logging.info(f"Cargando {len(ventas)} registros de ventas...")
        ventas.to_sql("Ventas", engine, if_exists="append", index=False)

    except Exception as e:
        logging.error("Error detectado durante la carga:")
        logging.error(str(e))
        raise

if __name__ == "__main__":
    try:
        c, p, o, od = extract()
        c, p, o, v = transform(c, p, o, od)
        load(c, p, o, v)
        logging.info("¡PROCESO ETL FINALIZADO CON ÉXITO!")
    except Exception as e:
        # El log detallado ya se hace dentro de las funciones
        pass