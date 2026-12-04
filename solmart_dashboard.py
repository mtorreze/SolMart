"""Dashboards de gerencia y operaciones para el histórico de SolMart."""

from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import sqlite3

import altair as alt
import pandas as pd
import streamlit as st


BASE = Path(__file__).resolve().parent / "datos_solmart" / "solmart.sqlite"
PROMOCION = date(2026, 11, 14), date(2026, 11, 20)


def cargar_datos():
    with closing(sqlite3.connect(BASE.as_uri() + "?mode=ro", uri=True)) as db:
        # Una transacción de lectura conserva la misma versión para ambas vistas.
        db.execute("BEGIN")
        carga = db.execute("SELECT rowid, fecha_utc FROM bitacora ORDER BY rowid DESC LIMIT 1").fetchone()
        cache = st.session_state.get("datos_solmart")
        if cache is not None and cache[0] == carga:
            return cache[1:]
        ventas = pd.read_sql_query("""
            SELECT v.*, p.nombre AS producto, p.categoria
            FROM kpi_ventas_diarias AS v JOIN producto AS p USING (sku)
        """, db, parse_dates=["fecha"])
        inventario = pd.read_sql_query("""
            SELECT i.*, p.nombre AS producto, p.categoria
            FROM kpi_inventario_diario AS i JOIN producto AS p USING (sku)
            ORDER BY i.sucursal, i.sku, i.fecha
        """, db, parse_dates=["fecha"])
    sin_stock = inventario["sin_stock"].astype(bool)
    grupo = inventario.groupby(["sucursal", "sku"], sort=False).ngroup()
    racha = (~sin_stock).groupby(grupo).cumsum()
    inventario["dias_sin_stock"] = sin_stock.groupby([grupo, racha]).cumsum()
    resultado = ventas, inventario, carga[1] if carga else None
    st.session_state["datos_solmart"] = (carga, *resultado)
    return resultado


def rango(datos, desde, hasta):
    return datos[datos["fecha"].dt.date.between(desde, hasta)]


def colones(valor):
    return f"₡{valor:,.0f}".replace(",", ".")


def gerencia(ventas, ventas_todas_sucursales, fecha_min, fecha_max):
    st.subheader("Desempeño comercial")
    st.caption("La promoción del 14 al 20 de noviembre se aplicó únicamente en Alajuela.")
    predeterminado = PROMOCION if fecha_min <= PROMOCION[0] and PROMOCION[1] <= fecha_max else (
        max(fecha_min, fecha_max - timedelta(days=6)), fecha_max
    )
    modo = st.selectbox("Período", ("Promoción", "Últimos 7 días", "Personalizado"))
    if modo == "Últimos 7 días":
        periodo = max(fecha_min, fecha_max - timedelta(days=6)), fecha_max
    elif modo == "Personalizado":
        periodo = st.date_input("Período de análisis", predeterminado,
                                min_value=fecha_min, max_value=fecha_max, key="fechas_gerencia")
    else:
        periodo = predeterminado
    if len(periodo) != 2:
        st.info("Elegí la fecha de inicio y la fecha de cierre.")
        return
    desde, hasta = periodo
    seleccion = rango(ventas, desde, hasta)
    netas = seleccion["ventas_netas"].sum()
    margen = seleccion["margen_bruto"].sum()
    tarjetas = st.columns(3)
    st.caption(f"{desde:%d/%m/%Y} al {hasta:%d/%m/%Y}")
    tarjetas[0].metric("Unidades vendidas", f"{seleccion['unidades'].sum():,}".replace(",", "."))
    tarjetas[1].metric("Ventas netas", colones(netas))
    tarjetas[2].metric("Margen bruto", f"{margen / netas:.1%}".replace(".", ",") if netas else "Sin ventas")

    diario = seleccion.groupby("fecha")["ventas_netas"].sum()
    diario = diario.reindex(pd.date_range(desde, hasta), fill_value=0).rename_axis("fecha")
    duracion = (hasta - desde).days + 1
    mensual = duracion > 92
    serie = diario.resample("MS").sum() if mensual else diario
    st.markdown(f"#### Ventas netas por {'mes' if mensual else 'día'}")
    if mensual and (desde.day != 1 or (hasta + timedelta(days=1)).day != 1):
        st.caption("Los meses de los extremos pueden incluir solo parte del mes.")
    formato = "%m/%Y" if mensual else "%d/%m"
    eje = alt.Axis(format=formato, tickCount={"interval": "month" if mensual else "day",
                                              "step": max(1, duracion // (240 if mensual else 8))})
    grafico = alt.Chart(serie.rename("ventas_netas").reset_index()).mark_line(
        point=True, color="#32756B", strokeWidth=2
    ).encode(
        x=alt.X("fecha:T", title="Fecha", axis=eje),
        y=alt.Y("ventas_netas:Q", title="Ventas netas (₡)"),
        tooltip=[alt.Tooltip("fecha:T", title="Fecha", format=formato),
                 alt.Tooltip("ventas_netas:Q", title="Ventas netas (₡)", format=",.0f")],
    ).properties(height=240)
    st.altair_chart(grafico, width="stretch")

    medidas = ["unidades", "ventas_netas", "margen_bruto"]
    st.markdown("#### Sucursales durante el período elegido")
    st.caption("Esta comparación incluye las tres sucursales y respeta los filtros de categoría y producto.")
    por_sucursal = rango(ventas_todas_sucursales, desde, hasta).groupby("sucursal")[medidas].sum()
    por_sucursal.columns = ["Unidades", "Ventas netas (₡)", "Margen bruto (₡)"]
    st.dataframe(por_sucursal.rename_axis("Sucursal"))

    anterior_desde = desde - timedelta(days=duracion)
    anterior_hasta = desde - timedelta(days=1)
    if anterior_desde < fecha_min:
        st.info("El histórico no contiene un período anterior completo para estas fechas.")
        return
    st.markdown("#### Comparación por producto")
    st.caption(f"El período anterior abarca del {anterior_desde:%d/%m/%Y} al "
               f"{anterior_hasta:%d/%m/%Y} y tiene la misma duración.")
    anterior = rango(ventas, anterior_desde, anterior_hasta).groupby("producto")[medidas].sum()
    actual = seleccion.groupby("producto")[medidas].sum()
    comparacion = anterior.add_suffix("_antes").join(actual.add_suffix("_ahora"), how="outer").fillna(0)
    comparacion = comparacion[[
        "unidades_antes", "unidades_ahora", "ventas_netas_antes", "ventas_netas_ahora",
        "margen_bruto_antes", "margen_bruto_ahora",
    ]]
    comparacion.columns = [
        "Unidades antes", "Unidades ahora", "Ventas antes (₡)", "Ventas ahora (₡)",
        "Margen antes (₡)", "Margen ahora (₡)",
    ]
    st.dataframe(comparacion.rename_axis("Producto").astype("int64"))


def operaciones(inventario, fecha_min, fecha_max):
    st.subheader("Reposición por sucursal")
    predeterminado = PROMOCION[1] if fecha_min <= PROMOCION[1] <= fecha_max else fecha_max
    if st.toggle("Usar el último cierre disponible", key="ultimo_cierre"):
        fecha_corte = fecha_max
        st.caption(f"Fecha de cierre {fecha_corte:%d/%m/%Y}")
    else:
        fecha_corte = st.date_input("Fecha de cierre", predeterminado,
                                    min_value=fecha_min, max_value=fecha_max, key="fecha_operaciones")
    cierre = inventario[inventario["fecha"].dt.date == fecha_corte]
    faltantes = int(cierre["sin_stock"].sum())
    kpis = st.columns(2)
    kpis[0].metric("Productos sin stock", f"{faltantes} de {len(cierre)}")
    kpis[1].metric("Porcentaje sin stock", f"{faltantes / len(cierre):.1%}".replace(".", ",")
                   if len(cierre) else "Sin datos")
    if st.checkbox("Mostrar solo productos sin stock", value=True):
        cierre = cierre[cierre["sin_stock"] == 1]
    if cierre.empty:
        st.info("No hay productos para mostrar con estos filtros.")
        return
    cierre = cierre.sort_values(["dias_sin_stock", "stock_cierre"], ascending=[False, True])
    detalle = cierre[["sucursal", "producto", "categoria", "stock_cierre", "dias_sin_stock"]].copy()
    detalle.columns = ["Sucursal", "Producto", "Categoría", "Unidades al cierre", "Días seguidos sin stock"]
    st.dataframe(detalle, hide_index=True)


@st.fragment(run_every="15s")
def mostrar_dashboard():
    try:
        ventas, inventario, ultima_carga = cargar_datos()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("No fue posible leer la base de SolMart. Revisá la bitácora de carga.")
        return
    if inventario.empty:
        st.info("Todavía no hay cierres de inventario en la base.")
        return
    fecha_min = inventario["fecha"].min().date()
    fecha_max = inventario["fecha"].max().date()
    st.caption(f"Datos sintéticos del {fecha_min:%d/%m/%Y} al {fecha_max:%d/%m/%Y}  ·  "
               f"Última carga (UTC) {ultima_carga or 'sin registro'}")
    filtros = st.columns([1, 1, 2])
    sucursal = filtros[0].selectbox("Sucursal", ["Todas", *sorted(inventario["sucursal"].unique())])
    categoria = filtros[1].selectbox("Categoría", ["Todas", *sorted(inventario["categoria"].unique())])
    if categoria != "Todas":
        ventas = ventas[ventas["categoria"] == categoria]
        inventario = inventario[inventario["categoria"] == categoria]
    productos = filtros[2].multiselect("Productos", sorted(inventario["producto"].unique()),
                                       placeholder="Todos los productos")
    if productos:
        ventas = ventas[ventas["producto"].isin(productos)]
        inventario = inventario[inventario["producto"].isin(productos)]
    todas_sucursales = ventas
    if sucursal != "Todas":
        ventas = ventas[ventas["sucursal"] == sucursal]
        inventario = inventario[inventario["sucursal"] == sucursal]

    vista_gerencia, vista_operaciones = st.tabs(["Gerencia", "Operaciones"])
    with vista_gerencia:
        gerencia(ventas, todas_sucursales, fecha_min, fecha_max)
    with vista_operaciones:
        operaciones(inventario, fecha_min, fecha_max)


st.set_page_config(page_title="SolMart | Ventas e inventario", layout="centered")
st.title("SolMart")
if not BASE.is_file():
    st.error("No se encontró datos_solmart/solmart.sqlite. Ejecutá python solmart_piloto.py para crear la base.")
    st.stop()
mostrar_dashboard()
