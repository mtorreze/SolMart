# SolMart

Proyecto de visualización de ventas e inventario para tres tiendas ficticias. La base incluida cubre del 1 de junio de 2025 al 30 de noviembre de 2026, con 29 productos en ocho categorías. Los datos son sintéticos.

## Abrir en Antigravity

Descomprimí el ZIP y abrí la carpeta **SolMart**. Desde la terminal de PowerShell, instalá las dependencias y abrí el dashboard.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run solmart_dashboard.py
```

Se requiere Python 3.10 o posterior con SQLite 3.37 o posterior. El paquete trae la base SQLite cargada. No es necesario generar los datos para abrir el dashboard.

En **Gerencia** elegí **Alajuela → Electrónica** y seleccioná **Apple AirPods**, **Cargador USB-C** y **Batería externa**. Con el período **Promoción** se muestran 89 unidades, ₡3.892.650 en ventas netas y 23,7 % de margen bruto. En **Operaciones**, al cierre del 20 de noviembre de 2026, el cargador muestra cero unidades y cuatro días consecutivos sin stock.

## Programar la carga en Windows

Desde la terminal de la carpeta SolMart, registrá la tarea diaria para tu usuario.

```powershell
.\Programar_carga.ps1
```

La tarea queda programada para las 07:00, hora local. Usá `.\Programar_carga.ps1 -Hora '08:30'` para cambiarla o `.\Programar_carga.ps1 -Quitar` para retirarla. La tarea usa el Python de la terminal desde la que se registra y ejecuta con tu sesión de Windows iniciada. También podés iniciarla desde el Programador de tareas.

La carga usa `ventas.csv`, `inventario.csv` y `compras.csv` de `datos_solmart`. Cuando cambian las fuentes, valida y publica las tablas en una transacción de SQLite. Si los archivos siguen iguales, registra el resultado y conserva la base. Consultá `logs/carga.log` para ver cargas completadas, ejecuciones sin cambios y errores. La tabla `bitacora` registra las cargas exitosas.

## Demostrar la actualización automática

1. Dejá Streamlit abierto. En **Gerencia** seleccioná **Últimos 7 días**. En **Operaciones** activá **Usar el último cierre disponible**.
2. Desde una segunda terminal en la misma carpeta, corré:

   ```powershell
   python solmart_piloto.py --solo-generar --hasta 2026-12-01
   python solmart_carga.py
   ```

3. En aproximadamente 15 segundos tras la carga, el rango del histórico y ambas vistas mostrarán el 1 de diciembre sin recargar la página. También podés ejecutar la tarea programada en lugar del segundo comando.

El generador amplía el histórico sintético de forma reproducible. La tarea carga los archivos disponibles y no genera ventas nuevas por sí sola. El dashboard consulta la última carga cada 15 segundos mientras está abierto. Los períodos fijados manualmente se mantienen.

## Archivos

| Archivo | Función |
|---|---|
| `solmart_dashboard.py` | Vistas interactivas de Gerencia y Operaciones |
| `solmart_piloto.py` | Generación de datos, carga y validaciones |
| `solmart_carga.py` | Carga programable y registro de resultados |
| `Programar_carga.ps1` | Instalación de la tarea diaria de Windows |
| `.streamlit/config.toml` | Tema visual del dashboard |
| `requirements.txt` | Dependencias de Python |
| `datos_solmart/` | Tres CSV de origen y la base SQLite lista para usar |
