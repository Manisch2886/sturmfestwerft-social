#!/usr/bin/env node
// Baut die Pins (1000 x 1500, JPEG) aus pins.json im Aussehen der Januar-Pins. Alles selbst gezeichnet, keine KI-Bilder, kein Netz.
// Aufruf: node bauen.js <Repo sturmfestwerft> [Zielordner]
const fs = require("fs"), path = require("path"), { chromium } = require("playwright");
const [sw, ziel = path.join(__dirname, "bilder")] = process.argv.slice(2);
if (!sw) { console.error("Aufruf: node bauen.js <Repo sturmfestwerft> [Zielordner]"); process.exit(1); }
const b64 = f => fs.readFileSync(path.join(sw, "design", f)).toString("base64");
const N = "#10253A", O = "#FF8427", H = "#F8F4EC";
const s = (d, f = "none", c = N) => `<path d="${d}" fill="${f}" stroke="${c}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>`;
const r = (x, y, b, h, q = 5, f = "#fff") => `<rect x="${x}" y="${y}" width="${b}" height="${h}" rx="${q}" fill="${f}" stroke="${N}" stroke-width="5"/>`;
const k = (x, y, q, f = "#fff") => `<circle cx="${x}" cy="${y}" r="${q}" fill="${f}" stroke="${N}" stroke-width="5"/>`;
// Zeichenfläche 180 x 180
const B = {
  kuehlschrank: r(50, 22, 80, 136, 9) + s("M50 70H130") + s("M66 40V56M66 86V112", "none", O),
  stecker: r(24, 48, 84, 84, 14) + k(66, 90, 27) + k(56, 90, 3, N) + k(76, 90, 3, N) + s("M124 74H140A16 16 0 0 1 140 106H124z", O) + s("M156 90H168"),
  mappe: r(38, 34, 104, 118, 8, O) + r(52, 22, 76, 96, 4) + s("M66 44H114M66 62H114M66 80H96"),
  router: r(30, 108, 120, 38, 8) + k(52, 127, 4, O) + k(70, 127, 4, O) + s("M74 92a22 22 0 0 1 32 0M58 74a46 46 0 0 1 64 0M42 56a70 70 0 0 1 96 0", "none", O),
  melder: k(90, 90, 60) + k(90, 90, 22, O) + s("M54 90H58M122 90H126M90 54V58M90 122V126"),
  batterie: r(24, 58, 122, 64, 10) + r(148, 78, 10, 24, 3, N) + r(36, 70, 26, 40, 3, O) + r(70, 70, 26, 40, 3, O) + s("M116 76V104M102 90H130"),
  herd: r(34, 30, 112, 122, 8) + s("M34 66H146") + k(56, 48, 6, O) + k(90, 48, 6, O) + k(124, 48, 6, O) + r(52, 82, 76, 52, 5, H),
  decke: [0, 1, 2].map(i => r(30, 116 - i * 32, 120, 32, 14, i % 2 ? O : "#fff")).join("") + s("M150 132h14v22"),
  glas: r(48, 56, 84, 102, 14) + r(44, 34, 92, 22, 5, O) + s("M66 84H114M66 104H114"),
  leiste: r(18, 64, 126, 52, 12) + [46, 81, 116].map(x => k(x, 90, 11, O)).join("") + s("M144 90H166V130"),
  lampe: s("M90 24a42 42 0 0 0-22 78v18h44v-18a42 42 0 0 0-22-78z", O) + s("M72 134H108M78 150H102"),
  dosen: r(26, 88, 58, 66, 7) + r(96, 88, 58, 66, 7) + r(61, 22, 58, 66, 7, O) + s("M26 106H84M96 106H154M61 40H119"),
  beutel: s("M58 74L78 20M122 74L102 20") + r(38, 74, 104, 74, 10, O) + r(56, 92, 68, 38, 4) + s("M68 104H112M68 118H96"),
  powerbank: r(24, 40, 62, 104, 10) + r(36, 54, 38, 20, 3, O) + r(36, 82, 38, 20, 3, O) + r(112, 52, 46, 82, 8) + s("M86 128H99V150H135V134"),
  waage: r(30, 112, 120, 40, 10) + s("M90 112V132", "none", O) + r(56, 42, 68, 62, 8, O) + s("M72 42V28H108V42"),
  uhr: k(90, 90, 62) + s("M90 90V50") + s("M90 90L116 104", "none", O) + k(90, 90, 4, N),
  topf: r(44, 62, 92, 54, 8) + s("M44 76H28M136 76H152M56 48H124") + s("M90 126c-16 14-10 28 0 28s16-14 0-28z", O),
};
const esc = t => t.replace(/(\d) (°C)/g, "$1\u00a0$2").replace(/&/g, "&amp;").replace(/</g, "&lt;");
const font = (n, d, g) => `@font-face{font-family:${n};src:url(data:font/woff2;base64,${b64("schrift/" + d + "-latin-" + g + "-normal.woff2")});font-weight:${g}}`;
const STIL = `<!doctype html><meta charset="utf-8"><style>${font("S", "source-serif-4", 600)}${font("T", "source-sans-3", 400)}${font("T", "source-sans-3", 600)}${font("T", "source-sans-3", 700)}
*{box-sizing:border-box;margin:0}body{position:relative;width:1000px;height:1500px;background:${H};color:${N};font-family:T;border-top:18px solid ${O}}
header{position:absolute;left:72px;right:72px;top:34px;height:131px;border-bottom:2px solid ${N};display:flex;justify-content:space-between;align-items:center}header img{height:86px}header b{font-size:30px}
.k{position:absolute;left:72px;top:198px;font-weight:700;font-size:32px;letter-spacing:.02em;word-spacing:.35em}
h1{position:absolute;left:72px;top:262px;width:870px;font:600 80px/1.1 S;text-wrap:balance}
.box{position:absolute;left:72px;top:490px;width:856px;height:302px;border-radius:24px;background:${N};color:#fff;padding:52px 36px}.box b{display:block;font-size:90px;line-height:1.1;white-space:nowrap}.box span{display:block;font-size:42px;margin-top:14px;white-space:nowrap}
.box svg{position:absolute;right:34px;top:36px;width:180px;height:186px;background:${H};border-radius:20px}
.z{position:absolute;left:66px;top:856px;display:flex;align-items:center;gap:30px;font-weight:700;font-size:58px;white-space:nowrap}.z i{width:87px;height:12px;border-radius:6px;background:${O}}
main{position:absolute;left:72px;top:968px;width:856px;font-size:50px;line-height:1.2;text-wrap:pretty}
footer{position:absolute;left:0;right:0;bottom:0;height:210px;background:${N};color:#fff;padding:36px 72px;font-size:31px}footer b{display:block;font-size:56px;line-height:1.2;margin-bottom:12px}footer svg{position:absolute;right:78px;top:38px}</style>`;
const LOGO = b64("marke/svg/logo-quer.svg");
const seite = p => STIL + `<header><img src="data:image/svg+xml;base64,${LOGO}"><b>Werbung</b></header>
<div class="k">VORSORGE / ${p.nummer}</div><h1><span>${esc(p.titel)}</span></h1>
<div class="box"><b><u style="text-decoration:none">${esc(p.wert)}</u></b><span><u style="text-decoration:none">${esc(p.unter)}</u></span><svg viewBox="0 -3 180 186">${B[p.bild]}</svg></div>
<div class="z"><i></i><u style="text-decoration:none">${esc(p.zeile)}</u></div><main>${esc(p.text)}</main>
<footer><b>sturmfestwerft.de</b>${esc(p.fuss)}<svg width="98" height="64" viewBox="0 0 98 64" fill="none" stroke="${O}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 32H92M66 6L92 32L66 58"/></svg></footer>`;
(async () => {
  const { pins } = JSON.parse(fs.readFileSync(path.join(__dirname, "pins.json"), "utf8"));
  const br = await chromium.launch(), s = await br.newPage({ viewport: { width: 1000, height: 1500 }, deviceScaleFactor: 1 });
  fs.mkdirSync(ziel, { recursive: true });
  let fehler = 0;
  for (const p of pins) {
    if (!B[p.bild]) throw new Error("Zeichnung fehlt: " + p.bild);
    await s.setContent(seite(p)); await s.evaluate(() => document.fonts.ready);
    const m = await s.evaluate(() => {   // Text darf nirgends überlaufen
      const a = [], K = q => document.querySelector(q).getBoundingClientRect();
      if (K("h1").bottom > K(".box").top - 14) a.push("Titel zu hoch");
      for (const q of [".box b u", ".box span u"]) if (K(q).right > K(".box svg").left - 16) a.push("Kasten zu breit: " + q);
      if (K(".z u").right > 936) a.push("Zeile zu breit");
      if (K("main").bottom > K("footer").top - 24) a.push("Text zu hoch");
      return a;
    });
    if (m.length) { fehler++; console.error(p.guid, m.join("; ")); }
    await s.screenshot({ path: path.join(ziel, p.datei), type: "jpeg", quality: 92 });
  }
  await br.close(); console.log(fehler ? `ROT: ${fehler}` : `GRÜN: ${pins.length} Pins`); process.exit(fehler ? 1 : 0);
})();
