#!/bin/sh
# Adjuntos de eBizkaia de la entrega (c): «Proyecto» (la hoja de proyecto seguida del artículo completo en PDF)
# e «Informe técnico». Antes: articulo/build.py y articulo/pdf.mjs (artículo, PDF y capturas).
#   sh entregas/c-articulo/filing.sh
set -eu
cd "$(dirname "$0")/../.."
uv run tools/filing_pdf.py entregas/c-articulo \
  --title "La leche se va de Bizkaia; el caserío se queda" \
  --category "(c) Investigación periodística basada en datos" \
  --live-url https://geiserx.github.io/bizkaia-datos-2026/articulo/
out=entregas/c-articulo/filing
pdfunite "$out/proyecto.pdf" entregas/c-articulo/articulo.pdf "$out/proyecto-completo.pdf"
mv "$out/proyecto-completo.pdf" "$out/proyecto.pdf"
for f in "$out/proyecto.pdf" "$out/informe-tecnico.pdf"; do
  pages=$(pdfinfo "$f" | awk '/^Pages:/ {print $2}')
  size=$(wc -c < "$f" | tr -d ' ')
  echo "$f: $pages páginas, $size bytes"
  [ "$size" -lt 10000000 ] || { echo "$f pasa de 10 MB" >&2; exit 1; }
done
