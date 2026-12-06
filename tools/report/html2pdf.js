// Print an HTML file to an A4 PDF with Playwright/Chromium.  usage: node tools/report/html2pdf.js in.html out.pdf
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const [inp, out] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + path.resolve(inp), { waitUntil: 'load' });
  await p.pdf({ path: out, format: 'A4', printBackground: true, margin: { top: '16mm', bottom: '16mm', left: '15mm', right: '15mm' },
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;font-family:serif;color:#666"><span class="pageNumber"></span> / <span class="totalPages"></span></div>' });
  await b.close(); console.log('pdf', out);
})();
