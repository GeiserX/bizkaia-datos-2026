# Bizkaibus y la leche de Bizkaia, contados con datos abiertos

Tres proyectos de periodismo de datos para el Reto de Periodismo de Datos 2026 de Open Data Bizkaia. Cada cifra que aparece en ellos sale de un programa de este repositorio que descarga los datos de la fuente, los limpia y los comprueba.

Web: https://geiserx.github.io/bizkaia-datos-2026/

| Proyecto | Categoría | Dónde |
|---|---|---|
| **Más viajes, casi el mismo horario**. Panel interactivo sobre los viajes y las expediciones de Bizkaibus, de 2020 a 2026 | (a) Visualización de datos | [panel](https://geiserx.github.io/bizkaia-datos-2026/panel/) · `site/dashboard/` |
| **Más viajes, casi las mismas expediciones**. Vídeo de 2 min 43 s | (b) Narrativa audiovisual | [vídeo](https://geiserx.github.io/bizkaia-datos-2026/video/) · `video/`, `entregas/b-video/` |
| **La leche se va de Bizkaia; el caserío se queda**. Investigación sobre el vacuno de leche | (c) Investigación periodística | [artículo](https://geiserx.github.io/bizkaia-datos-2026/articulo/) · `articulo/`, `entregas/c-articulo/articulo.pdf` |

## Cómo se reproducen las cifras

Hace falta Python 3.11 o superior y [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run python pipeline/bus/run.py      # Bizkaibus: viajes, expediciones, mapa
uv run python pipeline/rural/run.py    # registro ganadero, nacimientos, superficies
```

Cada programa descarga los datos de https://www.opendatabizkaia.eus y anota cada descarga en [`data/raw/MANIFEST.tsv`](data/raw/MANIFEST.tsv), con su dirección, su fecha y su huella sha256. Luego escribe en `data/derived/<historia>/numbers.json` todas las cifras que usan los proyectos. Cada cifra lleva su definición, sus conjuntos de datos y el programa que la calcula.

Los programas se paran si encuentran una trampa conocida de los datos, como los puntos de miles leídos como decimales, una extracción publicada dos veces o una cabecera que cambia de un año a otro. Los detalles están en [`pipeline/bus/README.md`](pipeline/bus/README.md) y [`pipeline/rural/README.md`](pipeline/rural/README.md).

Cada proyecto tiene su informe técnico con los conjuntos de datos, las fuentes complementarias, el proceso y las herramientas: [panel](entregas/a-dashboard/informe-tecnico.md), [vídeo](entregas/b-video/informe-tecnico.md) y [artículo](entregas/c-articulo/informe-tecnico.md).

## Estructura

```
pipeline/      descarga, limpieza, comprobaciones y cálculo (Python)
data/derived/  tablas y cifras derivadas, listas para los gráficos
site/dashboard panel interactivo (HTML, CSS, JavaScript y d3; sin compilación)
video/         guion (STORYBOARD.md) y el programa que dibuja el vídeo fotograma a fotograma
articulo/      texto, gráficos y la página web del artículo
entregas/      lo que se presenta: vídeo, PDF, informes técnicos y fichas de proyecto
pages/         portada y página del vídeo de la web
```

## Herramientas y descuentos útiles

Si quieres ejecutar el pipeline o publicar los paneles por tu cuenta:

- **[Hostinger VPS](https://www.hostinger.com/vps-hosting?REFERRALCODE=ZETQINFOOMAB)** — un servidor Linux donde ejecutar el pipeline y publicar los paneles; **hasta un 20 % de descuento** en tu primer plan de 12 meses o más para nuevos clientes (código `ZETQINFOOMAB`).
- **[Railway](https://railway.com?referralCode=QfZlHJ)** — para publicar los paneles sin mantener un servidor; **20 $ de crédito** al pasar a un plan de pago.
- **[CashPilot](https://github.com/GeiserX/CashPilot)** — otro proyecto del mismo autor: un panel autoalojado que pone a trabajar el hardware que tienes parado en casa.
- Más herramientas y descuentos de los proyectos de GeiserX: **[geiserx.github.io/referrals](https://geiserx.github.io/referrals/)**.

<sub>Algunos enlaces anteriores pueden ser enlaces de afiliado: si los usas, el autor puede recibir una pequeña comisión sin coste extra para ti, lo que ayuda a mantener este proyecto. Apoyo directo: [GitHub Sponsors](https://github.com/sponsors/geiserx) · [Buy Me a Coffee](https://www.buymeacoffee.com/geiser).</sub>

## Fuentes y licencias

Fuente de los datos: www.opendatabizkaia.eus (Diputación Foral de Bizkaia, licencia CC BY 4.0). Como complemento se usan las memorias anuales de Bizkaibus, Eustat, el INE y la estadística lechera del Gobierno Vasco; cada proyecto las cita donde las usa.

- Código: licencia MIT ([LICENSE](LICENSE)).
- Textos, gráficos, panel y vídeo: Creative Commons Atribución 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/deed.es
- d3 7.9.0 se incluye en `site/dashboard/vendor/` con su propia licencia (ISC).

Autor: Sergio Fernández Rubio.
