# Informe técnico: «Más viajes, casi las mismas expediciones»

Categoría (b), Narrativa audiovisual sustentada en datos. Autor: Sergio Fernández Rubio.

Vídeo de animación de 2 min 43 s (motion graphics y tipografía cinética), 1920×1080, 30 fps, H.264 con audio AAC. Sin voz. La música es original y se genera por código. Se entrega con un archivo de subtítulos en euskera (`video.eu.srt`, aparte, sin incrustar).

## Datos originales usados

Todos los conjuntos principales son de Open Data Bizkaia (https://www.opendatabizkaia.eus). Se descargan con la API CKAN del portal (`/es/api/3/action/package_show` para localizar cada recurso por su título, y `datastore_search` cuando un recurso no tiene enlace de descarga).

| Conjunto de datos (título en el portal) › recurso | Dirección | Uso en el vídeo |
|---|---|---|
| «Bizkaibus - Líneas, paradas, horarios y otra información de interés» › personas viajeras por tipo de título (enero de 2020 a junio de 2026) | https://www.opendatabizkaia.eus/es/dataset/bizkaibus | Viajes por línea, mes y título. Serie mensual, totales anuales, récord, mínimo, peso de Bidai. |
| «Bizkaibus - Expediciones y Refuerzos» › expediciones y refuerzos planificados (2021-2026) | https://www.opendatabizkaia.eus/es/dataset/bizkaibus-expediciones-refuerzos | Expediciones programadas por línea y año, con refuerzos. |
| «Información geográfica de rutas y paradas de Bizkaibus» | https://www.opendatabizkaia.eus/es/dataset/informacion-geografica-de-rutas-y-paradas-de-bizkaibus | Mapa de la red, trazado de la A3136 y de las líneas A31, paradas y municipios. |

Fuentes complementarias, solo para contrastar y completar:

- Memorias Bizkaibus 2024 y 2025 de la Diputación Foral de Bizkaia: https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2024_c y https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2025_c. De ellas salen el total oficial de viajeros con las seis concesiones, su crecimiento de 2023 a 2025, los kilómetros recorridos y la flota.
- Inicio de Bidai en Bizkaibus: Deia, https://www.deia.eus/bizkaia/2023/12/29/bizkaibus-incorpora-1-enero-titulos-7692690.html. Los datos confirman que enero de 2024 es el primer mes con viajes Bidai.
- Descuentos en los títulos Barik (Creditrans y Gizatrans). Del 50 % desde el 1 de septiembre de 2022 (Deia, https://www.deia.eus/bizkaia/2022/08/31/seran-precios-transporte-publico-bizkaia-5964428.html), prorrogado sin interrupción (anuncio de la Diputación, https://www.bizkaia.eus/documents/2455483/10078944/07+Anuncio+Bizkaibus+descuentos+50+tarifas.pdf; COPE, https://www.cope.es/actualidad/espana/noticias/bizkaibus-bilbobus-mantendran-descuento-del-ininterrumpidamente-hasta-fin-ano-20230627_2785732; Orain, https://orain.eus/es/actualidad/economia/2024/01/11/bizkaibus-aplicara-descuento-del-50-desde-dia-14-y-durante-ano/) hasta el 30 de junio de 2025. Del 40 % en Creditrans y Gizatrans desde el 1 de julio de 2025 (Deia, https://www.deia.eus/bizkaia/2025/02/19/ctb-mantendra-descuento-40-1-9299280.html), prorrogado hasta el 31 de diciembre de 2026 (Orain, https://orain.eus/es/actualidad/economia/2026/02/05/bizkaia-mantiene-hasta-el-31-de-diciembre-los-descuentos-al-transporte-publico/, y bizkaia.eus, https://www.bizkaia.eus/es/web/bizkaibus/-/gratuidad-hasta-14-a%C3%B1os-y-descuentos-en-bizkaibus-hasta-el-31-de-diciembre-de-2026). Desde julio de 2025 viajan además gratis los menores de 14 años.

## Proceso de trabajo

**Obtención.** Un script en Python descarga cada recurso desde su origen y anota en un registro la URL, la hora y la huella sha256 de cada archivo. Un trimestre nuevo se incorpora solo, porque los recursos se buscan por título. Los ficheros de expediciones «realizadas» no se usan: repiten el horario multiplicado por los días transcurridos, así que no dicen cuántas expediciones salieron de verdad.

**Limpieza y controles.** Los datos traen varias trampas, y cada una tiene un control que detiene el proceso si falla:

- Algunos ficheros trimestrales usan el punto como separador de miles. Leídos como decimales, el año 2023 pierde cientos de miles de viajes. La copia del portal en `datastore` de 2023-T1 tiene ese error, así que se usa el CSV.
- Las columnas de títulos deben sumar el TOTAL de cada fila. Cada trimestre debe aparecer una sola vez y con los meses de su título.
- La línea A3521 figura en todos los ficheros con 0 viajes. Se cuenta aparte: 94 líneas tienen viajeros.
- Los viajes de Open Data Bizkaia se cruzan con las memorias oficiales. En 2025 coinciden línea a línea en las 94 líneas. Descontada la concesión que falta, la diferencia de los totales de 2023, 2024 y 2025 queda por debajo del 0,1 %; si la supera, el proceso se detiene. Las diferencias exactas están en `data/derived/bus/system_year.csv`.

Cada control se probó también con una entrada estropeada a propósito, para comprobar que de verdad detiene el proceso.

**Selección y análisis.** Demanda y oferta se comparan siempre con el mismo periodo y el mismo perímetro:

- 2022-2025, en las 94 líneas con viajeros publicados: viajes +41,38 % y expediciones programadas +1,40 %. Así se excluyen las 11 líneas de la concesión Uribe-Kosta y Margen Izquierda-UPV, que tienen expediciones pero no viajeros en el portal. Con todas las líneas, las expediciones crecen un 1,38 %.
- 2023-2025, en toda la red (seis concesiones, memorias): viajeros +25,31 % y kilómetros recorridos +4,42 %. Las memorias no dan kilómetros de 2022. En 2025 los datos abiertos cubren el 90,99 % de los viajeros oficiales.
- La flota (338 autobuses el 1 de enero de 2024, 369 el 31 de diciembre de 2025, +9,17 %) se muestra como dato aparte y no como barra, porque su periodo no coincide con el de las otras medidas.

Los viajes por expedición se calculan solo en las líneas que tienen viajeros publicados. El zoom en la A3136 y en las líneas A31 sale de la tabla por línea. Todas las cifras quedan en un único archivo, `data/derived/bus/numbers.json`, con su definición, sus fuentes y sus advertencias.

**Del dato a la pantalla.** El vídeo no lleva ninguna cifra escrita a mano. El programa de render toma cada número de `numbers.json` por su identificador y le da formato español. En pantalla se redondea para leer mejor: porcentaje entero en los cambios grandes (+41 %), un decimal en los pequeños (+1,4 %) y en 58,6, y número entero en los viajes por expedición (de 17 a 29). El redondeo es al más cercano, con las mitades hacia arriba. Si el valor guardado cae justo en una mitad (9,05 %), el programa se niega a redondearlo salvo que reciba el valor sin redondear, calculado a partir de otros dos números del mismo archivo (9,0529 %, que da 9,1 %). Antes de renderizar, una comprobación recorre todos los textos que aparecen en pantalla y falla si encuentra un número que no venga de ese archivo, un texto que se salga del cuadro, dos textos visibles que se pisen o el fondo de una etiqueta que tape las letras de otra. Los subtítulos pasan la misma comprobación de cifras, y además fallan si un subtítulo dura menos de 1,5 s o pide leer más de 17 caracteres por segundo. Cada comprobación se probó con un error inyectado a propósito. El guion gráfico (`video/STORYBOARD.md`) da, para cada escena, sus tiempos y los identificadores de sus cifras.

Valores exactos de las cifras redondeadas en pantalla: viajes 2022-2025 +41,38 %; expediciones programadas 2022-2025 (mismas líneas) +1,40 %; viajeros oficiales 2023-2025 +25,31 %; kilómetros 2023-2025 +4,42 %; viajes 2024 frente a 2023 +15,69 %; peso de Bidai en 2025 9,37 %; enero-febrero de 2026 frente a 2020 +27,38 %; enero-junio de 2026 frente a 2025 +9,05 %; expediciones programadas 2026 frente a 2025 +2,89 %; viajes por expedición 17,23 (2021), 20,68, 22,99, 26,42 y 28,84 (2025); A3136 +75,19 % de viajes, 0,0 % de expediciones, +0,06 % de km y 58,58 viajes por expedición; líneas A31 +61,64 % de viajes, −0,09 % de expediciones y de 19,15 a 30,98 viajes por expedición.

## Herramientas y técnicas

- Python 3 con pandas y NumPy para el análisis, y `pdftotext` (poppler) para leer las memorias en PDF.
- Matplotlib para dibujar cada fotograma (4.890 en total) en un lienzo de 1920×1080. Las animaciones usan curvas de aceleración (ease-in-out, ease-out). El mapa usa las geometrías GeoJSON del servicio cartográfico de la Diputación.
- FFmpeg para codificar en H.264 y unir el audio. El render reparte los fotogramas entre 8 procesos.
- La música es un acorde lento en re menor, un pulso grave y una campanilla en cada cambio de escena, generados con NumPy. No usa muestras ni música de terceros, y queda baja (pico de −14 dBFS, media de −26 dBFS).
- Paleta oscura. Naranja para la demanda (viajes) y azul para la oferta (expediciones, kilómetros, flota). El par pasa una comprobación de contraste y de daltonismo sobre el fondo. Tipografía Avenir Next.

## Límites que el vídeo dice en pantalla

- Open Data Bizkaia publica los viajeros de 5 de las 6 concesiones. El total oficial de 2025, con las seis, es 37.468.893.
- Los ficheros cuentan viajes por tipo de título, incluidos billetes sencillos y menores de 6 años. Un viaje no es una persona distinta.
- Viajes por expedición programada no es ocupación: no hay datos de aforo, de horas punta ni por parada.
- Las expediciones programadas son las del horario de enero de cada año: no recogen los cambios de horario hechos durante el año.
- El salto de 2024 coincide con la llegada de Bidai. El descuento en Barik ya regía desde septiembre de 2022 y sigue en vigor en 2025 y 2026. Los datos no dicen cuánto pesan los descuentos en el crecimiento.

## Reproducir

Desde la raíz del repositorio:

```sh
uv run python pipeline/bus/run.py   # descarga, controles y numbers.json
JOBS=8 video/build.sh               # comprobación, subtítulos, música, render, montaje y hoja de contactos
```
