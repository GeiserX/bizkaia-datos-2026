// Imprime articulo/index.html a PDF A4 (hoja de estilo de impresión, tema claro) y hace las capturas de pantalla
// de la entrega en entregas/c-articulo/screens/ (escritorio a 1280 px y móvil a 390 px, tal como se ve la página).
//   node articulo/pdf.mjs
// Necesita Playwright: `npm install playwright` en la raíz, o la variable PLAYWRIGHT_DIR con su node_modules.
import { createRequire } from "node:module";
import fs from "node:fs";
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

  // Capturas de pantalla. Cada una sitúa arriba un punto del artículo y fotografía la ventana; la del recuadro de
  // metodología fotografía el recuadro entero.
  const screens = path.join(root, "entregas/c-articulo/screens");
  fs.mkdirSync(screens, { recursive: true });
  const top = (sel, text) => async (p) => {
    const el = text ? p.locator(sel, { hasText: text }).first() : p.locator(sel).first();
    await el.evaluate((e) => window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 16));
  };
  const shots = [
    ["desktop", { width: 1280, height: 900 }, 1, [
      ["desktop-portada.png", null],
      ["desktop-grafico-terneros.png", top("h2", "Los terneros lo confirman")],
      ["desktop-grafico-karrantza.png", top("h2", "Karrantza, el último valle lechero")],
      ["desktop-grafico-parcelas.png", top("h2", "Dejan la leche, no el ganado")],
      ["desktop-metodologia.png", "aside.metodo >> nth=1"],
    ]],
    ["mobile", { width: 390, height: 844 }, 2, [
      ["movil-portada.png", null],
      ["movil-grafico-karrantza.png", top("h2", "Karrantza, el último valle lechero")],
    ]],
  ];
  for (const [, viewport, scale, list] of shots) {
    const p = await browser.newPage({ colorScheme: "dark", viewport, deviceScaleFactor: scale, isMobile: scale > 1 });
    await p.goto(url);
    for (const [name, how] of list) {
      const file = path.join(screens, name);
      if (typeof how === "string") {
        await p.locator(how).screenshot({ path: file });
      } else {
        await p.evaluate(() => window.scrollTo(0, 0));
        if (how) await how(p);
        await p.screenshot({ path: file });
      }
      console.log("captura:", path.relative(root, file));
    }
    await p.close();
  }
} finally {
  await browser.close();
}
