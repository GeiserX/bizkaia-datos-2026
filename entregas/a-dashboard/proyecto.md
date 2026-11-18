# Más viajes, casi el mismo horario

**Categoría:** (a) Visualización de datos
**Autor:** Sergio Fernández Rubio
**Panel:** https://geiserx.github.io/bizkaia-datos-2026/panel/
**Repositorio:** https://github.com/GeiserX/bizkaia-datos-2026

## Descripción

Entre 2022 y 2025, los viajes en las cinco concesiones de Bizkaibus que publica Open Data Bizkaia crecieron un 41,4 %, mientras que las expediciones programadas de esas mismas líneas solo subieron un 1,4 %. La subida va más allá de la recuperación tras la pandemia, porque enero y febrero de 2026 suman un 27,4 % más de viajes que los de 2020, los últimos meses antes del confinamiento. El mayor salto de esos tres años, un 15,7 %, llegó en 2024, el año en que Bizkaibus se sumó a los títulos Bidai. La rebaja del 50 % en los títulos Barik no lo explica, porque ya se aplicaba desde septiembre de 2022. Este panel interactivo cuenta esa diferencia con los datos de viajeros, expediciones y rutas de Open Data Bizkaia:
- **¿Y tu línea?** Busca tu línea o tu municipio y la ves en un mapa coloreado por viajes por expedición programada (con un selector de año que se puede reproducir) o por cambio de viajes de 2022 a 2025. La ficha dice en qué puesto queda la línea frente a las demás.
- **Por título.** Sigue mes a mes con qué título se viaja, con la llegada de Bidai y los periodos de rebaja de Barik marcados.
- **Por línea.** Compara cada línea en un gráfico de dispersión, en los grupos de líneas, en un mapa de calor con toda la red año a año y en una tabla ordenable.
- **De dónde sale cada cifra.** Al pulsar una cifra se ven su definición y su fuente.

El panel separa lo programado de lo recorrido (los kilómetros de las memorias de Bizkaibus), avisa de que ODB publica 5 de las 6 concesiones y de que viajes por expedición no es ocupación. Recoge también, como testimonios de prensa y no como datos, las quejas de usuarios por retrasos y autobuses llenos, y dice lo que los datos no permiten saber. Está en castellano y euskera, funciona en el móvil y con teclado, y todas sus tablas se pueden descargar.

## Capturas

Todas están en https://github.com/GeiserX/bizkaia-datos-2026/tree/main/entregas/a-dashboard/screens, en tema oscuro:

| Fichero | Qué muestra |
|---|---|
| `desktop-hero.png` | Titular, entradilla y cifras clave (escritorio, 1440 px) |
| `desktop-full.png` | Página completa en escritorio |
| `desktop-popover.png` | Ventana de fuente al pulsar una cifra |
| `desktop-popover-context.png` | La entradilla con la ventana de fuente abierta, de cerca |
| `desktop-meses-reproduciendo.png` | Viajes al mes durante la reproducción animada |
| `desktop-titulos.png` | Viajes por título, con la llegada de Bidai y los periodos de rebaja de Barik |
| `desktop-titulos-pct.png` | Peso de cada título, en porcentaje |
| `desktop-tu-linea-sestao.png` | «¿Y tu línea?»: búsqueda de Sestao, mapa ampliado y ficha de la A3136 |
| `desktop-mapa-2021.png` | El mismo mapa con el año 2021 |
| `desktop-mapa-cambio.png` | El mapa coloreado por cambio de viajes de 2022 a 2025 |
| `desktop-puntos-a31.png` | Gráfico de dispersión con el grupo A31 resaltado, grupos de líneas y bloque A31 |
| `desktop-red.png` | Mapa de calor: todas las líneas, año a año |
| `desktop-contexto.png` | «Lo que cuentan los usuarios» y «Lo que no sabemos» |
| `desktop-metodo.png` | «Cómo lo hemos contado», descargas y fuentes |
| `desktop-euskara.png` | Vista en euskera |
| `movil-390-hero.png` | Inicio en el móvil (390 px) |
| `movil-390-tu-linea.png` | Mapa y ficha de línea en el móvil |
| `movil-390-full.png` | Página completa en el móvil |

## Documentación

- **Informe técnico.** Datos, proceso y herramientas en https://github.com/GeiserX/bizkaia-datos-2026/blob/main/entregas/a-dashboard/informe-tecnico.md.
- **Programa de datos.** Está en https://github.com/GeiserX/bizkaia-datos-2026/tree/main/pipeline/bus. Cada cifra, con su definición y su fuente, está en https://github.com/GeiserX/bizkaia-datos-2026/blob/main/data/derived/bus/numbers.json; el anexo del informe técnico enlaza cada cifra de esta ficha con su entrada.
