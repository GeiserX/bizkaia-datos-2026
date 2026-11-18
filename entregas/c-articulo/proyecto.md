# Proyecto

**Autor:** Sergio Fernández Rubio
**Título:** La leche se va de Bizkaia; el caserío se queda
**Categoría:** (c) Investigación periodística basada en datos
**Formato:** artículo web (página abierta) y versión PDF
**Enlace a la página:** https://geiserx.github.io/bizkaia-datos-2026/articulo/
**Repositorio con el código y los datos derivados:** https://github.com/GeiserX/bizkaia-datos-2026

## De qué trata

Se repite que el caserío vizcaíno se vacía. Los datos abiertos de la Diputación dicen algo más preciso: entre los ejercicios 2021 y 2025 lo que cae es la leche. Las explotaciones de vacuno de leche del registro foral bajan de 78<!--rural.dairy_cattle_records.2021--> a 66<!--rural.dairy_cattle_records.2025--> (−15,4 %) y sus cabezas de 7.439 a 6.317 (−15,1 %), mientras el vacuno de carne pierde, en proporción, mucho menos: 66<!--art.beef_cattle_records.lost_2021_2025--> registros de 1.265 (−5,2 %), frente a 12<!--art.dairy_cattle_records.lost_2021_2025--> de 78<!--rural.dairy_cattle_records.2021--> en la leche. El pasto declarado no baja. Lo que queda se concentra en Karrantza, con el 71,2 % de las explotaciones y el 77,8 % de las cabezas en 2025.

La investigación responde además a la pregunta que sigue: si esas granjas desaparecen. Emparejando parcelas entre 2023 y 2025, de las 10<!--rural.transition_cattle_2023_2025.lost--> parcelas lecheras que se pueden seguir y dejan la leche, 7<!--rural.transition_cattle_2023_2025.relabelled--> siguen con bovino bajo otra etiqueta, 5<!--rural.transition_cattle_2023_2025.n_reetiquetada_carne--> de ellas como carne (7<!--rural.transition_cattle_2023_2025.relabelled--> de 12<!--art.transition_cattle_2023_2025.lost_incl_blank_exits--> si se cuentan como salidas los dos registros sin parcela de destino desconocido). Los nacimientos lo confirman por explotación: de las 13<!--art.births.cohort2023_fate_2025.below_threshold--> granjas lecheras de 2023 que bajan del umbral en 2025, 9<!--art.births.cohort2023_fate_2025.still_calving--> siguen registrando terneros. La mayoría de las explotaciones que dejan la etiqueta de leche sigue con ganado.

## Por qué es de interés público

- Corrige un tópico con datos: el problema no es un abandono general del campo, sino la salida de la leche, y eso pide otra respuesta pública.
- Muestra la dependencia de la producción lechera de un solo valle.
- Deja un método que la propia Diputación o cualquier periodista puede repetir cada año con tres ficheros del portal.

## Cómo usa los datos

- **Tres series de Open Data Bizkaia** (registro de explotaciones ganaderas, nacimientos de ganado y declaración de superficies) son la base del análisis.
- **Tres fuentes construidas de forma distinta bajan entre 2023 y 2025**, la ventana posterior al cambio de registro de 2023: el registro deduplicado (−5,7 % en registros, −11,8 % en cabezas), la leche producida según el Gobierno Vasco (−11,0 %) y los nacimientos con código REGA (explotaciones con 10 o más terneros Frisona: de 63<!--rural.births.dairy_proxy_farms.2023--> a 53<!--rural.births.dairy_proxy_farms.2025-->, −15,9 %).
- **Fuentes complementarias:** producción de leche del Gobierno Vasco (de 57,7 millones de litros en 2021 a 44,2 en 2025) y Censos Agrarios de Eustat e INE.
- **Seis gráficos** propios, en versión de pantalla e impresión.
- **Recuadro de metodología y límites:** deduplicación, cambio de registro del ejercicio 2023, reetiquetado frente a cierre (con su prueba de sensibilidad), registro frente a censo.
- **Resumen en euskera** («Laburpena») al principio del artículo.
- **Citas:** todas son declaraciones ya publicadas, con su medio y su fecha. El 8 de noviembre de 2026 pedimos declaraciones por escrito a ENBA Bizkaia, a EHNE Bizkaia y a la Diputación; ninguno respondió antes del cierre, el 17 de noviembre, así que el artículo no incluye entrevistas propias.
- **Trazabilidad:** cada cifra del texto se comprueba automáticamente contra el fichero de cifras generado por el programa, con su fuente y su definición; las cifras pequeñas o ambiguas llevan su identificador exacto en el texto fuente.

## Contenido de la entrega

1. Artículo (página web y PDF): `articulo.pdf`. El PDF completo va a continuación de esta hoja.
2. Informe técnico (datos, proceso, herramientas): `informe-tecnico.md`.
3. Capturas de pantalla de la página, en la carpeta `screens/`. Las genera `articulo/pdf.mjs` desde `articulo/index.html`, la misma página que se publica, tal como se ve en pantalla (tema oscuro):

| Fichero | Qué muestra |
|---|---|
| `desktop-portada.png` | Titular, entradilla, firma y resumen en euskera (escritorio, 1280 px) |
| `desktop-grafico-karrantza.png` | Gráfico 2: explotaciones de leche en Karrantza y en el resto de Bizkaia |
| `desktop-grafico-parcelas.png` | Gráfico 3: qué figura en 2025 en las parcelas que eran de leche en 2023 |
| `desktop-grafico-terneros.png` | Gráfico 4: terneros nacidos por raza, 2023-2025 |
| `desktop-metodologia.png` | Recuadro de metodología y límites, completo |
| `movil-portada.png` | Titular y entradilla en un móvil (390 px) |
| `movil-grafico-karrantza.png` | Gráfico 2 en un móvil: el gráfico se desplaza en horizontal |
