# Informe técnico

**Proyecto:** «Más viajes, casi el mismo horario». Panel interactivo sobre Bizkaibus, 2020-2026.
**Categoría:** (a) Visualización de datos.
**Autor:** Sergio Fernández Rubio.
**Dirección del panel:** https://geiserx.github.io/bizkaia-datos-2026/panel/
**Programa y datos (repositorio público):** https://github.com/GeiserX/bizkaia-datos-2026

Este documento responde a la base 6.3: qué datos usamos, de dónde salen y cómo se consiguen, cómo los hemos trabajado y con qué herramientas.

## 1. Datos de Open Data Bizkaia

Todo se descarga con la API CKAN del portal (`https://www.opendatabizkaia.eus/es/api/3/action/`). Primero se llama a `package_show` y cada recurso se localiza por su título, así que un trimestre nuevo se recoge sin tocar el código.

| Conjunto de datos | Qué usamos | Acceso |
|---|---|---|
| **Bizkaibus**, recursos «Personas viajeras por tipo de título» https://www.opendatabizkaia.eus/es/dataset/bizkaibus | Viajes por línea, mes y título, de enero de 2020 a junio de 2026. Son 20 recursos: semestrales de 2020 a 2022 y trimestrales desde 2023. | Descarga CSV de cada recurso. El primer trimestre de 2026 no tiene enlace de descarga y se lee con `datastore_search?id=c75927ed-a2d3-4426-887d-b6d13aea2552`. |
| **Bizkaibus: expediciones y refuerzos** https://www.opendatabizkaia.eus/es/dataset/bizkaibus-expediciones-refuerzos | Expediciones planificadas y refuerzos planificados, por línea y año, de 2021 a 2026. | Descarga CSV. Los ficheros de «realizadas» no se usan (ver apartado 3). |
| **Información geográfica de rutas y paradas de Bizkaibus** https://www.opendatabizkaia.eus/es/dataset/informacion-geografica-de-rutas-y-paradas-de-bizkaibus | Paradas (capa 0) y recorrido principal de ida y vuelta de cada línea (capas 2 y 3). | Los recursos del conjunto apuntan al servicio cartográfico https://geo.bizkaia.eus/arcgisserverinspire/rest/services/Garraioa_Transporte/Bizkaibus/MapServer. Se consulta en GeoJSON, en coordenadas WGS84, con la geometría simplificada por el propio servidor. |
| **Memoria anual Hacienda Foral: IRPF**, tabla AV111 https://www.opendatabizkaia.eus/es/dataset/memoria-anual-hacienda-foral-irpf | Base liquidable y número de declaraciones por municipio, ejercicio 2023. Solo sirve de contexto. | Descarga CSV del recurso `38de6b8d-473a-4494-9857-bbff80d408f6`. |

Cada descarga queda anotada en `data/raw/MANIFEST.tsv`, con la dirección, la hora UTC, el tamaño y la huella sha256.

## 2. Otras fuentes, como complemento

- **Memorias de Bizkaibus 2024 y 2025**, de la Diputación Foral de Bizkaia: https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2024_c y https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2025_c. Dan los viajeros oficiales de las seis concesiones, los kilómetros recorridos (por concesión desde 2023 y por línea en 2024 y 2025) y la flota. Las usamos para comprobar los datos de ODB y para medir el servicio que de verdad se prestó.
- **Glosario Bizkaibus de Open Data Bizkaia**: https://gardentasuna.bizkaia.eus/documents/d/gardentasuna/open-data-bizkaia-glosario-bizkaibus. Define cada columna de título.
- **Acuerdos y avisos de la Diputación, y prensa, solo para fechar las políticas tarifarias:**
  - Los títulos Bidai valen en Bizkaibus desde el 1 de enero de 2024: https://www.deia.eus/bizkaia/2023/12/29/bizkaibus-incorpora-1-enero-titulos-7692690.html. Los datos lo confirman, porque enero de 2024 es el primer mes con viajes Bidai.
  - La rebaja del 50 % en los títulos Barik de Bizkaibus (Creditrans y Gizatrans) empezó el 1 de septiembre de 2022 y se prorrogó sin cortes hasta el 30 de junio de 2025:
    - aviso de Bizkaibus sobre el acuerdo del Consejo de Gobierno de 24 de agosto de 2022, del 1 de septiembre al 31 de diciembre de 2022: https://www.bizkaia.eus/es/web/bizkaibus/-/reducci%C3%93n-de-tarifas-bizkaibus-del-50-entre-el-1-de-septiembre-y-el-31-de-diciembre-de-2022
    - anuncio de la Diputación, del 1 de enero al 30 de junio de 2023: https://www.bizkaia.eus/documents/2455483/10078944/07+Anuncio+Bizkaibus+descuentos+50+tarifas.pdf
    - prórroga hasta el final de 2023: https://www.cope.es/actualidad/espana/noticias/bizkaibus-bilbobus-mantendran-descuento-del-ininterrumpidamente-hasta-fin-ano-20230627_2785732
    - el 50 % sigue hasta el 13 de enero de 2024 (artículo de Deia citado arriba)
    - nota de la Diputación, del 14 de enero de 2024 al 13 de enero de 2025: https://www.bizkaia.eus/eu/web/comunicacion/berriak/-/news/detailView/la-diputacion-aprueba-el-descuento-del-50-en-bizkaibus-en-los-titulos-propios-creditrans-y-gizatrans y https://orain.eus/es/actualidad/economia/2024/01/11/bizkaibus-aplicara-descuento-del-50-desde-dia-14-y-durante-ano/
    - el 50 % sigue hasta el 30 de junio de 2025 y baja al 40 % desde el 1 de julio: https://www.deia.eus/bizkaia/2025/02/19/ctb-mantendra-descuento-40-1-9299280.html. Este artículo trata del Consorcio de Transportes y no nombra Bizkaibus de forma expresa, así que es el eslabón más débil de la cadena.
  - El 40 % en Creditrans y Gizatrans de Bizkaibus sigue hasta el 31 de diciembre de 2026, según el aviso de Bizkaibus: https://www.bizkaia.eus/es/web/bizkaibus/-/gratuidad-hasta-14-a%C3%B1os-y-descuentos-en-bizkaibus-hasta-el-31-de-diciembre-de-2026

  Por eso la rebaja no explica el salto de 2024: la base de 2022 ya tiene cuatro meses con descuento y todo 2023 lo tuvo. Los datos no pueden comprobar estas fechas, porque los ficheros no separan el precio pagado.
- **Prensa con testimonios de usuarios**, citada en el panel como testimonio y no como dato:
  - Radio Nervión, 3 de noviembre de 2026, retrasos en la A3136: https://www.radionervion.com/2026/11/03/quejas-por-los-retrasos-del-bizkaibus-3136-cuando-les-de-a-las-empresas-por-sancionar-o-descontarnos-quien-va-a-pagar-eso/
  - Deia, 30 de septiembre de 2026, autobuses llenos al campus de Leioa: https://www.deia.eus/bizkaia/2026/09/30/autobuses-bizkaibus-upv-leioa-problemas-11601445.html

## 3. Proceso de trabajo

**Obtención.** Un programa en Python (`pipeline/bus/`) descarga todo desde la fuente con una sola orden, `uv run python pipeline/bus/run.py --refresh`.

**Selección.** De cada fichero solo se toman los campos de la tabla del apartado 1. Descartamos los ficheros de «expediciones realizadas» porque no recogen servicios que hayan circulado: son el horario de cada día multiplicado por los días transcurridos. El servicio realmente prestado lo miden los kilómetros de las memorias.

**Limpieza.** Los ficheros tienen trampas, y cada una tiene una comprobación que detiene el programa si falla:
- **Miles con punto.** El fichero del primer trimestre de 2023 escribe los miles con punto. Leído como decimal, el total de 2023 dejaría de cuadrar con la memoria oficial. La copia de ese mismo trimestre en la API del portal guarda esas celdas como decimales, así que leemos el CSV y una prueba confirma que la copia de la API se rechaza.
- **Cabeceras cambiantes.** Las cabeceras cambian de un año a otro (bilingües, con y sin espacios, con columnas nuevas y sin la columna TOTAL desde 2026). Cada columna se traduce a un nombre único, y una columna desconocida detiene el proceso.
- **Columna TOTAL.** En las filas que la tienen, las columnas de título deben sumar exactamente el TOTAL.
- **Meses.** Cada fichero debe contener los meses que anuncia su título. Ningún mes puede repetirse ni faltar.
- **Línea A3521.** Aparece en los ficheros de viajeros con cero viajes desde 2021, y se comprueba que es la única línea así.
- **Memorias en PDF.** Se leen con `pdftotext`. Cada tabla se vuelve a sumar y debe dar su TOTAL impreso.

Antes de construir nada, el programa pasa unos controles negativos (`pipeline/bus/test_traps.py`): mete a propósito una entrada rota para cada trampa y comprueba que la comprobación correspondiente salta.

**Análisis.**
- **Viajes por año.** Suma de todas las columnas de título.
- **Viajes por expedición programada.** Viajes del año entre las expediciones programadas (horario más refuerzos planificados) de las mismas líneas. Las 11 líneas de la concesión que ODB no publica (Uribe-Kosta y Margen Izquierda-UPV) quedan fuera del numerador y del denominador. Este cociente no es la ocupación: no hay datos de capacidad, de hora punta ni de parada.
- **Comprobación contra la memoria.** Los viajes de ODB de 2025 coinciden línea a línea con la memoria oficial. De 2023 a 2025, el total de ODB y el total oficial sin la concesión que falta se separan como mucho 13.579 viajes en un año, el 0,039 % del total oficial.
- **Salida.** Cada cifra citable se escribe en `data/derived/bus/numbers.json` con su valor, unidad, definición, conjunto de datos, programa y advertencia. Las tablas del panel son CSV del mismo directorio.

**Visualización.** El panel es una página estática sin paso de compilación (`site/dashboard/`), y estas son sus partes:
- **Cifras del texto.** Salen de `numbers.json`. Al pulsar una cifra se ve su definición, su fuente (con nombre y enlace al conjunto de datos), su advertencia y el programa que la calcula.
- **Gráficos, ficha de línea y tabla.** Leen los CSV del programa tal cual.
- **Mapa.** Colorea cada ruta por sus viajes por expedición programada, con un selector de año y reproducción animada, o por el cambio de viajes de 2022 a 2025. La línea elegida se dibuja en un color propio.
- **Buscador «¿Y tu línea?».** Busca por línea o por municipio y enlaza el mapa, la ficha, el gráfico de dispersión, el mapa de calor y la tabla. La ficha dice en qué puesto queda la línea en viajes por expedición y cuántas líneas crecieron menos que ella; el programa calcula esos puestos en `lines.csv`.
- **Gráfico de dispersión.** El eje de cambio de expediciones es logarítmico simétrico, para separar las líneas que apenas cambiaron, y las líneas extremas llevan su código al lado.
- **Mapa de calor.** Una columna por línea y una fila por año, de 2021 a 2025, con toda la red en una pantalla.
- **Gráfico de títulos.** Tiene tres vistas (total, por título y porcentaje), marca la llegada de Bidai y los periodos de rebaja de Barik (50 % y 40 %), y se puede reproducir mes a mes.
- **«Lo que cuentan los usuarios» y «Lo que no sabemos».** Testimonios de prensa, marcados como tales, y los límites de los datos.
- **«Cómo lo hemos contado».** Explica la cobertura, los cocientes, las fechas de las políticas y las comprobaciones.
- **Descargas.** Todas las tablas se pueden descargar.
- **Idiomas.** Hay un botón para pasar todo el texto al euskera, incluido «Cómo lo hemos contado». Las definiciones de las cifras siguen en castellano.

**Verificación.** Una prueba automática abre el panel en un navegador real (Chromium sin interfaz) con tema oscuro, a ancho de escritorio y de móvil, y comprueba que:
- la página no da errores y no pide nada fuera de su propio servidor;
- cada cifra del texto existe en `numbers.json`, y ninguna cifra aparece fuera de ese fichero o de una tabla del programa. Un control positivo planta una cifra falsa y confirma que la prueba la detecta;
- la búsqueda, los controles, el mapa de calor, el teclado y la vista de móvil funcionan, y que en el móvil nada desborda el ancho de la pantalla.

## 4. Lo que los datos no permiten decir

- **Cobertura.** ODB publica 5 de las 6 concesiones, alrededor del 91 % de los viajeros oficiales de 2025. Salvo las que citan la memoria, todas las cifras de viajes del panel se refieren a esas cinco.
- **Viajes y personas.** Un viaje es un registro de los ficheros por tipo de título, no una persona: quien hace dos viajes cuenta dos veces.
- **Base anterior a la pandemia.** No hay datos de 2019 y el confinamiento empezó en marzo de 2020, así que enero y febrero de 2020 son la única base previa. Las expediciones empiezan en 2021.
- **Horario programado.** Las expediciones son el horario publicado a principio de año (en 2021, el de septiembre) y no recogen cambios hechos durante el año.
- **Ocupación.** Viajes por expedición no es ocupación: no hay datos de capacidad, de hora punta ni de parada.
- **Flota.** Pasó de 338 a 369 autobuses entre el inicio de 2024 y el final de 2025. Por eso hablamos de «casi el mismo horario» y no de «los mismos autobuses».
- **Renta.** El IRPF compara municipios, no a quienes viajan.

## 5. Herramientas

- **Python 3 con `uv`.** Paquetes pandas, numpy y requests, más `pdftotext` (poppler) para las memorias.
- **D3 7.9.0** (licencia ISC), incluido en la propia página. El panel no usa ningún CDN.
- **HTML, CSS y JavaScript sin compilación.** Paleta de color validada para daltonismo en sus tonos oscuros.
- **Playwright con Chromium** para la prueba automática.

## 6. Reproducir el trabajo

```sh
uv run python pipeline/bus/run.py --refresh          # descarga, comprueba y escribe data/derived/bus/
uv run python site/dashboard/tools/sync_data.py      # copia las tablas al panel
python3 -m http.server 8765 --directory site/dashboard
node site/dashboard/tools/test_dashboard.mjs http://127.0.0.1:8765/ entregas/a-dashboard/screens
```

## Anexo: de dónde sale cada cifra de este documento y de la ficha del proyecto

Cada cifra de datos de este documento y de la ficha está en `data/derived/bus/numbers.json`. Las fechas de las políticas vienen de las fuentes del apartado 2.

| Cifra | Entrada |
|---|---|
| 41,4 % más viajes de 2022 a 2025 | `riders_growth_2022_2025_pct` (41,38) |
| 1,4 % más expediciones programadas de 2022 a 2025, mismas líneas | `trips_matched_growth_2022_2025_pct` (1,40) |
| 27,4 % más viajes en enero y febrero de 2026 que en los de 2020 | `riders_janfeb_2026_vs_2020_pct` (27,38) |
| 15,7 % más viajes de 2023 a 2024 | `riders_growth_2023_2024_pct` (15,69) |
| 20,68 y 28,84 viajes por expedición programada (2022 y 2025) | `riders_per_trip_matched_2022`, `riders_per_trip_matched_2025` |
| 5 de 6 concesiones; 91 % de cobertura en 2025 | `concessions_in_odb_riders`, `concessions_total`, `coverage_odb_vs_official_2025_pct` (90,99) |
| 11 líneas sin viajes en ODB | `lines_without_odb_riders_2025` |
| Rebaja del 50 % en Barik desde septiembre de 2022 y del 40 % desde julio de 2025 | `barik_discount_pct_2022_09`, `barik_discount_pct_2025_07` |
| 20 recursos de viajeros | `riders_resources` |
| Diferencia máxima de 13.579 viajes, el 0,039 % del total oficial | `max_abs_gap_odb_vs_official_2023_2025`, `max_gap_odb_vs_official_2023_2025_pct` |
| Datos de viajes hasta junio de 2026 | `riders_last_month` |
| Flota de 338 a 369 autobuses | `fleet_2024_01_01`, `fleet_2025_12_31` |
