// Render .drawio files with draw.io's own viewer engine (viewer-static.min.js) -> PNG
// usage: node render_dv.js out_dir a.drawio b.drawio ...
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
(async () => {
  const [outDir, ...files] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  page.on('console', m => { if (m.type() === 'error') console.log('console:', m.text().slice(0, 200)); });
  for (const f of files) {
    const xml = fs.readFileSync(f, 'utf8');
    const pw = parseInt((xml.match(/pageWidth="(\d+)"/) || [0, 1200])[1]);
    const ph = parseInt((xml.match(/pageHeight="(\d+)"/) || [0, 800])[1]);
    await page.setViewportSize({ width: pw + 60, height: ph + 60 });
    const cfg = JSON.stringify({ xml, toolbar: '', nav: false, resize: false, lightbox: false, 'auto-fit': false, border: 10 });
    const html = `<!doctype html><html><head><meta charset="utf-8">
      <script>window.STENCIL_PATH='stencils';window.DRAW_MATH_URL='';</script>
      <style>body{margin:0;background:#fff}</style></head><body>
      <script src="file://${__dirname}/viewer-static.min.js"></script>
      <script src="file://${__dirname}/stencils.min.js"></script>
      <script>
        var d=document.createElement('div');d.id='d';d.className='mxgraph';d.style.background='#fff';
        d.setAttribute('data-mxgraph', ${JSON.stringify(cfg)});
        document.body.appendChild(d); GraphViewer.processElements();
      </script></body></html>`;
    const tmp = path.join(__dirname, '_dv.html');
    fs.writeFileSync(tmp, html);
    await page.goto('file://' + tmp);
    await page.waitForSelector('#d svg', { timeout: 15000 });
    await page.waitForTimeout(400);
    const el = await page.$('#d svg');
    const out = path.join(outDir, path.basename(f).replace('.drawio', '.png'));
    await el.screenshot({ path: out, omitBackground: false });
    console.log('rendered', out);
  }
  await browser.close();
})();
