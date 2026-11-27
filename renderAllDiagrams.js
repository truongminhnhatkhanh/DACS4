const puppeteer = require('puppeteer-core');
const fs = require('fs');
const path = require('path');

const DIAGRAMS = [
  { file: 'Figure_1_Bieu_do_Use_case.drawio', out: 'Figure_1_Bieu_do_Use_case.png' },
  { file: 'Figure_2_Bieu_do_lop.drawio', out: 'Figure_2_Bieu_do_lop.png' },
  { file: 'Figure_3_Bieu_do_hoat_dong_Dang_bai_kiem_duyet_AI.drawio', out: 'Figure_3_Bieu_do_hoat_dong_Dang_bai_kiem_duyet_AI.png' },
  { file: 'Figure_4_Bieu_do_hoat_dong_Khoi_phuc_tai_khoan.drawio', out: 'Figure_4_Bieu_do_hoat_dong_Khoi_phuc_tai_khoan.png' },
  { file: 'Figure_5_Bieu_do_hoat_dong_Quet_an_toan_AI_Safety_Shield.drawio', out: 'Figure_5_Bieu_do_hoat_dong_Quet_an_toan_AI_Safety_Shield.png' },
  { file: 'Figure_6_Bieu_do_tuan_tu_Dang_bai_kiem_duyet_AI.drawio', out: 'Figure_6_Bieu_do_tuan_tu_Dang_bai_kiem_duyet_AI.png' },
  { file: 'Figure_7_Bieu_do_tuan_tu_Chat_1_1_Realtime_Safety_Shield.drawio', out: 'Figure_7_Bieu_do_tuan_tu_Chat_1_1_Realtime_Safety_Shield.png' },
  { file: 'Figure_8_Bieu_do_tuan_tu_Khoi_phuc_tai_khoan.drawio', out: 'Figure_8_Bieu_do_tuan_tu_Khoi_phuc_tai_khoan.png' },
  { file: 'Figure_8_1_Bieu_do_tuan_tu_Tam_su_cung_Tro_ly_AI.drawio', out: 'Figure_8_1_Bieu_do_tuan_tu_Tam_su_cung_Tro_ly_AI.png' },
  { file: 'Figure_8_2_Bieu_do_tuan_tu_Theo_doi_cam_xuc_Tu_cham_soc.drawio', out: 'Figure_8_2_Bieu_do_tuan_tu_Theo_doi_cam_xuc_Tu_cham_soc.png' },
  { file: 'Figure_9_So_do_co_so_du_lieu_ERD.drawio', out: 'Figure_9_So_do_co_so_du_lieu_ERD.png' }
];

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

async function renderAll() {
  const outDir = path.resolve('docs/rendered_diagrams');
  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
  }

  const viewerJs = fs.readFileSync(path.resolve('viewer-static.min.js'), 'utf8');

  console.log('Launching headless Chrome...');
  const browser = await puppeteer.launch({
    executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 2200, height: 1600, deviceScaleFactor: 2 });

  for (const item of DIAGRAMS) {
    const drawioPath = path.resolve('docs', item.file);
    if (!fs.existsSync(drawioPath)) {
      console.warn(`[WARN] Not found: ${drawioPath}`);
      continue;
    }

    const xmlContent = fs.readFileSync(drawioPath, 'utf8');
    const config = JSON.stringify({
      highlight: '#0000ff',
      nav: false,
      resize: true,
      xml: xmlContent
    });

    const html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { margin: 0; padding: 25px; background: white; font-family: sans-serif; }
  </style>
</head>
<body>
  <div id="container" class="mxgraph" data-mxgraph="${escapeHtml(config)}"></div>
  <script>${viewerJs}</script>
</body>
</html>`;

    console.log(`Rendering ${item.file}...`);
    await page.setContent(html, { waitUntil: 'load' });
    try {
      await page.waitForSelector('svg', { timeout: 6000 });
      await new Promise(r => setTimeout(r, 600)); // allow render completion
      const svg = await page.$('svg');
      if (svg) {
        const outPath = path.join(outDir, item.out);
        await svg.screenshot({ path: outPath });
        console.log(` [OK] Saved -> ${item.out}`);
      } else {
        console.error(` [FAIL] No SVG handle for ${item.file}`);
      }
    } catch (e) {
      console.error(` [ERROR] rendering ${item.file}:`, e.message);
    }
  }

  await browser.close();
  console.log('\nAll diagrams successfully processed!');
}

renderAll().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
