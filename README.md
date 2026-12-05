# Simulador de alcantarillado de Ciudad Bicentenario

Aplicación de escritorio en Python y Tkinter. Incluye el libro docente original, cinco CSV limpios y el modelo de transporte con balance exacto de volúmenes. Probado con Python 3.14 y Tk 9 en Windows.

## Abrir en PyCharm

Selecciona el intérprete del proyecto y ejecuta `main.py`. Desde PowerShell en la carpeta del proyecto puedes usar el entorno ya preparado.

```powershell
.\.venv\Scripts\python.exe main.py
```

Para preparar otra instalación con Python y Tk disponibles, crea el entorno con `py -m venv .venv` e instala las dependencias con `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

## Ejecutar una corrida

1. Al abrir, la GUI carga los cinco CSV de `datos/csv`. **Abrir XLSX** permite elegir el libro directamente. **Abrir carpeta CSV** admite otra carpeta con las cinco tablas.
2. Selecciona el escenario y escribe duración, paso y duración de lluvia en segundos. Revisa **Supuestos configurables** antes de iniciar. Los valores iniciales son 14 400, 60 y 3 600 s.
3. Pulsa **Iniciar**. Selecciona una línea, un ID del desplegable o una fila de críticas con doble clic. **Consultar ID** admite también nodos y muestra sus recorridos.
4. Pulsa **Pausar** o mueve el selector histórico a un instante anterior. **Reanudar** vuelve al último estado calculado. El reloj distingue el instante visible del último simulado.
5. Inicia otra corrida sobre la misma red y abre **Resultados y comparación**. La tabla identifica los tiempos realmente ejecutados. Selecciona una fila para ver sus supuestos. **Exportar reporte** guarda el historial de la corrida actual, incluido lo calculado hasta una pausa. Cargar otra red inicia una sesión nueva de comparación.

## Regenerar CSV y verificar

```powershell
.\.venv\Scripts\python.exe -m bicentenario.data datos/original/DataSetBicentenario.xlsx datos/csv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.gui_smoke
```

La última orden abre brevemente la aplicación y comprueba los controles. Para actualizar las tres capturas en Windows, instala Pillow en el entorno de desarrollo y añade `--capturas docs/evidencias` a esa orden. Pillow solo se usa para las evidencias.

El diseño, los resultados y las limitaciones están en el [documento técnico](docs/documento_tecnico.md). La [presentación para la sustentación](docs/sustentacion.html) se abre en un navegador y se puede imprimir. Las [capturas](docs/evidencias/) corresponden a ejecuciones reales de la interfaz.
