# Informe técnico

**Proyecto:** «La leche se va de Bizkaia; el caserío se queda»
**Categoría:** (c) Investigación periodística basada en datos
**Reto de Periodismo de Datos 2026, Open Data Bizkaia** (Base 6.3: datos empleados, procedencia y acceso; proceso de trabajo; herramientas y técnicas)

## 1. Datos empleados

### 1.1 Datos principales: Open Data Bizkaia (Base 1.1)

Todos los ficheros se descargan del portal https://www.opendatabizkaia.eus (CKAN). Cada recurso queda fijado por su identificador; el programa consulta antes la API `package_show` del conjunto y se detiene si un recurso ha desaparecido, ha cambiado de nombre o no coincide en tamaño con lo que declara el portal.

**Conjunto `explotaciones-ganaderas`** (https://www.opendatabizkaia.eus/es/dataset/explotaciones-ganaderas)

| Fichero | Ejercicio | Identificador del recurso |
|---|---|---|
| Registro de explotaciones ganaderas, `DFBExplotacionesGanaderas_20221128.csv` | 2021 | `1eda651a-d84b-44c8-9feb-489ca987dde7` |
| Registro, `DFBExplotacionesGanaderas_20230130.csv` | 2022 | `9fd9ee9d-3cbf-4cf8-af19-8211522b3dbc` |
| Registro, `DFBExplotacionesGanaderas_20240130.csv` | 2023 | `5e8ba349-5c96-4f9f-aea5-2c66d7254db4` |
| Registro, `DFBExplotacionesGanaderas_20250130.csv` | 2024 | `eb3e2788-5866-4c10-808f-5307e58566ef` |
| Registro, `DFBExplotacionesGanaderas_20260130.csv` | 2025 | `17485c6f-83c8-4f7d-922c-d0a1272f37c4` |
| Nacimientos de ganado, `DFBNacimientosGanado_20250529.csv` | 2023 | `3a88be53-a787-4c33-ad70-c2ac11fa7721` |
| Nacimientos de ganado, `DFBNacimientosGanado_20250529.csv` (mismo nombre que el anterior) | 2024 | `1ee93017-6677-4423-b671-0a1d87ea801f` |
| Nacimientos de ganado, `DFBNacimientosGanado_20260215.csv` | 2025 | `55d8841b-a394-4f0b-b43f-cef8626c6d20` |

**Conjunto `declaracion-superficies`** (https://www.opendatabizkaia.eus/es/dataset/declaracion-superficies)

| Fichero | Ejercicio | Identificador del recurso |
|---|---|---|
| `DFBDeclaracionSuperficies_20220819.csv` | 2021 | `68bec265-8f0a-4d5e-8474-1f3165b0e127` |
| `DFBDeclaracionSuperficies_20230201.csv` | 2022 | `c8189df1-d5de-4424-b155-4b902e16112b` |
| `DFBDeclaracionSuperficies_20240209.csv` | 2023 | `b5cfe68c-3643-453d-8d30-b68c5c13eb08` |
| `DFBDeclaracionSuperficies_20250130.csv` | 2024 | `ad870e4b-8643-4322-ba40-847eec2a68a6` |
| `DFBDeclaracionSuperficies_20260127.csv` | 2025 | `9f8e9782-9b77-404d-8c50-47defd93993f` |

Cada fichero del registro se llama por su fecha de extracción, un año después del ejercicio que describe. El año se toma siempre de la columna `EJERCICIO`, nunca del nombre.

### 1.2 Datos complementarios (otras fuentes públicas, solo como complemento)

- **Gobierno Vasco**, Departamento de Alimentación, Desarrollo Rural, Agricultura y Pesca: «Producción y destino de la leche de ganado bovino de la C.A. de Euskadi», en miles de litros, 2009-2025. Página del año 2025: https://www.euskadi.eus/bovino-efectivos-producciones-ganaderas/web01-a2estadi/es/ (fichero «Producción de leche bovino de la CAE por destino según Territorio Histórico», https://www.nasdap.net/estadisticas/datos/Bov_producleche_25.csv). Años anteriores: https://www.euskadi.eus/estadistica/produccion-y-destino-de-la-leche-de-ganado-bovino-de-la-c-a-de-euskadi/web01-a3estaee/es/. Ficheros anuales: `https://www.nasdap.net/estadisticas/datos/Bov_producleche_AA.csv` (AA = 09 a 25).
- **Eustat**, Censo Agrario 1989, 1999 y 2009, ganado bovino por tipo: https://www.eustat.eus/bankupx/Resources/PX/Databases/DB/PX_102141_cca_gan01.px
- **INE**, Censo Agrario 2020, tabla 52057 «Explotaciones ganaderas por tipo de ganado y OTE»: https://www.ine.es/jaxi/files/tpx/es/px/52057.px

En el fichero de cifras, las cifras de estas fuentes llevan identificadores `rural.ext.*` y su procedencia empieza por `EXTERNO:`, para que nunca se confundan con los datos del portal.

### 1.3 Publicaciones citadas como contexto

Prensa y análisis sectoriales enlazados en la lista de fuentes del artículo (Ferias y Mercados, Radio Nervión, elDiario.es, Agronews Castilla y León, Deia). Solo se usan para contexto y para citas textuales publicadas; ninguna cifra del análisis procede de ellas. El 8 de noviembre de 2026 pedimos declaraciones por escrito a ENBA Bizkaia (bizkaia@enba.eus), a EHNE Bizkaia (bizkaia@ehnebizkaia.eus) y al Departamento de Medio Natural y Agricultura de la Diputación Foral de Bizkaia, a través de su área de prensa (bizkaimedia@bizkaia.eus) y con copia al Servicio de Ganadería. Ninguno respondió antes del cierre, el 17 de noviembre de 2026. No pudimos escribir a la S.A.T. Valle de Karrantza porque no tiene una dirección de contacto pública. Por eso el artículo no incluye entrevistas propias: todas las citas son declaraciones ya publicadas, con su medio y su fecha.

## 2. Proceso de trabajo

### 2.1 Obtención

`pipeline/rural/download.py` descarga cada fichero desde su origen, guarda una copia local y anota en `data/raw/MANIFEST.tsv` la ruta, el conjunto, el recurso, la URL, la fecha de descarga, la huella sha256 y el tamaño. Una segunda ejecución no vuelve a descargar ni añade filas; si un fichero local cambia después de descargarse, la huella deja de coincidir y el programa se detiene.

### 2.2 Selección

- **Registro ganadero:** vacuno de leche = especie bovina con calificación zootécnica «Reproducción para producción de leche»; se comparan con vacuno de carne, todo el bovino, ovino de leche y ovino de carne.
- **Nacimientos:** solo animales nacidos en el año del ejercicio y un registro por identificador de animal. Indicador lechero independiente: explotaciones (código REGA) con 10 o más terneros de raza Frisona en el año.
- **Superficies:** las etiquetas de cultivo de pasto, pradera y forrajeras de prado se agrupan por palabras clave; el mapa completo de etiquetas a grupos está en `data/derived/rural/superficies_labels.csv`.

### 2.3 Análisis

1. **Deduplicación del registro.** El registro no trae identificador de explotación y repite cada explotación por forma de cría y por parcela, con el censo completo en cada copia. Un registro de explotación es una combinación única de (código de municipio, ejercicio, tipo, especie, autoconsumo, capacidad, calificación, sostenibilidad, sistema, censo, fecha de censo). Una segunda clave que conserva la parcela da el techo de la cifra.
2. **Series 2021-2025** de registros y cabezas por orientación y por municipio, y peso de Karrantza.
3. **Emparejamiento por parcela** entre los ejercicios 2023 y 2025: para cada parcela que era de leche en 2023, qué figura en ella en 2025 (sigue de leche, se reetiqueta como carne, mixta o recría, o sale del registro). Las filas sin parcela se descartan para no emparejar explotaciones distintas de un mismo municipio. Prueba de sensibilidad (`articulo/cifras.py`): el descarte deja fuera 5 registros de vacuno de leche de 2023; 3 son de Muskiz, que sigue siendo lechero en 2025, y 2 (Bermeo y Ortuella) dejan la leche con destino desconocido. Contados como salidas, las parcelas reetiquetadas pasan de 7 de 10 a 7 de 12. Se contrasta además por explotación con los nacimientos (código REGA): de las 63 explotaciones con 10 o más terneros Frisona en 2023, 13 quedan por debajo del umbral en 2025, y 9 de ellas siguen registrando nacimientos.
4. **Contraste con los nacimientos**, siempre en la misma ventana 2023-2025 (la serie de nacimientos empieza en 2023): registro lechero −5,7 % en registros y −11,8 % en cabezas, leche producida −11,0 %, indicador de nacimientos −15,9 %. Además: explotaciones lecheras según los terneros Frisona, cuota de terneros cruzados en las explotaciones lecheras de 2023 y destino de esas explotaciones en 2025; terneros de razas Terreña, Monchina, Pirenaica y Betizu.
5. **Contexto largo** con la producción de leche del Gobierno Vasco y los Censos Agrarios.

### 2.4 Controles de calidad

Cada trampa encontrada en los datos es una comprobación que detiene el programa:

- cambio de cabecera o de número de columnas entre ficheros;
- ejercicio del fichero distinto del esperado, incluido el caso de los dos ficheros de nacimientos con el mismo nombre;
- separador de miles con punto en campos enteros o decimales con coma (y en los CSV del Gobierno Vasco, cuyo formato cambia en 2013);
- sumas de destinos de la leche que no cuadran con el total;
- unidad distinta de «miles de litros»;
- nacimientos registrados con retraso: la proporción de terneros nacidos en el último trimestre debe ser estable entre años (en ovino no lo es, y por eso no se usan series de corderos);
- aparición del campo de capacidad del bovino en el ejercicio 2023, que señala el cambio de forma de registrar;
- huella sha256 de cada fichero bruto frente al manifiesto.

**Control negativo.** Antes de calcular, el programa alimenta cada comprobación con entradas rotas a propósito (miles con punto, cabecera cambiada, fichero de un ejercicio en el hueco de otro, fichero alterado tras la descarga, sumas que no cuadran). Si alguna comprobación acepta una entrada rota, el programa se detiene. Así se demuestra que los controles pueden fallar.

### 2.5 Trazabilidad de cada cifra

Toda cifra que aparece en el artículo o en sus gráficos es una entrada de `data/derived/rural/numbers.json` o de `articulo/numbers.json`, con identificador, valor, unidad, definición, conjunto de datos de origen, programa que la calcula y advertencias. El segundo fichero lo genera `articulo/cifras.py` con las comparaciones propias del artículo (variaciones 2023-2025, la prueba de sensibilidad del emparejamiento, el reparto por municipios), calculadas desde el primero o desde el registro bruto con el mismo lector del programa principal. `articulo/build.py` recorre el texto, busca cada número en esos ficheros y escribe la tabla `articulo/trazabilidad.csv` (cifra, línea, identificadores). Para que una cifra pequeña no encuentre por casualidad un identificador ajeno, todo entero menor que 100 y toda cifra cuyo valor coincide con más de un identificador lleva en el texto fuente su identificador exacto en un comentario (`47<!--rural.karrantza_dairy_records.2025-->`); el programa comprueba que existe y que su valor es el escrito, y quita el comentario al generar la página. Si un número no tiene origen, o si aparece una afirmación vetada (por ejemplo, hablar de cierres cuando los datos muestran cambios de orientación), el programa se detiene. También tiene su control negativo: un texto con cifras inventadas debe fallar.

### 2.6 Límites conocidos

- Sin identificador de explotación, dos explotaciones distintas de un mismo municipio con el mismo censo y la misma fecha de censo contarían como una.
- El censo del registro es todo el bovino de la explotación, terneros y novillas incluidos: el artículo habla de «cabezas», no de vacas.
- El registro foral, el Censo Agrario y la estadística de leche del Gobierno Vasco miden cosas distintas; se comparan en dirección, no en nivel.
- La agrupación de razas autóctonas es una decisión editorial, no una lista oficial.
- El emparejamiento por parcela sigue terrenos, no titulares: una parcela reetiquetada como carne puede ser del mismo ganadero o de otro que la ha arrendado o comprado. Una explotación que cambia de parcela, o a la que se le rellena la parcela después de 2023, aparece como una pérdida y un alta: por eso no se interpretan las altas (3 de las 5 de vacuno y 7 de las 9 de ovino están en municipios que en 2023 tenían filas de leche sin parcela).
- Descartar las filas sin parcela sesga el emparejamiento contra las salidas, porque deja fuera registros que desaparecen; la prueba de sensibilidad del punto 3 de 2.3 da la cota prudente (7 de 12).
- El salto del ejercicio 2022 al 2023 (de 80 a 70 registros) coincide con el cambio de forma de registrar y no se puede separar de él con los datos publicados.

## 3. Herramientas y técnicas

- **Python 3** con **uv** (entorno reproducible con `uv.lock`), **pandas** y **numpy** para el análisis, **requests** para las descargas y **matplotlib** para los gráficos.
- **API CKAN** de Open Data Bizkaia (`package_show`) para localizar y validar los recursos.
- Un lector propio de ficheros **PC-Axis** (`.px`) para las tablas de Eustat y del INE, sin dependencias adicionales.
- **Chromium** controlado con **Playwright** para imprimir la versión PDF desde la página web y hacer las capturas de pantalla.
- Paleta de colores comprobada para daltonismo y contraste; versión oscura para pantalla y clara para impresión.

### Cómo reproducirlo

```sh
uv run python pipeline/rural/run.py      # descarga, controles y fichero de cifras
uv run python articulo/cifras.py         # cifras propias del artículo (articulo/numbers.json)
uv run python articulo/charts.py         # gráficos (oscuro y claro)
uv run python articulo/build.py          # comprobación de cifras y página web
node articulo/pdf.mjs                    # PDF A4 y capturas de pantalla
```

## 4. Ficheros entregados

- `articulo/articulo.md`: texto fuente del artículo (con las etiquetas de identificador).
- `articulo/numbers.json` y `articulo/trazabilidad.csv`: cifras propias del artículo y tabla de trazabilidad de cada número.
- `articulo/index.html`: página web autocontenida (tema oscuro, hoja de impresión clara).
- `entregas/c-articulo/articulo.pdf`: versión para imprimir, A4.
- `entregas/c-articulo/screens/`: capturas de pantalla de la página, en escritorio y en móvil.
- `articulo/fig/`: los seis gráficos, en versión oscura y clara.
- `data/derived/rural/`: fichero de cifras y tablas derivadas (solo agregados; sin códigos REGA, identificadores de animales ni datos personales).
