v# Ciudad Bicentenario · Documento técnico

## Introducción y alcance

La aplicación representa la red de alcantarillado del conjunto docente de Ciudad Bicentenario, Cartagena de Indias. Permite seguir el agua desde ocho fuentes hasta el nodo 31, punto de descarga asociado en la guía con la PTAR de Punta Canoa. El ejercicio estudia el efecto de la intensidad de precipitación sobre los caudales, el tránsito, la utilización de las tuberías y la acumulación temporal. Los resultados dependen de los supuestos académicos acordados.

## Datos y diseño

El original de `DataSetBicentenario.xlsx` está en `datos/original`. Su SHA-256 es `0bc6e235f6f7b464b0476ddb5ed3cc470632e1e74f4c018828559dd307cd4392`. El conversor lee el libro en modo de solo lectura, incluidos los valores guardados de las celdas calculadas. La tabla normalizada usa las capacidades Q suministradas. El código conserva la capacidad de cada tubería al pasar del XLSX al CSV y al grafo.

| Hoja | CSV | Datos usados |
|---|---|---|
| Source(s) | fuentes.csv | 1, 6, 9, 17, 18, 19, 20 y 27 |
| Sink(s) | sumideros.csv | Nodo 31 |
| Pipe(s) | tuberias.csv | 59 tuberías, filas 2–60, 46 nodos distintos y 14 bifurcaciones |
| Drainage Basin | cuenca.csv | Coeficiente 0,75 y área 388 ha |
| Precipitation Scenarios | escenarios.csv | ID, condición e intensidades 0, 10, 30, 60 y 100 mm/h |

La carga identifica las columnas por nombre, incluido `Lenght (m)`. Conserva las diez columnas de las tuberías, sus dos diámetros y la marca OK. Excluye la anotación auxiliar de P1 y reconoce las filas de resumen, enlaces y filas vacías del pie. Valida presencia de columnas, referencias de fuentes y sumideros, unicidad, rangos numéricos, intensidad con unidad y consistencia entre terminales y catálogo de sumideros. La GUI reemplaza su red después de cargar y validar todas las tablas.

| Módulo | Responsabilidad y requisitos |
|---|---|
| data.py | Lectura XLSX/CSV, validación y conversión. RF01. |
| structures.py y network.py | Grafo dirigido y estructuras propias. RF02 y § 8. |
| simulation.py | Configuración, propagación temporal, estado, clasificación e historial. RF04–RF07, RF09–RF10. |
| view.py y gui.py | Selección, controles, búsqueda e inspección histórica. RF03–RF11. |
| report.py | Resumen entre escenarios y exportación CSV del historial por tubería e intervalo. RF11–RF12. |

## Estructuras y algoritmos

El grafo tiene una tabla hash de nodos cuyas entradas son listas de adyacencia enlazadas, y otra tabla hash de tuberías indexadas por ID. El hash polinómico resuelve colisiones mediante cadenas y amplía la tabla al crecer. La búsqueda por ID tiene coste promedio O(1) y coste O(n) en el peor caso de colisiones.

BFS utiliza una cola FIFO propia. DFS utiliza una pila propia. Una segunda aplicación de la pila reconstruye el camino desde los predecesores hasta el origen. Los recorridos cuestan O(V + E) en promedio con las consultas hash. Los estados de cada actualización quedan en una lista enlazada. La consulta de un instante histórico recorre esa lista. La clasificación propia por inserción utiliza el porcentaje de entrada en orden descendente y el ID para desempatar. Su coste máximo es O(E²) para las 59 tuberías. Las llegadas de cada tramo se guardan en una cola FIFO, ya que su velocidad de referencia permanece fija durante la corrida.

La red docente reproduce las doce filas del Anexo 2 mediante coordenadas normalizadas. Las fuentes llevan la marca (S) y el sumidero la marca (T). Cada flecha conserva el sentido del Excel y su ID permite seleccionar la tubería. Si el conjunto de identificadores de nodos cambia, NetworkX calcula una disposición visual de respaldo. Las coordenadas del anexo son esquemáticas.

## Modelo aprobado y parámetros de la GUI

| Supuesto | Valor de referencia y configuración |
|---|---|
| S1 · Área aportante | **Recomendación oficial del docente comunicada el 28 de noviembre**. Repartir 388 ha entre las ocho fuentes, **48,5 ha y 12,5 % por fuente**. Se admite un objeto con los ocho pesos para ensayos adicionales. Deben ser no negativos y sumar exactamente 1. |
| S2 · Lluvia e inicio | Red inicialmente vacía y aporte sanitario cero. Intensidad uniforme mientras dura el evento. Duración de lluvia y tiempo total de observación editables. Se integra solo la fracción mojada de un intervalo que contiene el final de la lluvia. |
| S3 · Velocidad de referencia | Área circular = πD²/4, con D en m. Velocidad V = Qmáx / área circular, en m/s. Puede establecerse una velocidad positiva por ID de tubería. La capacidad permanece igual a la suministrada por el docente. |
| S4 · Tiempo discreto | Tránsito estimado en segundos = L/V. Primera salida admisible en un cierre de intervalo que alcance o supere el instante de entrada más L/V. Paso inicial editable de 60 s. Un último intervalo más corto cierra la corrida exactamente a la duración pedida. |
| S5 · Confluencias y salidas | Se suman los volúmenes recibidos en cada nodo. Se distribuyen por Qmáx de cada salida dividida por la suma de capacidades salientes. Se admiten pesos alternativos para todas las salidas de un nodo, con suma exacta 1. |
| S6 · Almacenamiento | La capacidad limita el volumen que logra salir una vez vencido el tránsito. Todo excedente permanece retenido en el tramo y puede salir en intervalos posteriores. El factor de descarga configurable tiene valor inicial **1** y rango (0,1]. Reducir el factor en un ensayo reduce la salida disponible y aumenta la retención. La conservación de volumen se verifica con cualquier factor admitido. |
| S7 · Fin y comparación | El cierre conserva por separado la descarga acumulada, el volumen en tránsito y el retenido. Para comparar el efecto de la lluvia se mantienen la misma red, tiempos, velocidades, pesos y factor de descarga. |
| S8 · Presentación | Esquema estable, colores de la guía, inspector de tubería y exportación CSV. El archivo exportado incluye todas las tuberías en cada instante, su clasificación y las cantidades de entrada, salida y almacenamiento. |

S1, S3, S5 y S6 son **supuestos configurables del modelo académico**. La recomendación expresa del docente se refiere al reparto S1. Las configuraciones se aplican al iniciar una corrida. Por ejemplo, en S3, `{"P1": 1.2}` establece una velocidad de 1,2 m/s. En S5, `{"7": {"P10": 0.4, "P15": 0.6}}` asigna 40 % y 60 % a las dos salidas reales del nodo 7. Un objeto vacío activa el reparto o la velocidad de referencia.

### Cálculo de un intervalo

1. Calcular Q de cuenca en m³/s con **0,00278 × C × I × A**, con I en mm/h y A en ha. Multiplicar por los segundos de lluvia del intervalo para obtener volumen en m³. El modelo agrupa este aporte en el instante inicial del paso y lo reparte entre las fuentes.
2. Cada tramo recibe lotes con su instante de llegada previsto. Al cierre pasan del tránsito al almacenamiento disponible los lotes que hayan completado L/V.
3. De cada tramo salen los m³ disponibles hasta el límite **factor × Qmáx × duración efectiva del intervalo**. Los lotes ya maduros se contabilizan como un volumen homogéneo. El excedente continúa retenido.
4. Sumar las salidas en cada nodo. Las llegadas al sumidero cuentan como descarga. Las demás entran en sus nuevos tramos con marca temporal de cierre. Todas las tuberías terminan su fase de salida antes de distribuir estas llegadas. Así la propagación es independiente del orden de recorrido del grafo.
5. Calcular **Q de entrada = volumen admitido / duración efectiva**, **O = 100 × Q de entrada / Qmáx** y **Q de salida = volumen liberado / duración efectiva**. El inspector presenta la entrada y O, la salida en m³/s y en m³, el retenido y el volumen aún en tránsito. La salida de un intervalo puede proceder de aportes anteriores.
6. Verificar en cada paso **aporte acumulado = descarga acumulada + volumen en tránsito + volumen retenido**. Los cálculos de caudales, pesos, volúmenes y balance usan fracciones racionales de los datos leídos. La igualdad se exige exactamente. Para π se usa la aproximación decimal de la biblioteca matemática. El redondeo de pantalla y la conversión decimal del reporte se aplican al presentar los resultados.

| O de entrada | Color | Estado |
|---|---|---|
| 0–25 % inclusive | Verde | Baja utilización |
| >25–50 % inclusive | Amarillo | Utilización moderada |
| >50–75 % inclusive | Naranja | Utilización alta |
| >75–100 % inclusive | Rojo | Cercana a la capacidad máxima |
| >100 % | Rojo oscuro | Capacidad excedida |

El 100 % exacto pertenece al cuarto rango. Los porcentajes expresan exigencia de entrada respecto de la capacidad nominal. La profundidad de agua y el porcentaje físico de sección llena quedan fuera del alcance del modelo.

## Resultados reproducibles

Ejecución del motor sobre los cinco escenarios suministrados. Duración total 14 400 s, lluvia durante los primeros 3 600 s, paso 60 s, S1 y S3–S6 por defecto. Los valores de volumen de la tabla están redondeados a 0,001 m³.

| I (mm/h) | Q de lluvia (m³/s) | Máx. O (%) | Tuberías distintas >100 % | Aporte (m³) | Descarga en 31 (m³) | En tránsito (m³) | Retenido (m³) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10 | 8,0898 | 3 410,039 | 15 | 29 123,280 | 3 817,085 | 744,168 | 24 562,027 |
| 30 | 24,2694 | 10 230,116 | 15 | 87 369,840 | 3 817,085 | 744,168 | 82 808,587 |
| 60 | 48,5388 | 20 460,232 | 15 | 174 739,680 | 3 817,085 | 744,168 | 170 178,427 |
| 100 | 80,8980 | 34 100,386 | 15 | 291 232,800 | 3 817,085 | 744,168 | 286 671,547 |

En las cuatro corridas con lluvia, la primera descarga en 31 se registró a los 600 s. P43 alcanza el máximo de entrada desde los 60 s. Con 10 mm/h recibe 1,011225 m³/s y su Qmáx es aproximadamente 0,02965436 m³/s. A los 720 s presenta **entrada 1,011225 m³/s, salida 0,02965436 m³/s, volumen liberado 1,779261 m³, volumen retenido 117,788477 m³ y volumen en tránsito 606,735 m³**. Una sola lectura de porcentaje ocultaría la diferencia entre el agua que acaba de ingresar y la que ya logró salir.

## Validación y evidencias

| § 11 | Comprobación ejecutada |
|---|---|
| 1. Construcción | Igualdad de los datos de XLSX y CSV, regeneración de los cinco CSV, 46 nodos y 59 aristas. |
| 2. BFS y DFS | Alcance de 31 desde cada nodo, validez de los pasos reconstruidos y recorridos terminantes en un grafo de prueba con ciclo. |
| 3. Entradas | Los cinco caudales racionales y 48,5 ha por fuente. |
| 4. Estados por intervalo | Con tránsito de 61 s, un lote inicial sigue en tránsito a los 60 s y alcanza su primera descarga a los 120 s. También se prueba un último intervalo corto. |
| 5. Utilización | Ejemplo 0,06 / 0,08 = 75 %, fronteras de los cinco colores y orden de la tabla crítica. |
| 6. Sobrecarga | Entrada de 2 m³/s frente a capacidad 1 m³/s, salida limitada, retención y liberación posterior. Se prueba además el factor 0,5. |
| 7. Balance | Igualdad exacta por tramo y en la red. El caso incluye bifurcación con pesos personalizados, confluencia, final de lluvia dentro de un paso y almacenamiento. |
| 8. Repetibilidad | Igualdad del historial completo de dos ejecuciones y contraste del reporte con las filas de tuberías e instantes. |

La suite incluye además cargas inválidas y colisiones de la tabla hash. La prueba de escritorio lee el XLSX desde la GUI, inicia, pausa, reanuda, consulta una instantánea histórica, selecciona una tubería, compara dos corridas y exporta el historial. Las órdenes de reproducción están en el [README](../README.md).

- [Red inicial con identificación de nodos y sentidos](evidencias/01_red_inicial.png)
- [Inspección histórica de P43 durante la lluvia ligera](evidencias/02_inspeccion_historica.png)
- [Comparación de lluvia ligera y extrema](evidencias/03_comparacion.png)

## Conclusiones y limitaciones

Con los supuestos aprobados, el aumento de intensidad incrementa el caudal de entrada y el volumen que queda retenido. En las cuatro corridas húmedas, el modelo entrega la misma descarga acumulada al terminar las cuatro horas. La capacidad de salida y el tiempo de observación limitan el volumen descargado mientras persiste agua almacenada. Por ello conviene interpretar el máximo de entrada junto con el balance final y el instante de la primera descarga.

La discretización agrupa aportes de lluvia al inicio del paso y entrega llegadas a los nodos al cierre. La velocidad es constante por tramo. El almacenamiento simplificado admite cualquier volumen excedente. El ejercicio carece de datos de profundidad, almacenamiento físico de pozos, caudal sanitario y series temporales medidas. La interpretación se limita a estos escenarios académicos.

## Referencias

La guía docente, §§ 4–15 y anexos, define el caso, las obligaciones y la evaluación. El archivo docente `DataSetBicentenario.xlsx` aporta la red, capacidades y escenarios. La referencia visual suministrada orienta la selección de elementos y el inspector de propiedades.

EPA SWMM contextualiza la división entre generación de escorrentía en subcuencas y transporte por una red de drenaje. SWMM admite métodos hidráulicos como onda cinemática y onda dinámica. Este proyecto usa el método racional, un grafo dirigido propio y un reloj discreto con retención de excedentes. SWMM se cita como referencia conceptual y bibliográfica. Los resultados de la tabla proceden exclusivamente del motor Python del proyecto. [EPA, Storm Water Management Model](https://www.epa.gov/water-research/storm-water-management-model-swmm) · [EPA, Storm Water Management Model User’s Manual Version 5.2, cap. 1](https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf)
