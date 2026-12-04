"""Genera y valida 18 meses de datos sintéticos de SolMart (Python 3.10+)."""

import argparse
import csv
from contextlib import closing
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
import random
import sqlite3


SUCURSALES = ("Alajuela", "Heredia", "San José")
INICIO_HISTORICO = date(2025, 6, 1)
FIN_HISTORICO = date(2026, 11, 30)
INICIO_PROMOCION = date(2026, 11, 14)
FIN_PROMOCION = date(2026, 11, 20)
# SKU, nombre, categoría, precio y costo unitarios en colones, demanda diaria base.
PRODUCTOS = (
    ("CAF", "Café", "Comestibles", 3600, 2500, 9),
    ("ARR", "Arroz", "Comestibles", 1800, 1250, 10),
    ("LEC", "Leche", "Comestibles", 1100, 780, 12),
    ("AIR", "Apple AirPods", "Electrónica", 99000, 70000, 2),
    ("USB", "Cargador USB-C", "Electrónica", 12500, 7500, 3),
    ("BAT", "Batería externa", "Electrónica", 21000, 13000, 3),
    ("PAN", "Pan cuadrado", "Comestibles", 1650, 1120, 11),
    ("FRI", "Frijoles negros", "Comestibles", 1450, 1040, 7),
    ("ATU", "Atún en agua", "Comestibles", 1290, 890, 6),
    ("MAN", "Manzana roja", "Frutas y verduras", 450, 290, 17),
    ("BAN", "Banano", "Frutas y verduras", 180, 110, 24),
    ("TOM", "Tomate", "Frutas y verduras", 385, 230, 16),
    ("AGU", "Agua embotellada 600 ml", "Bebidas", 650, 380, 17),
    ("JUG", "Jugo de naranja 1 L", "Bebidas", 1700, 1130, 9),
    ("GAS", "Gaseosa 1.5 L", "Bebidas", 1450, 970, 12),
    ("CHI", "Chips de plátano", "Snacks y dulces", 950, 570, 12),
    ("GAL", "Galletas de chocolate", "Snacks y dulces", 1250, 780, 10),
    ("CHO", "Chocolate oscuro", "Snacks y dulces", 2100, 1380, 5),
    ("DET", "Detergente líquido 1 L", "Limpieza del hogar", 4100, 2860, 4),
    ("LAV", "Lavaplatos líquido", "Limpieza del hogar", 1450, 950, 5),
    ("BOL", "Bolsas para basura", "Limpieza del hogar", 1750, 1120, 4),
    ("JAB", "Jabón corporal", "Cuidado personal", 970, 570, 6),
    ("PAS", "Pasta dental", "Cuidado personal", 2350, 1530, 5),
    ("CHM", "Champú 400 ml", "Cuidado personal", 4200, 2870, 3),
    ("PER", "Alimento para perro 1 kg", "Mascotas", 3200, 2300, 5),
    ("GAT", "Alimento húmedo para gato", "Mascotas", 950, 620, 6),
    ("ARE", "Arena para gato 4 kg", "Mascotas", 5400, 3860, 2),
    ("CAB", "Cable USB-C", "Electrónica", 6500, 3650, 4),
    ("MOU", "Mouse inalámbrico", "Electrónica", 13900, 8200, 2),
)
DESCUENTOS = {"AIR": 8, "USB": 20, "BAT": 15}
DEMANDA_SUCURSAL = {"Alajuela": 1.0, "Heredia": 0.85, "San José": 1.2}
# Proveedor ficticio y ajuste de demanda para sábado y domingo.
PERFIL_CATEGORIA = {
    "Comestibles": ("Abastos Central", 1.15),
    "Electrónica": ("TecnoDistribución", 1.25),
    "Frutas y verduras": ("Mercado Fresco", 1.25),
    "Bebidas": ("Bebidas del Valle", 1.35),
    "Snacks y dulces": ("Abastos Central", 1.30),
    "Limpieza del hogar": ("Suministros del Hogar", 1.12),
    "Cuidado personal": ("Distribuidora Bienestar", 1.08),
    "Mascotas": ("Abastos Mascotas", 1.05),
}
ESQUEMAS = {
    "ventas": ("ticket", "fecha", "sucursal", "sku", "unidades",
               "precio_unitario", "descuento_colones", "costo_unitario"),
    "inventario": ("fecha", "sucursal", "sku", "stock_apertura", "entradas",
                   "salidas", "stock_cierre"),
    "compras": ("orden", "sucursal", "sku", "proveedor", "fecha_pedido",
                "fecha_prometida", "fecha_recepcion", "unidades", "costo_unitario"),
}
NUMERICOS = {
    "unidades", "precio_unitario", "descuento_colones", "costo_unitario",
    "stock_apertura", "entradas", "salidas", "stock_cierre",
}


def dias_entre(inicio, fin):
    return (inicio + timedelta(days=i) for i in range((fin - inicio).days + 1))


def generar(carpeta, hasta=FIN_HISTORICO):
    datos = {nombre: [] for nombre in ESQUEMAS}
    for sucursal in SUCURSALES:
        for sku, _, categoria, precio, costo, base in PRODUCTOS:
            rng = random.Random(f"SolMart/42/{sucursal}/{sku}")
            proveedor, factor_fin_de_semana = PERFIL_CATEGORIA[categoria]
            fresco = categoria == "Frutas y verduras"
            demo = sucursal == "Alajuela" and sku in DESCUENTOS
            stock = base * (4 if fresco else 12)
            for fecha in dias_entre(INICIO_HISTORICO, hasta):
                dia = fecha.day
                noviembre_demo = fecha.year == 2026 and fecha.month == 11
                promo = demo and INICIO_PROMOCION <= fecha <= FIN_PROMOCION
                factor = factor_fin_de_semana if fecha.weekday() >= 5 else 1
                temporada = 1.18 if fecha.month == 12 else 1.0
                variacion = max(1, base // 5)
                demanda = max(0, round(base * factor * temporada * DEMANDA_SUCURSAL[sucursal])
                              + rng.randint(-variacion, variacion))
                if demo and noviembre_demo:
                    demanda = {"AIR": 5, "USB": 9, "BAT": 3}[sku] if promo else base
                apertura = stock
                intervalo = 3 if fresco else 7
                toca_recepcion = (fecha - INICIO_HISTORICO).days % intervalo == 0
                objetivo = round(base * (intervalo + 3) * DEMANDA_SUCURSAL[sucursal] * temporada)
                if demo and sku == "USB" and noviembre_demo:
                    # Los pedidos pactados para la demo conservan la continuidad del stock.
                    pedidos_demo = {1: 21, 7: 27, 13: 36, 21: 27, 28: 27}
                    toca_recepcion = dia in pedidos_demo
                    objetivo = pedidos_demo.get(dia, 0)
                if promo and sku == "AIR" and fecha == INICIO_PROMOCION:
                    toca_recepcion = True
                    objetivo = 40
                entrada = max(0, objetivo - apertura) if toca_recepcion else 0
                if entrada:
                    retraso = int(dia == 21 and categoria == "Electrónica")
                    datos["compras"].append((
                        sucursal, sku,
                        proveedor,
                        fecha - timedelta(days=4), fecha - timedelta(days=retraso),
                        fecha, entrada, costo,
                    ))
                salidas = min(demanda, apertura + entrada)
                stock = apertura + entrada - salidas
                for _ in range(salidas):
                    descuento = precio * DESCUENTOS.get(sku, 0) // 100 if promo else 0
                    datos["ventas"].append((
                        fecha, sucursal, sku, 1, precio,
                        descuento, costo,
                    ))
                datos["inventario"].append((
                    fecha, sucursal, sku, apertura, entrada, salidas, stock,
                ))
    for nombre, filas in datos.items():
        # Orden estable para conservar los identificadores al agregar nuevos días.
        if nombre == "ventas":
            filas = ((i, *fila) for i, fila in enumerate(sorted(filas), start=1))
        elif nombre == "compras":
            filas = ((i, *fila) for i, fila in enumerate(
                sorted(filas, key=lambda fila: (fila[5], fila[0], fila[1])), start=1
            ))
        temporal = carpeta / f"{nombre}.csv.tmp"
        with temporal.open("w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(ESQUEMAS[nombre])
            escritor.writerows(filas)
        temporal.replace(carpeta / f"{nombre}.csv")


def huella_fuentes(carpeta):
    return ":".join(sha256((carpeta / f"{nombre}.csv").read_bytes()).hexdigest()
                    for nombre in ESQUEMAS)


def cargar(carpeta, omitir_si_igual=False):
    claves = {"ventas": "ticket", "inventario": "fecha, sucursal, sku", "compras": "orden"}
    with closing(sqlite3.connect(carpeta / "solmart.sqlite", timeout=30)) as db, db:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS bitacora (
            fecha_utc TEXT DEFAULT CURRENT_TIMESTAMP, ventas INTEGER,
            inventario INTEGER, compras INTEGER, huella TEXT)""")
        columnas_bitacora = {fila[1] for fila in db.execute("PRAGMA table_info(bitacora)")}
        if "huella" not in columnas_bitacora:
            db.execute("ALTER TABLE bitacora ADD COLUMN huella TEXT")
        huella = huella_fuentes(carpeta)
        ultima = db.execute("SELECT huella FROM bitacora ORDER BY rowid DESC LIMIT 1").fetchone()
        if omitir_si_igual and ultima == (huella,):
            return None
        with (carpeta / "inventario.csv").open(encoding="utf-8-sig", newline="") as archivo:
            fechas = sorted({date.fromisoformat(fila["fecha"]) for fila in csv.DictReader(archivo)})
        if not fechas or fechas != list(dias_entre(fechas[0], fechas[-1])):
            raise ValueError("El inventario debe cubrir un rango continuo de fechas")
        db.execute("DROP VIEW IF EXISTS kpi_ventas_diarias")
        db.execute("DROP VIEW IF EXISTS kpi_inventario_diario")
        for nombre in ESQUEMAS:
            db.execute(f"DROP TABLE IF EXISTS {nombre}")
        for dimension in ("producto", "sucursal", "fecha"):
            db.execute(f"DROP TABLE IF EXISTS {dimension}")
        db.execute("CREATE TABLE producto (sku TEXT PRIMARY KEY, nombre TEXT, categoria TEXT)")
        db.execute("CREATE TABLE sucursal (nombre TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE fecha (dia TEXT PRIMARY KEY)")
        db.executemany("INSERT INTO producto VALUES (?, ?, ?)", (p[:3] for p in PRODUCTOS))
        db.executemany("INSERT INTO sucursal VALUES (?)", ((s,) for s in SUCURSALES))
        db.executemany("INSERT INTO fecha VALUES (?)", ((fecha.isoformat(),) for fecha in fechas))
        cantidades = []
        for nombre, columnas in ESQUEMAS.items():
            definiciones = [
                f"{col} {'INTEGER' if col in NUMERICOS | {'ticket', 'orden'} else 'TEXT'} NOT NULL"
                for col in columnas
            ]
            definiciones.extend((
                f"PRIMARY KEY ({claves[nombre]})",
                "FOREIGN KEY (sucursal) REFERENCES sucursal(nombre)",
                "FOREIGN KEY (sku) REFERENCES producto(sku)",
            ))
            if "fecha" in columnas:
                definiciones.append("FOREIGN KEY (fecha) REFERENCES fecha(dia)")
            db.execute(f"CREATE TABLE {nombre} ({', '.join(definiciones)}) STRICT")
            with (carpeta / f"{nombre}.csv").open(encoding="utf-8-sig", newline="") as archivo:
                lector = csv.reader(archivo)
                if tuple(next(lector)) != columnas:
                    raise ValueError(f"Columnas inesperadas en {nombre}.csv")
                marcadores = ", ".join("?" for _ in columnas)
                cursor = db.executemany(f"INSERT INTO {nombre} VALUES ({marcadores})", lector)
                cantidades.append(cursor.rowcount)
        db.execute("""CREATE VIEW kpi_ventas_diarias AS
            SELECT fecha, sucursal, sku, SUM(unidades) AS unidades,
                   SUM(unidades * precio_unitario - descuento_colones) AS ventas_netas,
                   SUM(unidades * (precio_unitario - costo_unitario) - descuento_colones)
                       AS margen_bruto
            FROM ventas GROUP BY fecha, sucursal, sku""")
        db.execute("""CREATE VIEW kpi_inventario_diario AS
            SELECT fecha, sucursal, sku, stock_cierre, (stock_cierre = 0) AS sin_stock
            FROM inventario""")
        validar(db, len(fechas))
        if huella_fuentes(carpeta) != huella:
            raise ValueError("Los archivos de origen cambiaron durante la carga")
        db.execute("INSERT INTO bitacora (ventas, inventario, compras, huella) VALUES (?, ?, ?, ?)",
                   (*cantidades, huella))
        print(f"Filas cargadas (ventas, inventario, compras): {cantidades}")
        return cantidades


def validar(db, cantidad_dias):
    errores = db.execute("""
        SELECT COUNT(*) FROM (
            SELECT i.*,
                   LAG(stock_cierre) OVER (PARTITION BY sucursal, sku ORDER BY fecha) AS previo
            FROM inventario AS i
        ) AS i
        LEFT JOIN kpi_ventas_diarias AS v USING (fecha, sucursal, sku)
        LEFT JOIN (
            SELECT fecha_recepcion AS fecha, sucursal, sku, SUM(unidades) AS recibidas
            FROM compras GROUP BY fecha_recepcion, sucursal, sku
        ) AS c USING (fecha, sucursal, sku)
        WHERE stock_cierre < 0 OR stock_cierre <> stock_apertura + entradas - salidas
           OR (previo IS NOT NULL AND previo <> stock_apertura)
           OR salidas <> COALESCE(v.unidades, 0) OR entradas <> COALESCE(c.recibidas, 0)
    """).fetchone()[0]
    total = db.execute("SELECT COUNT(*) FROM inventario").fetchone()[0]
    if errores or total != cantidad_dias * len(SUCURSALES) * len(PRODUCTOS):
        raise ValueError("El inventario no concilia con ventas, compras y cobertura esperada")
    for sku, esperado in {
        "AIR": ((14, 1386000, 406000, 0), (35, 3187800, 737800, 0)),
        "USB": ((21, 262500, 105000, 0), (33, 330000, 82500, 4)),
        "BAT": ((21, 441000, 168000, 0), (21, 374850, 101850, 0)),
    }.items():
        for (inicio, fin), control in zip((("07", "13"), ("14", "20")), esperado):
            resultado = db.execute("""
                SELECT SUM(v.unidades), SUM(v.ventas_netas), SUM(v.margen_bruto), SUM(i.sin_stock)
                FROM kpi_inventario_diario AS i
                LEFT JOIN kpi_ventas_diarias AS v USING (fecha, sucursal, sku)
                WHERE i.sucursal = 'Alajuela' AND i.sku = ? AND i.fecha BETWEEN ? AND ?
            """, (sku, f"2026-11-{inicio}", f"2026-11-{fin}")).fetchone()
            if resultado != control:
                raise ValueError(f"Control de promoción {sku}, días {inicio}-{fin}: {resultado}")
            print(sku, f"{inicio}-{fin}", resultado)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=Path("datos_solmart"))
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--solo-cargar", action="store_true", help="Reprocesa los CSV existentes")
    modo.add_argument("--solo-generar", action="store_true", help="Genera CSV sin modificar SQLite")
    parser.add_argument("--hasta", type=date.fromisoformat, default=FIN_HISTORICO,
                        help="Último día de datos sintéticos en formato AAAA-MM-DD")
    args = parser.parse_args()
    if args.hasta < FIN_HISTORICO:
        parser.error(f"--hasta debe ser {FIN_HISTORICO} o posterior")
    if args.solo_cargar and args.hasta != FIN_HISTORICO:
        parser.error("--hasta se usa cuando se generan los CSV")
    args.salida.mkdir(parents=True, exist_ok=True)
    if not args.solo_cargar:
        generar(args.salida, args.hasta)
    if not args.solo_generar:
        cargar(args.salida)
