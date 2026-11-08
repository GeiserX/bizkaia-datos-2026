// Imprime articulo/index.html a PDF A4 (hoja de estilo de impresión, tema claro) y hace capturas de control.
//   node articulo/pdf.mjs
// Necesita Playwright: `npm install playwright` en la raíz, o la variable PLAYWRIGHT_DIR con su node_modules.
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const pwDir = process.env.PLAYWRIGHT_DIR || path.join(root, "node_modules");
const require = createRequire(path.join(pwDir, "noop.js"));
const { chromium } = require("playwright");

const url = "file://" + path.join(here, "index.html");
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ colorScheme: "dark", viewport: { width: 1100, height: 1400 } });
  await page.goto(url);
  await page.emulateMedia({ media: "print", colorScheme: "light" });
  const out = path.join(root, "entregas/c-articulo/articulo.pdf");
  await page.pdf({
    path: out, format: "A4", printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: true,
    headerTemplate: "<span></span>",
    footerTemplate: '<div style="font:8px Helvetica,Arial,sans-serif;color:#666;width:100%;text-align:center">La leche se va de Bizkaia; el caserío se queda · <span class="pageNumber"></span>/<span class="totalPages"></span></div>',
  });
  console.log("PDF:", out);
} finally {
  await browser.close();
}
