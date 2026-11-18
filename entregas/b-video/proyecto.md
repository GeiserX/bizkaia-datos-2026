# Más viajes, casi las mismas expediciones

Proyecto para la categoría (b), Narrativa audiovisual sustentada en datos. Reto de Periodismo de Datos 2026, Open Data Bizkaia. Autor: Sergio Fernández Rubio.

Vídeo de motion graphics y tipografía cinética, 2 min 43 s, 1920×1080. Archivo: `video.mp4`. Subtítulos en euskera: `video.eu.srt`.

Ver en línea: https://geiserx.github.io/bizkaia-datos-2026/video/
Repositorio con el código y los datos: https://github.com/GeiserX/bizkaia-datos-2026

## La historia

En 2025 los autobuses de Bizkaibus registraron 34.092.299 viajes en las cinco concesiones que publica Open Data Bizkaia; con las seis, el total oficial es 37.468.893. En las mismas líneas, los viajes crecieron un 41 % de 2022 a 2025, y las expediciones programadas en el horario de enero, un 1,4 %.

El vídeo cuenta esa diferencia en nueve escenas:

1. **El gancho.** La cifra de 2025 sube en pantalla, con el total oficial debajo. Luego, dos barras en la misma escala y con el mismo perímetro: los viajes y las expediciones programadas.
2. **La caída.** Abril de 2020, con el confinamiento: 201.981 viajes en todo el mes.
3. **La recuperación.** La serie mensual avanza hasta junio de 2026, con el total de cada año. En enero de 2024 llegan los títulos Bidai, y ese año los viajes suben un 16 %. El descuento del 50 % en Barik ya regía desde septiembre de 2022; se prorrogó sin interrupción, pasó al 40 % en julio de 2025 y sigue en vigor.
4. **El récord.** Octubre de 2025, con 3.309.908 viajes. No es solo la vuelta tras la pandemia: enero y febrero de 2026 superan en un 27 % a los mismos meses de 2020.
5. **La oferta.** Demanda y oferta con el mismo periodo y el mismo perímetro. De 2022 a 2025, en las 94 líneas con viajeros: viajes +41 %, expediciones programadas +1,4 %. De 2023 a 2025, en toda la red: viajeros +25 %, kilómetros recorridos +4,4 %. La flota pasó de 338 a 369 autobuses. Los viajes por expedición programada pasan de 17 en 2021 a 29 en 2025, y el vídeo aclara que no es ocupación.
6. **Una línea.** El mapa se acerca a la A3136 (Bilbao, Barakaldo, Santurtzi). Sus viajes crecen un 75 % de 2022 a 2025 sin cambios en sus expediciones programadas.
7. **Las líneas A31.** Las nueve líneas del grupo suman un 62 % más de viajes con un 0,1 % menos de expediciones programadas.
8. **Qué significa.** Lo que los datos dicen y lo que no dicen, y una pregunta para 2026: ese año las expediciones programadas crecen un 2,9 % y los viajes del primer semestre un 9,1 %. ¿Crecerá la oferta al ritmo de los viajes?
9. **Créditos.** Conjuntos de datos con su título en el portal, fuentes complementarias, herramientas y autor.

## Fotogramas

Fotogramas sacados del vídeo final, sin retocar.

| Archivo | Qué se ve |
|---|---|
| `contact-sheet.png` | Hoja de contactos: un fotograma de cada momento del vídeo, en orden. |
| `fotogramas/01-gancho.png` | El gancho (0:07): la cifra de 2025 y las dos barras, viajes y expediciones programadas. |
| `fotogramas/04-recuperacion.png` | La recuperación (0:46): la serie mensual, la llegada de Bidai y los descuentos en Barik. |
| `fotogramas/06-oferta.png` | La oferta (1:14): demanda y oferta con el mismo periodo y el mismo perímetro. |
| `fotogramas/08-a3136.png` | Una línea (1:43): el mapa de la A3136 y sus cifras. |

## Por qué así

- **Una sola idea que se repite.** Naranja es demanda y azul es oferta, en todas las escenas. Quien ve el vídeo aprende el código en los primeros diez segundos.
- **Comparaciones justas.** Dos barras en la misma escala cubren siempre el mismo periodo y las mismas líneas. La flota, cuyo periodo es otro, aparece como dato aparte.
- **Cifras con su límite al lado.** Cada vez que aparece una cifra fácil de malinterpretar, el límite sale en la misma pantalla: 5 de 6 concesiones, se cuentan viajes y no personas, las expediciones son las del horario de enero, viajes por expedición no es ocupación.
- **Cifras para leer, no para copiar.** En pantalla, porcentajes enteros o con un decimal. Los valores exactos están en el informe técnico.
- **Fuente en cada escena.** Cada pantalla con datos lleva su fuente abajo a la izquierda.
- **Sin voz, con música propia.** El texto en pantalla cuenta la historia a su ritmo, y los subtítulos en euskera se pueden leer a menos de 17 caracteres por segundo. La música se genera por código y queda baja para no competir con la lectura.

## Datos

Open Data Bizkaia: «Bizkaibus - Líneas, paradas, horarios y otra información de interés» (personas viajeras por tipo de título), «Bizkaibus - Expediciones y Refuerzos» (expediciones y refuerzos planificados) e «Información geográfica de rutas y paradas de Bizkaibus». Como complemento, las memorias Bizkaibus 2024 y 2025 de la Diputación. El detalle, el proceso y las herramientas están en `informe-tecnico.md`.

```sh
uv run python pipeline/bus/run.py   # descarga, controles y numbers.json
JOBS=8 video/build.sh               # comprobación, subtítulos, música, render, montaje y hoja de contactos
```
