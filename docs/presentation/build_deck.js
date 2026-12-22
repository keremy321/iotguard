// IoTGuard: Turkish presentation, 10 main slides + 12 backup slides (pptxgenjs).
//
// Visual system
//   - Every thin vertical line is a counted thing: one MQTT message, 10,000 rows or one record in a hundred.
//   - The slide background is the type of evidence: white = offline data (A), blue tint = simulation (B),
//     dark = the physical ESP32 (live demonstration, no measurements).
//   - Green, amber and red are used for the alarm light only (exception: the scenario burst on the cover).
//
// Data: deck_data.json (extract_deck_data.py; read from results/ and the recorded session sim_eval_04).
// Speaker notes of slides 1-10: the quoted lines of konusma_metni_kerem.md / konusma_metni_burak.md.
//
//   NODE_PATH=<node_modules with pptxgenjs>  PPTX_SKILL_THEME=<apply_theme.js>  node build_deck.js
// Output: IoTGuard_sunum.pptx. Fonts: Bahnschrift and Segoe UI (part of Windows 10/11).

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const OUT = process.env.DECK_OUT || path.join(__dirname, "IoTGuard_sunum.pptx");

const HEX = { ink: "141A26", white: "FFFFFF", tint: "DEE6F5", muted: "4C566A", blue: "1D3FD8", grey: "98A2B5", pale: "AFC0F2", red: "D62F21", amber: "EFA100", green: "1C9C59" };
const THEME = {
  name: "IoTGuard Mesaj Izi", headFontFace: "Bahnschrift", bodyFontFace: "Segoe UI",
  colors: { dk1: HEX.ink, lt1: HEX.white, dk2: HEX.muted, lt2: HEX.tint, accent1: HEX.blue, accent2: HEX.grey, accent3: HEX.pale, accent4: HEX.red, accent5: HEX.amber, accent6: HEX.green, hlink: HEX.blue, folHlink: HEX.muted },
};
const W = 13.333, L = 0.7, RX = 12.633;
const nf = (x, d = 0) => Number(x).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });

// ---------- notes from the speaking scripts
const NOTES = {};
for (const [who, f] of [["KEREM", "konusma_metni_kerem.md"], ["BURAK", "konusma_metni_burak.md"]]) {
  const t = fs.readFileSync(path.join(__dirname, f), "utf8").replace(/\r/g, "");
  for (const part of t.split(/^## /m).slice(1)) {
    const m = part.match(/^Slayt (\d+):.*?\((\d:\d\d)/); if (!m) continue;
    const body = part.split(/^---$/m)[0].split("\n").filter((l) => l.startsWith(">")).map((l) => l.slice(1).trim());
    const text = body.join("\n").split(/\n\n+/).map((p) => p.replace(/\n/g, " ").replace(/\*\*/g, "")).join("\n\n").trim();
    if (text) NOTES[m[1]] = `[${m[1] === "10" ? "BİRLİKTE" : who}, ${m[2]}]\n${text}`;
  }
}

(async () => {
  const pres = new pptxgen();
  const C = pres.SchemeColor, S = pres.shapes;
  const INK = C.text1, WHITE = C.background1, TINT = C.background2, MUTED = C.text2, BLUE = C.accent1, GREY = C.accent2, PALE = C.accent3, RED = C.accent4, AMBER = C.accent5, GREEN = C.accent6;
  const HEAD = "+mj-lt";
  pres.layout = "LAYOUT_WIDE";
  pres.author = "Kerem Yılmaz, Muhammet Burak Asarcıklı";
  pres.title = "IoTGuard: IoT ağlarında saldırı ve anomali tespiti";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

  // ---------- layouts: one per type of evidence + cover
  const layout = (title, bg, fg) => pres.defineSlideMaster({
    title, background: { color: bg }, margin: [0.5, 0.7, 0.6, 0.7],
    objects: [{ placeholder: { options: { name: "title", type: "title", x: L, y: 0.45, w: 10.3, h: 1.0, fontSize: 32, bold: true, color: fg, valign: "top", align: "left", margin: 0 }, text: "" } }],
    slideNumber: { x: 12.03, y: 7.0, w: 0.6, h: 0.28, fontSize: 12, color: fg === INK ? MUTED : GREY, align: "right", margin: 0 },
  });
  layout("A - Cevrimdisi veri", WHITE, INK);
  layout("B - Simulasyon", TINT, INK);
  layout("B - Fiziksel cihaz", INK, WHITE);
  pres.defineSlideMaster({
    title: "Kapak", background: { color: WHITE },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: L, y: 4.15, w: 7.6, h: 1.25, fontSize: 80, bold: true, color: INK, valign: "middle", align: "left", margin: 0 }, text: "" } }],
  });
  const KIND = {
    A: { m: "A - Cevrimdisi veri", big: "A", small: "çevrimdışı veri", c: BLUE },
    S: { m: "B - Simulasyon", big: "B", small: "simülasyon", c: BLUE },
    H: { m: "B - Fiziksel cihaz", big: "B", small: "gerçek cihaz", c: WHITE },
    N: { m: "A - Cevrimdisi veri" },
  };

  // ---------- helpers
  const T = (s, text, x, y, w, h, o = {}) => s.addText(text, { isTextBox: true, margin: 0, fontSize: 16, color: INK, valign: "top", x, y, w, h, ...o });
  const poly = (s, pts, x, y, w, h, line, name) => s.addShape(S.CUSTOM_GEOMETRY, { x, y, w, h, points: pts, line, objectName: name });
  // vertical lines at absolute x positions; h may be a function (index -> height), base = bottom aligned
  const ticks = (s, xs, y, h, color, width, name = "Çizgiler", hf) => {
    if (!xs.length) return;
    const x0 = Math.min(...xs), w = Math.max(0.01, Math.max(...xs) - x0);
    const pts = [];
    xs.forEach((x, i) => { const hh = hf ? hf(i) : h; pts.push({ x: x - x0, y: h - hh, moveTo: true }, { x: x - x0, y: h }); });
    poly(s, pts, x0, y, w, h, { color, width }, name);
  };
  const hline = (s, x, y, w, color = GREY, width = 0.75, dash = "solid") => s.addShape(S.LINE, { x, y, w, h: 0, line: { color, width, dashType: dash } });
  const vline = (s, x, y, h, color = GREY, width = 0.75, dash = "solid") => s.addShape(S.LINE, { x, y, w: 0, h, line: { color, width, dashType: dash } });
  const rect = (s, x, y, w, h, color, name) => s.addShape(S.RECTANGLE, { x, y, w, h, fill: { color }, objectName: name });
  const dot = (s, cx, cy, d, color, hollow) => s.addShape(S.OVAL, { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color: hollow || color }, line: { color, width: 1.5 } });
  let n = 0;
  const slide = (kind, title, section, label) => {
    n += 1;
    const k = KIND[kind], s = pres.addSlide({ masterName: k.m, sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    if (k.big) {
      T(s, k.big, 11.2, 0.3, RX - 11.2, 0.72, { fontSize: 44, bold: true, fontFace: HEAD, color: k.c, align: "right", valign: "middle" });
      T(s, label || k.small, 10.4, 1.0, RX - 10.4, 0.28, { fontSize: 13, color: kind === "H" ? WHITE : MUTED, align: "right" });
    }
    if (n <= 10) { // ten lines, one per main slide
      const xs = [...Array(10).keys()].map((i) => L + i * 0.11);
      ticks(s, xs.filter((_, i) => i !== n - 1), 7.06, 0.14, GREY, 1.25, "Sunum ilerlemesi");
      ticks(s, [xs[n - 1]], 6.98, 0.22, k.c || BLUE, 2.5, "Bu slayt");
      s.addNotes(NOTES[n]);
    } else T(s, "yedek slayt", L, 7.0, 3, 0.28, { fontSize: 12, color: kind === "H" ? GREY : MUTED });
    return s;
  };
  const source = (s, text, o = {}) => T(s, text, 2.1, 7.0, 9.6, 0.28, { fontSize: 12, color: MUTED, ...o });
  const chart = {
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
    catAxisLabelColor: INK, catAxisLabelFontSize: 15, dataLabelColor: INK, dataLabelFontSize: 14, legendColor: INK, legendFontSize: 14,
    valAxisHidden: true, valAxisLineShow: false, catAxisLineShow: false, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showValue: true,
  };
  const DEV = ["sim01", "sim02", "sim03"];
  const met = (sch, model, fs = "F1_no_window_count") => D.metrics.find((m) => m.scheme === sch && m.model === model && m.feature_set === fs);
  const cat = (model, c, sch = "S2_capture") => D.category.find((r) => r.scheme === sch && r.model === model && r.category === c);
  const win = (scope, det) => D.window.find((r) => r.scope === scope && r.detector === det);
  const pol = (p, m = "live") => D.policy.find((r) => r.policy === p && r.mode === m);
  const SCN = { high_rate: "Çok sık mesaj", large_payload: "Çok büyük mesaj", unexpected_topic: "İzinsiz konu", irregular_interval: "Düzensiz aralık" };
  const DET = [["rule_allowlist", "Konu kuralı"], ["baseline_zscore", "z-skoru"], ["isolation_forest", "Isolation Forest"]];

  // full-bleed raster of three devices
  const raster = (s, rows, a, b, burst) => {
    const X = (t) => ((t - a) / (b - a)) * W;
    DEV.forEach((d, i) => {
      const y = 0.62 + i * 1.12, r = rows.filter((m) => m[1] === d && m[0] > a + 0.05 && m[0] < b - 0.05);
      const inB = (m) => burst && d === burst.dev && m[0] >= burst.start && m[0] <= burst.end;
      ticks(s, r.filter((m) => !inB(m)).map((m) => X(m[0])), y, 0.82, INK, 1.5, `Cihaz ${i + 1} mesajları`);
      if (burst && d === burst.dev) ticks(s, r.filter(inB).map((m) => X(m[0])), y, 0.82, RED, 1, "Sık mesaj senaryosu");
    });
  };

  // ===================================================================== 1 Kapak
  pres.addSection({ title: "Giriş" });
  {
    n = 1;
    const s = pres.addSlide({ masterName: "Kapak", sectionTitle: "Giriş" });
    const iv = D.intervals[0];
    raster(s, D.raster, 44, 82, iv);
    T(s, "Her çizgi bir MQTT mesajı. Üç sanal cihazdan ilki 20 saniye boyunca çok sık mesaj gönderiyor (simülasyon kaydı).", L, 3.84, 11.9, 0.32, { fontSize: 14, color: MUTED });
    s.addText("IoTGuard", { placeholder: "title" });
    T(s, "IoT ağlarında saldırı ve anomali tespiti", L, 5.42, 7.4, 0.5, { fontSize: 25, color: INK });
    T(s, "İstanbul Medeniyet Üniversitesi, Bilgisayar Mühendisliği\nNesnelerin İnterneti dersi, Aralık 2026", L, 6.2, 7.4, 0.7, { fontSize: 15, color: MUTED });
    [["Kerem Yılmaz", "23120205035"], ["Muhammet Burak Asarcıklı", "23120205038"]].forEach(([a, b], i) => {
      T(s, a, 8.75, 4.55 + i * 0.98, 3.9, 0.4, { fontSize: 21, bold: true, fontFace: HEAD });
      T(s, b, 8.75, 4.95 + i * 0.98, 3.9, 0.32, { fontSize: 15, color: MUTED });
    });
    s.addNotes(NOTES[1]);
  }

  // ===================================================================== 2 Neden ve nasıl
  {
    const s = slide("N", "Cihazı koruyamıyorsak trafiğini izleriz", "Giriş");
    T(s, "Birçok IoT cihazı zayıf parolayla geliyor, düzenli güncellenmiyor ve güvenlik yazılımı çalıştıramıyor. Mirai, bu cihazları büyük DDoS saldırılarında kullandı [Kolias2017].", L, 1.15, 11.2, 0.75, { fontSize: 18, color: MUTED });
    const top = 2.2, bot = 6.15, mid = W / 2;
    rect(s, mid, top, mid, bot - top, TINT, "B deneyi zemini");
    hline(s, 0, top, mid, GREY, 0.75); hline(s, 0, bot, mid, GREY, 0.75);
    const col = [
      [L, "A", "Etiketli örneklerden öğrenen bir model, saldırıyı normal trafikten ayırabilir mi?", ["Hazır laboratuvar kaydı: CICIoT2023", "Ağ paketlerinin özeti", "Etiketli normal trafik ve saldırı"]],
      [mid + 0.5, "B", "Yalnızca normal trafiği gören bir sistem, sapmayı canlı olarak fark edebilir mi?", ["Kendi ürettiğimiz MQTT trafiği", "Broker’a ulaşan mesajlar", "Yalnızca normal trafik"]],
    ];
    col.forEach(([x, big, q, rows]) => {
      T(s, big, x, top + 0.12, 1.1, 1.35, { fontSize: 88, bold: true, fontFace: HEAD, color: BLUE, valign: "middle" });
      T(s, q, x + 1.3, top + 0.25, 4.35, 1.25, { fontSize: 19, bold: true, valign: "middle" });
      ["Veri", "İzlediği", "Öğrendiği"].forEach((lab, i) => {
        const y = top + 1.85 + i * 0.64;
        T(s, lab, x, y, 1.25, 0.4, { fontSize: 15, color: MUTED, valign: "middle" });
        T(s, rows[i], x + 1.3, y, 4.4, 0.4, { fontSize: 18, valign: "middle" });
      });
    });
    T(s, "Veri de yöntem de farklı: bir deneyin sonucu ötekini doğrulamaz.", L, 6.32, 11.9, 0.45, { fontSize: 20, bold: true, fontFace: HEAD, valign: "middle" });
  }

  // ===================================================================== 3 A: veri
  pres.addSection({ title: "A deneyi" });
  {
    const s = slide("A", "Her üç satırdan biri ya fazladan kopyaydı\nya da etiketi çelişkiliydi", "A deneyi");
    const dd = D.dedup;
    T(s, "46,6 milyon satırdan rastgele seçilen yaklaşık 1 milyon satır. Her çizgi yaklaşık 10.000 satır.", L, 1.72, 11.9, 0.35, { fontSize: 17, color: MUTED });
    const st = (RX - L) / 99.6, X = (i) => L + 0.03 + i * st, y = 2.25, h = 1.2;
    const k1 = 66, k2 = 83;
    const seq = (a, b) => [...Array(b - a).keys()].map((i) => X(a + i));
    ticks(s, seq(0, k1), y, h, BLUE, 4.5, "Kalan satırlar");
    ticks(s, seq(k1, k2), y, h, GREY, 4.5, "Fazladan kopyalar");
    ticks(s, seq(k2, 100), y, h * 0.46, INK, 4.5, "Çelişkili etiket, birinci etiket");
    ticks(s, seq(k2, 100), y + h * 0.54, h * 0.46, PALE, 4.5, "Çelişkili etiket, ikinci etiket");
    const lab = (i, num, d, c, size) => {
      T(s, num, X(i) - 0.03, 3.55, i ? 2.0 : 4, 0.7, { fontSize: size, bold: true, fontFace: HEAD, color: c, valign: "bottom" });
      T(s, d, X(i) - 0.03, 4.28, i ? 2.0 : 6.5, 0.6, { fontSize: 15 });
    };
    lab(0, nf(dd.kept), "benzersiz satır: deneyde bunları kullandık", BLUE, 44);
    lab(k1, nf(dd.copies_removed), "fazladan kopya", INK, 24);
    lab(k2, nf(dd.conflict_rows), "ölçümler aynı,\netiketler farklı", INK, 24);
    // two splits
    T(s, "Kalan veriyi iki biçimde böldük", L, 5.2, 4.6, 0.4, { fontSize: 20, bold: true, fontFace: HEAD, valign: "middle" });
    const N = 80, x0 = 5.35, step = (RX - x0) / (N - 0.6);
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const order = [...Array(N).keys()].map((i) => (i < 56 ? 0 : i < 68 ? 1 : 2));
    const shuf = order.slice(); for (let i = N - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [shuf[i], shuf[j]] = [shuf[j], shuf[i]]; }
    const cs = [BLUE, GREY, INK];
    [[shuf, "Rastgele: komşu satırlar ayrı düşebilir", 5.72], [order, "Kayda göre: dosyalar ya da zaman dilimleri ayrı", 6.26]].forEach(([o, t, yy]) => {
      T(s, t, L, yy, 4.55, 0.4, { fontSize: 15, valign: "middle" });
      [0, 1, 2].forEach((g) => ticks(s, o.map((v, i) => (v === g ? x0 + 0.03 + i * step : null)).filter((v) => v !== null), yy + 0.02, 0.36, cs[g], 3, ["Eğitim", "Doğrulama", "Test"][g]));
    });
    T(s, [{ text: "eğitim %70", options: { color: BLUE, bold: true } }, { text: "     doğrulama %15", options: { color: MUTED, bold: true } }, { text: "     test %15", options: { bold: true } }], x0, 5.27, 6, 0.32, { fontSize: 14, valign: "middle" });
  }

  // ===================================================================== 4 A: sonuç
  {
    const s = slide("A", "Random Forest daha çok saldırı yakalıyor,\nXGBoost daha az yanlış alarm veriyor", "A deneyi");
    const names = [["random_forest", "Random Forest"], ["xgboost", "XGBoost"], ["decision_tree", "Karar ağacı"], ["dummy", "Hep “saldırı”"]].reverse();
    T(s, "Makro F1", L, 1.85, 2, 0.4, { fontSize: 20, bold: true, fontFace: HEAD, valign: "middle" });
    T(s, [{ text: "kayda göre bölme", options: { color: BLUE, bold: true } }, { text: "     rastgele bölme", options: { color: MUTED, bold: true } }], 2.35, 1.87, 4, 0.36, { fontSize: 14, valign: "middle" });
    const v = (sch) => names.map(([k]) => Math.round(met(sch, k).f1_macro * 1000));
    s.addChart(pres.charts.BAR, [
      { name: "Rastgele bölme (makro F1 × 1000)", labels: names.map((x) => x[1]), values: v("S1_random") },
      { name: "Kayda göre bölme (makro F1 × 1000)", labels: names.map((x) => x[1]), values: v("S2_capture") },
    ], { ...chart, x: L - 0.1, y: 2.2, w: 5.75, h: 3.75, barDir: "bar", chartColors: [GREY, BLUE], valAxisMinVal: 0, valAxisMaxVal: 1150, barGapWidthPct: 45, dataLabelFormatCode: '"0,"000', dataLabelPosition: "outEnd", altText: "Dört modelin makro F1 değerleri" });
    T(s, "Her satıra “saldırı” diyen model bile %96,5 doğruluk alıyor ama makro F1’de 0,49’da kalıyor.", L, 5.98, 5.6, 0.62, { fontSize: 15 });
    const x = 6.95, lx = x + 1.7, tw = 3.0;
    const hundred = (y, name, val, dec, c) => {
      T(s, name, x, y, 1.65, 0.6, { fontSize: 16, valign: "middle" });
      const st = tw / 99, full = Math.floor(val + 1e-6), frac = dec ? val - full : 0, k = dec ? full : Math.round(val);
      const all = [...Array(100).keys()].map((i) => lx + i * st);
      ticks(s, all.slice(k), y + 0.05, 0.5, GREY, 1, "Kalanlar");
      ticks(s, all.slice(0, k), y + 0.05, 0.5, c, 1.75, `${name}: ${nf(val, dec)} / 100`);
      if (frac > 0.2) ticks(s, [all[k]], y + 0.05 + 0.5 * (1 - frac), 0.5 * frac, c, 1.75, "Kesirli çizgi");
      T(s, nf(val, dec), lx + tw + 0.12, y - 0.05, 0.95, 0.7, { fontSize: 32, bold: true, fontFace: HEAD, color: c, valign: "middle" });
    };
    T(s, "100 normal satırdan yanlış alarm verilen", x, 1.85, 5.7, 0.4, { fontSize: 18, bold: true, fontFace: HEAD, valign: "middle" });
    hundred(2.35, "Random Forest", met("S2_capture", "random_forest").fpr * 100, 1, BLUE);
    hundred(3.05, "XGBoost", met("S2_capture", "xgboost").fpr * 100, 1, BLUE);
    T(s, "100 keşif (Recon) satırından yakalanan", x, 4.02, 5.7, 0.4, { fontSize: 18, bold: true, fontFace: HEAD, valign: "middle" });
    hundred(4.52, "Random Forest", cat("random_forest", "Recon").rate * 100, 0, BLUE);
    hundred(5.22, "XGBoost", cat("xgboost", "Recon").rate * 100, 0, BLUE);
    T(s, "DDoS, DoS ve Mirai saldırılarının neredeyse tamamını iki model de yakalıyor.", x, 5.98, 5.7, 0.62, { fontSize: 15 });
    source(s, "Sağdaki değerler kayda göre bölmeden. İki bölmenin makro F1 değerleri kıyaslanmaz: testteki normal trafik payı farklı.");
  }

  // ===================================================================== 5 B: mesajın yolu
  pres.addSection({ title: "B deneyi" });
  {
    const s = slide("S", "İki kaynak aynı yoldan geçiyor\nama sonuçları birbirine karışmıyor", "B deneyi", "simülasyon ve ESP32");
    const y1 = 2.7, y2 = 3.45, xs = [3.35, 5.35, 7.35, 9.35];
    T(s, "Simülatör", L, y1 - 0.62, 2.6, 0.36, { fontSize: 20, bold: true, fontFace: HEAD, color: BLUE });
    T(s, "3 sanal cihaz", L, y1 - 0.27, 2.4, 0.3, { fontSize: 15 });
    T(s, "ESP32", L, y2 + 0.05, 2.6, 0.36, { fontSize: 20, bold: true, fontFace: HEAD });
    T(s, "1 gerçek cihaz", L, y2 + 0.4, 2.4, 0.3, { fontSize: 15 });
    s.addShape(S.LINE, { x: L, y: y1 + 0.12, w: 9.75, h: 0, line: { color: BLUE, width: 6 }, objectName: "Simülasyon hattı" });
    s.addShape(S.LINE, { x: L, y: y2 - 0.05, w: 9.75, h: 0, line: { color: INK, width: 6 }, objectName: "ESP32 hattı" });
    T(s, "24 olayla ölçüldü", 10.6, y1 - 0.13, 2.05, 0.5, { fontSize: 16, bold: true, color: BLUE, valign: "middle" });
    T(s, "yalnızca gösterim", 10.6, y2 - 0.3, 2.05, 0.5, { fontSize: 16, bold: true, valign: "middle" });
    const stn = [
      ["Broker", "Mosquitto, mesajları yalıtılmış ağda dağıtır"],
      ["Özet", "Her cihazın son 5 saniyesinden 8 öznitelik çıkarılır"],
      ["Dedektörler", "Konu kuralı,\nz-skoru,\nIsolation Forest"],
      ["Alarm kuralı", "Uyarılara bakıp ekrandaki ışığın rengini seçer"],
    ];
    stn.forEach(([a, b], i) => {
      s.addShape(S.ROUNDED_RECTANGLE, { x: xs[i] - 0.17, y: y1 - 0.14, w: 0.34, h: y2 - y1 + 0.35, rectRadius: 0.17, fill: { color: WHITE }, line: { color: INK, width: 2.5 }, objectName: `Durak: ${a}` });
      T(s, a, xs[i] - 0.17, 4.0, 1.95, 0.4, { fontSize: 19, bold: true, fontFace: HEAD });
      T(s, b, xs[i] - 0.17, 4.44, 1.85, 1.1, { fontSize: 16 });
    });
    [GREEN, AMBER, RED].forEach((c, i) => dot(s, xs[3] - 0.04 + i * 0.36, 5.62, 0.26, c));
    T(s, "Sıcaklık ve nem değerleri iki kaynakta da yapaydır. Dedektörler bu değerlere bakmaz.", L, 6.05, 5.6, 0.7, { fontSize: 17, bold: true });
    T(s, "Senaryonun ne zaman başladığı dedektörlere bildirilmez, yalnızca değerlendirme için kaydedilir.", 6.95, 6.05, 5.7, 0.7, { fontSize: 17 });
  }

  // ===================================================================== 6 B: dedektörler
  {
    const s = slide("S", "En basit yöntem dört senaryoyu da yakaladı", "B deneyi");
    T(s, "Dolu nokta: yakalanan tekrar. Yüzde: senaryo sürerken uyarı verilen pencerelerin oranı.", L, 1.15, 10.2, 0.6, { fontSize: 15, color: MUTED });
    const cx = [6.75, 8.75, 10.75], y0 = 2.3, rh = 0.86;
    rect(s, cx[1] - 0.2, 1.72, 1.92, 4.52, WHITE, "z-skoru vurgusu");
    DET.forEach(([k, name], i) => T(s, name, cx[i], 1.8, 1.95, 0.4, { fontSize: 17, bold: true, fontFace: HEAD, color: i === 1 ? BLUE : INK, valign: "middle" }));
    const pick = { high_rate: 0, large_payload: 3, unexpected_topic: 1, irregular_interval: 2 };
    Object.keys(SCN).forEach((sc, r) => {
      const y = y0 + r * rh, iv = D.intervals[pick[sc]], a = iv.start - 5, b = iv.start + 17, x0 = 3.0, x1 = 6.3;
      if (r) hline(s, L, y - 0.03, RX - L, GREY, 0.5);
      T(s, SCN[sc], L, y, 2.25, rh - 0.1, { fontSize: 18, valign: "middle" });
      const ms = D.raster.filter((m) => m[1] === iv.dev && m[0] >= a && m[0] <= b), X = (t) => x0 + ((t - a) / (b - a)) * (x1 - x0);
      const base = y + 0.62, big = (m) => m[3] > 200;
      const ok = ms.filter((m) => m[2]), bad = ms.filter((m) => !m[2]);
      if (sc === "large_payload") {
        ticks(s, ok.filter((m) => !big(m)).map((m) => X(m[0])), base - 0.14, 0.14, INK, 1.5, "Normal mesajlar");
        const bg = ok.filter(big); ticks(s, bg.map((m) => X(m[0])), base - 0.52, 0.52, INK, 3, "Büyük mesajlar", (i) => 0.52 * (bg[i][3] / 3000));
      } else {
        const h = sc === "unexpected_topic" ? 0.24 : 0.4;
        ticks(s, ok.map((m) => X(m[0])), base - 0.1 - h, h, INK, sc === "high_rate" ? 0.25 : 1.5, "Mesajlar");
        ticks(s, bad.map((m) => X(m[0])), base - 0.06, 0.24, BLUE, 2.5, "İzinsiz konuya giden mesajlar");
      }
      DET.forEach(([k], i) => {
        const e = D.events.filter((q) => q.scenario === sc && q.detector === k), hit = e.filter((q) => q.detected).length, rec = win(sc, k).recall;
        const c = i === 1 ? BLUE : INK, bgc = i === 1 ? WHITE : TINT;
        for (let j = 0; j < 6; j++) dot(s, cx[i] + 0.09 + j * 0.25, y + 0.24, 0.17, j < hit ? c : GREY, j < hit ? null : bgc);
        T(s, "%" + nf(rec * 100), cx[i], y + 0.4, 1.5, 0.36, { fontSize: 17, bold: hit > 0, color: hit ? c : MUTED, valign: "middle" });
      });
    });
    const yb = y0 + 4 * rh;
    hline(s, L, yb - 0.03, RX - L, INK, 1.25);
    T(s, "Normal trafikte yanlış uyarı verilen pencere", L, yb, 5.6, 0.5, { fontSize: 16, valign: "middle" });
    DET.forEach(([k], i) => { const f = win("all_scenarios", k).fpr * 100; T(s, f ? "%" + nf(f, 2) : "0", cx[i], yb, 1.6, 0.5, { fontSize: 18, bold: true, color: i === 1 ? BLUE : INK, valign: "middle" }); });
    T(s, "Isolation Forest, eğitimde gördüğü en uç değerin ötesini ayırt edemiyor; bu yüzden büyük mesajları kaçırdı.", L, 6.42, 11.9, 0.36, { fontSize: 16, bold: true, valign: "middle" });
    source(s, "3 simülasyon oturumu, 24 olay. Soldaki çizimler sim_eval_04 kaydındaki mesaj zamanlarıdır.");
  }

  // ===================================================================== 7 B: alarm kuralı
  const strip = (s, key, x, y, w, h) => {
    const X = (t) => x + (t / D.t_max) * w, col = [GREEN, AMBER, RED];
    D.strips[key].forEach(([a, b, l]) => { const hh = h * [0.3, 0.65, 1][l]; rect(s, X(a), y + h - hh, X(b) - X(a), hh, col[l], ["Yeşil", "Sarı", "Kırmızı"][l]); });
  };
  {
    const s = slide("S", "Üst üste uyarı şartı yanlış alarmı\nüçte bire indirdi", "B deneyi");
    const x = 3.0, w = RX - x, X = (t) => x + (t / D.t_max) * w;
    T(s, "Senaryo etkin", L, 1.82, 2.2, 0.36, { fontSize: 15, color: MUTED, valign: "middle" });
    D.intervals.forEach((iv) => rect(s, X(iv.start), 1.94, X(iv.end) - X(iv.start), 0.13, INK, "Senaryo: " + SCN[iv.scenario]));
    T(s, "İlk kural", L, 2.24, 2.2, 0.36, { fontSize: 18, bold: true, fontFace: HEAD });
    T(s, "her uyarı ışığı yakar", L, 2.56, 2.25, 0.3, { fontSize: 14 });
    strip(s, "original", x, 2.25, w, 0.62);
    T(s, "Yeni kural", L, 3.09, 2.2, 0.36, { fontSize: 18, bold: true, fontFace: HEAD, color: BLUE });
    T(s, "üst üste uyarı arar", L, 3.41, 2.25, 0.3, { fontSize: 14 });
    strip(s, "hybrid", x, 3.1, w, 0.62);
    for (let m = 0; m <= 10; m += 2) T(s, m ? `${m}. dk` : "0", X(m * 60) - (m ? 0.4 : 0), 3.77, 0.8, 0.26, { fontSize: 12, color: MUTED, align: m ? "center" : "left" });
    // rule legend drawn with lines
    const ry = 4.28;
    T(s, "Aynı cihaz, aynı dedektör:", L, ry, 2.9, 0.5, { fontSize: 16, bold: true, valign: "middle" });
    [[1, "tek uyarı: kayıt", GREY, 3.65], [2, "üst üste 2: sarı", AMBER, 5.6], [3, "üst üste 3: kırmızı", RED, 7.75]].forEach(([k, t, c, xx]) => {
      ticks(s, [...Array(k).keys()].map((i) => xx + i * 0.12), ry + 0.06, 0.38, c, 4.5, `${k} uyarı`);
      T(s, t, xx + k * 0.12 + 0.08, ry, 2.5, 0.5, { fontSize: 16, valign: "middle" });
    });
    T(s, "İzinsiz konu: hemen sarı", 10.15, ry, 2.55, 0.5, { fontSize: 16, valign: "middle" });
    const o = pol("original"), h = pol("hybrid"), pub = D.policy.find((r) => r.mode === "live_stored_state:all");
    const cols = [
      ["Yanlış alarm", nf(o.false_alarm_episodes_per_device_hour, 1), nf(h.false_alarm_episodes_per_device_hour, 1), "cihaz başına, saatte"],
      ["Kırmızıya ulaşan senaryo", "18", "24", "toplam 24 senaryoda"],
      ["Kırmızıya dönme süresi", nf(o.latency_red_median_s, 1), nf(h.latency_red_median_s, 1) + " sn", "ortanca; bedeli 2 sn gecikme"],
      ["Senaryo yokken yeşil", "%" + nf(o.green_share_no_scenario * 100, 1), "%" + nf(h.green_share_no_scenario * 100, 1), `sistem çalışırken %${nf(pub.green_share_no_scenario * 100, 1)}; %95 hedefi tutmadı`],
    ];
    const cxs = [L, 3.55, 6.55, 9.45];
    hline(s, L, 4.98, RX - L, GREY, 0.75);
    cols.forEach(([a, b, c, d], i) => {
      T(s, a, cxs[i], 5.1, 3, 0.34, { fontSize: 16, bold: true });
      T(s, [{ text: b + " → ", options: { fontSize: 21, color: MUTED } }, { text: c, options: { fontSize: 38, bold: true, color: BLUE } }], cxs[i], 5.42, 3.2, 0.72, { fontFace: HEAD, valign: "middle" });
      T(s, d, cxs[i], 6.18, i === 3 ? 3.1 : 2.6, 0.6, { fontSize: 15, bold: i === 3 });
    });
    source(s, "Şeritler: sim_eval_04. Sayılar: 3 oturumun tamamı, ilk kural → yeni kural.");
  }

  // ===================================================================== 8 Canlı gösterim
  pres.addSection({ title: "Canlı gösterim" });
  {
    const s = slide("H", "Şimdi aynı sistemi gerçek bir ESP32 ile izleyelim", "Canlı gösterim");
    // schematic: 1 msg/s, 20 msg/s for 20 s, 1 msg/s
    const T1 = 14, T2 = 34, TE = 56, X = (t) => (t / TE) * W, reg = [], bur = [];
    for (let t = 0.6; t < T1; t += 1) reg.push(X(t));
    for (let t = T1; t < T2; t += 0.05 * 2) bur.push(X(t));
    for (let t = T2 + 0.6; t < TE; t += 1) reg.push(X(t));
    ticks(s, reg, 2.0, 1.0, WHITE, 1.75, "Normal mesajlar (şematik)");
    ticks(s, bur, 2.0, 1.0, WHITE, 1.25, "Senaryo mesajları (şematik)");
    const seg = [[0, T1 + 2, GREEN], [T1 + 2, T1 + 3.4, AMBER], [T1 + 3.4, T2 + 13, RED], [T2 + 13, TE, GREEN]];
    seg.forEach(([a, b, c]) => { const hh = c === GREEN ? 0.13 : c === AMBER ? 0.27 : 0.4; rect(s, X(a), 3.55 - hh, X(b) - X(a), hh, c, "Alarm ışığı (şematik)"); });
    const cap = (x, a, b) => { T(s, a, x, 3.68, 4.2, 0.4, { fontSize: 19, bold: true, fontFace: HEAD, color: WHITE }); T(s, b, x, 4.05, 3.9, 0.36, { fontSize: 15, color: WHITE }); };
    cap(L, "Normal", "saniyede yaklaşık 1 mesaj");
    cap(X(T1), "Senaryo", "20 saniye boyunca saniyede 20 mesaj");
    cap(X(T2) + 0.4, "Normale dönüş", "son uyarıdan 10 saniye sonra yeşil");
    T(s, "Şematik çizim, ölçüm değildir", 8.6, 1.62, RX - 8.6, 0.3, { fontSize: 13, color: WHITE, align: "right" });
    hline(s, L, 4.75, RX - L, GREY, 0.75);
    T(s, "Gerçek olan", L, 4.92, 5.5, 0.5, { fontSize: 24, bold: true, fontFace: HEAD, color: WHITE, valign: "middle" });
    T(s, "ESP32, Wi-Fi bağlantısı, MQTT mesajları, mesajların zamanlaması, tespit ve ekrandaki alarm", L, 5.45, 5.5, 0.8, { fontSize: 18, color: WHITE });
    T(s, "Yapay olan", 6.95, 4.92, 5.6, 0.5, { fontSize: 24, bold: true, fontFace: HEAD, color: PALE, valign: "middle" });
    T(s, "Sıcaklık ve nem değerleri. DHT22 okunamadı; değerleri ESP32 üretiyor, dedektörler kullanmıyor.", 6.95, 5.45, 5.65, 0.8, { fontSize: 18, color: WHITE });
    T(s, "Donanımda başarım ölçmedik; bu yüzden ESP32 için başarı oranı vermiyoruz.", L, 6.42, 11.9, 0.4, { fontSize: 18, bold: true, color: WHITE, valign: "middle" });
  }

  // ===================================================================== 9 Sonuç
  pres.addSection({ title: "Kapanış" });
  {
    const s = slide("N", "Ne bulduk, neyi söyleyemiyoruz?", "Kapanış");
    const yy = [1.62, 3.2, 4.78, 6.28];
    rect(s, 0, yy[1], W, yy[2] - yy[1], TINT, "Simülasyon zemini");
    rect(s, 0, yy[2], W, yy[3] - yy[2], INK, "Gerçek cihaz zemini");
    T(s, "Bulgu", 4.95, 1.2, 3.6, 0.32, { fontSize: 15, color: MUTED, valign: "middle" });
    T(s, "Sınırı", 9.0, 1.2, 3.6, 0.32, { fontSize: 15, color: MUTED, valign: "middle" });
    hline(s, 0, yy[0], W, GREY, 0.75);
    const rows = [
      ["A", "çevrimdışı\nveri", "0,937", "En yüksek makro F1 (Random Forest); kopyalar ve çelişkili satırlar çıkarıldıktan sonra", "Tek laboratuvarın verisi. Benzer kayıtların etkisini tümüyle dışlayamıyoruz.", INK, BLUE],
      ["B", "simülasyon", "24/24", "Senaryoların hepsi kırmızı alarma ulaştı, yanlış alarm üçte bire indi", "Senaryo yokken yeşil %92,8; hedef %95’ti. Senaryoları kendimiz tasarladık.", INK, BLUE],
      ["B", "gerçek cihaz", "ESP32", "Gerçek cihazla canlı gösterim; mesajdan alarma aynı yazılım", "Başarım ölçülmedi. Sıcaklık ve nem değerleri yapay.", WHITE, WHITE],
    ];
    rows.forEach(([a, b, num, f, l, c, cb], i) => {
      const y = yy[i], h = yy[i + 1] - y;
      T(s, a, L, y, 0.5, h, { fontSize: 36, bold: true, fontFace: HEAD, color: cb, valign: "middle" });
      T(s, b, L + 0.55, y, 1.3, h, { fontSize: 14, color: c, valign: "middle" });
      T(s, num, 2.65, y, 2.2, h, { fontSize: 42, bold: true, fontFace: HEAD, color: cb, valign: "middle" });
      T(s, f, 4.95, y, 3.7, h, { fontSize: 17, color: c, valign: "middle" });
      T(s, l, 9.0, y, 3.65, h, { fontSize: 17, color: c, valign: "middle" });
    });
    T(s, [{ text: "Sırada:  ", options: { bold: true, color: BLUE } }, { text: "donanımda ölçüm, daha uzun kayıtlar ve cihaz kimliğini broker’da doğrulama" }], L, 6.42, 11.9, 0.42, { fontSize: 18, valign: "middle" });
  }

  // ===================================================================== 10 Kapanış
  {
    n = 10;
    const s = pres.addSlide({ masterName: "Kapak", sectionTitle: "Kapanış" });
    raster(s, D.calm, 40, 78, null);
    T(s, "Aynı üç sanal cihaz, bu kez yalnızca normal trafik (simülasyon kaydı).", L, 3.84, 11.9, 0.32, { fontSize: 14, color: MUTED });
    s.addText("Teşekkürler", { placeholder: "title" });
    [["Kerem Yılmaz", "B deneyi ve donanım"], ["Muhammet Burak Asarcıklı", "A deneyi ve veri"]].forEach(([a, b], i) => {
      T(s, a, 8.75, 4.55 + i * 0.98, 3.9, 0.4, { fontSize: 21, bold: true, fontFace: HEAD });
      T(s, b, 8.75, 4.95 + i * 0.98, 3.9, 0.32, { fontSize: 15, color: MUTED });
    });
    T(s, "İstanbul Medeniyet Üniversitesi, Bilgisayar Mühendisliği", L, 6.2, 7.4, 0.35, { fontSize: 15, color: MUTED });
    s.addNotes(NOTES[10]);
  }

  // ##################################################################### Yedek slaytlar
  const B = "Yedek slaytlar";
  pres.addSection({ title: B });

  // 11 Kaynakça
  {
    const s = slide("N", "Kaynakça", B);
    const refs = [
      ["Arp2022", "D. Arp ve ark., “Dos and Don’ts of Machine Learning in Computer Security,” USENIX Security 2022, ss. 3971–3988."],
      ["Breiman2001", "L. Breiman, “Random Forests,” Machine Learning 45(1):5–32, 2001. doi:10.1023/A:1010933404324"],
      ["Chandola2009", "V. Chandola, A. Banerjee, V. Kumar, “Anomaly Detection: A Survey,” ACM Computing Surveys 41(3), 2009. doi:10.1145/1541880.1541882"],
      ["Chen2016", "T. Chen, C. Guestrin, “XGBoost: A Scalable Tree Boosting System,” KDD ’16, 2016. doi:10.1145/2939672.2939785"],
      ["Hindy2021", "H. Hindy ve ark., “Machine Learning Based IoT Intrusion Detection System: An MQTT Case Study,” INC 2020, LNNS 180, ss. 73–84, 2021. doi:10.1007/978-3-030-64758-2_6"],
      ["Kolias2017", "C. Kolias, G. Kambourakis, A. Stavrou, J. Voas, “DDoS in the IoT: Mirai and Other Botnets,” Computer 50(7):80–84, 2017. doi:10.1109/MC.2017.201"],
      ["Liu2008", "F. T. Liu, K. M. Ting, Z.-H. Zhou, “Isolation Forest,” ICDM 2008, ss. 413–422. doi:10.1109/ICDM.2008.17"],
      ["MQTT311", "A. Banks, R. Gupta (ed.), MQTT Version 3.1.1, OASIS Standard, 29 Ekim 2014."],
      ["Neto2023", "E. C. P. Neto ve ark., “CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment,” Sensors 23(13):5941, 2023. doi:10.3390/s23135941"],
      ["Pedregosa2011", "F. Pedregosa ve ark., “Scikit-learn: Machine Learning in Python,” JMLR 12:2825–2830, 2011."],
      ["Sommer2010", "R. Sommer, V. Paxson, “Outside the Closed World: On Using Machine Learning for Network Intrusion Detection,” IEEE S&P 2010, ss. 305–316. doi:10.1109/SP.2010.25"],
      ["Vaccari2020", "I. Vaccari ve ark., “MQTTset, a New Dataset for Machine Learning Techniques on MQTT,” Sensors 20(22):6578, 2020. doi:10.3390/s20226578"],
    ];
    refs.forEach(([k, t], i) => {
      const x = i < 6 ? L : 6.9, y = 1.3 + (i % 6) * 0.94;
      T(s, k, x, y, 1.35, 0.3, { fontSize: 13, bold: true, color: BLUE });
      T(s, t, x + 1.4, y, 4.35, 0.9, { fontSize: 12 });
    });
    s.addNotes("[YEDEK] Kaynaklar docs/references.md dosyasında. Her biri 4 Aralık 2026'da yayıncının ya da dizinin kaydıyla karşılaştırıldı.");
  }

  // 12 MQTT konu ağacı
  {
    const s = slide("S", "Hangi mesaj hangi konuya gidiyor?", B, "simülasyon ve ESP32");
    const mono = { fontFace: "Consolas", fontSize: 17, valign: "middle" };
    const rows = [
      ["dev/<cihaz>/telemetry", "Olağan ölçüm mesajı", "izinli", INK],
      ["dev/<cihaz>/status", "Yaklaşık 30 saniyede bir durum mesajı", "izinli", INK],
      ["dev/<cihaz>/cmd/exec …", "İzinsiz konu senaryosu", "kural uyarır", BLUE],
      ["control/<cihaz>/scenario", "Senaryonun başı ve sonu", "dedektörlere gitmez", MUTED],
      ["alarm/state", "Alarm durumu, 2 saniyede bir", "ekran bunu dinler", INK],
    ];
    T(s, "iotguard/", L, 3.15, 1.4, 0.4, { ...mono, bold: true });
    const vy = (i) => 1.9 + i * 0.66;
    vline(s, 2.25, vy(0) + 0.2, vy(4) - vy(0), INK, 1.5); hline(s, 2.02, 3.35, 0.23, INK, 1.5);
    rows.forEach(([t, d, st, c], i) => {
      hline(s, 2.25, vy(i) + 0.2, 0.3, INK, 1.5);
      T(s, t, 2.65, vy(i), 3.5, 0.4, { ...mono, color: c });
      T(s, d, 6.25, vy(i), 4.1, 0.4, { fontSize: 16, valign: "middle" });
      T(s, st, 10.4, vy(i), 2.25, 0.4, { fontSize: 16, bold: true, color: c, valign: "middle" });
    });
    hline(s, L, 5.35, RX - L, GREY, 0.75);
    T(s, "Ne görebiliyoruz?", L, 5.5, 5.4, 0.4, { fontSize: 19, bold: true, fontFace: HEAD });
    T(s, "Broker’ın ilettiği mesajın konusunu, boyutunu ve geliş zamanını. Paket düzeyinde saldırı tespiti yapmıyoruz.", L, 5.92, 5.5, 0.8, { fontSize: 16 });
    T(s, "Neyi göremiyoruz?", 6.95, 5.5, 5.4, 0.4, { fontSize: 19, bold: true, fontFace: HEAD });
    T(s, "Mesajı gerçekte kimin gönderdiğini. Cihazı konu adından tanıdığımız için ad taklidini fark edemeyiz.", 6.95, 5.92, 5.65, 0.8, { fontSize: 16 });
    s.addNotes("[YEDEK] Alarm durumu QoS 1 ve retained olarak yayınlanır. İzleme programı kapanırsa ya da bağlantı koparsa Last Will mesajı durumu 'offline' yapar. 6 saniye mesaj gelmezse ekran durumu geçersiz sayar. control konusunun dedektörlere gitmediği birim testiyle denetleniyor [MQTT311].");
  }

  // 13 Bölme ve kestirme denetimi
  {
    const s = slide("A", "Veriyi nasıl böldük, kestirmeleri nasıl aradık?", B);
    const blk = (y, h, a, b, c) => { T(s, h, L, y, 5.3, 0.4, { fontSize: 20, bold: true, fontFace: HEAD, color: BLUE }); T(s, [{ text: a, options: { fontSize: 16, breakLine: true } }, { text: b, options: { fontSize: 15, color: MUTED, breakLine: true } }, { text: c, options: { fontSize: 14, bold: true } }], L, y + 0.45, 5.5, 1.75, { paraSpaceAfter: 6 }); };
    blk(1.45, "Rastgele bölme", "34 sınıfın oranı korunarak satırlar rastgele dağıtıldı.", "Aynı kaydın komşu satırları hem eğitimde hem testte olabilir.", "463.281 / 99.275 / 99.275 satır");
    blk(3.85, "Kayda göre bölme", "17 sınıfta dosyalar, 17 sınıfta aynı dosyanın zaman dilimleri ayrıldı.", "Aynı laboratuvarın görülmemiş kayıtlarını sınar; başka bir ağı değil.", "457.784 / 102.875 / 101.172 satır");
    T(s, "Birebir aynı satır iki tarafta birden yok. Çok benzer satırlar ise kaldı: testte rastgele bölmede %42,6, kayda göre bölmede %39,6.", L, 6.0, 5.5, 0.9, { fontSize: 15, bold: true });
    T(s, "Tek öznitelik, tek başına ne kadar ayırıyor?", 6.95, 1.45, 5.7, 0.4, { fontSize: 18, bold: true, fontFace: HEAD });
    const f = D.audit_S2.slice().reverse();
    s.addChart(pres.charts.BAR, [{ name: "Doğrulama makro F1 × 1000", labels: f.map((r) => r[0]), values: f.map((r) => Math.round(r[1] * 1000)) }], { ...chart, x: 6.85, y: 1.85, w: 5.85, h: 3.75, barDir: "bar", chartColors: [HEX.blue], valAxisMinVal: 0, valAxisMaxVal: 1000, barGapWidthPct: 45, catAxisLabelFontSize: 13, dataLabelFormatCode: '"0,"000', dataLabelPosition: "outEnd", altText: "En güçlü sekiz özniteliğin tek başına makro F1 değeri" });
    T(s, "Kestirme saydığımız sınır 0,95’ti; hiçbir öznitelik ulaşmadı. Yine de satırdaki paket sayısına bağlı altı özniteliği çıkardık; makro F1 en fazla 0,006 değişti.", 6.95, 5.65, 5.7, 1.0, { fontSize: 15 });
    source(s, "Grafik: kayda göre bölme, doğrulama kümesi, 3 düzeyli karar ağacı.");
    s.addNotes("[YEDEK] Satır sayıları eğitim / doğrulama / test sırasıyla. Kaynak: split_report.json, shortcut_audit.csv, feature_sets.json. Çıkarılan altı öznitelik: Number, Tot sum, ack_count, syn_count, fin_count, rst_count. Liste, deneylerden önce tanımlara bakılarak belirlendi. Çok benzer satır oranı test kümesinde rastgele bölmede %42,6, kayda göre bölmede %39,6. Birkaç özniteliğin birlikte oluşturduğu kestirmeler dışlanamaz [Arp2022].");
  }

  // 14 Saldırı türleri: dumbbell
  {
    const s = slide("A", "Yoğun saldırılar kolay, sessiz saldırılar zor", B);
    T(s, [{ text: "Doğru sınıflanan test satırlarının oranı, kayda göre bölme.   ", options: { color: MUTED } }, { text: "Random Forest", options: { bold: true } }, { text: "   XGBoost", options: { bold: true, color: BLUE } }], L, 1.15, 10.2, 0.4, { fontSize: 16, valign: "middle" });
    const cats = [["DDoS", "DDoS"], ["DoS", "DoS"], ["Mirai", "Mirai"], ["Benign", "Normal trafik"], ["Spoofing", "Kimlik sahteciliği (Spoofing)"], ["BruteForce", "Parola deneme (BruteForce)"], ["Web", "Web saldırıları"], ["Recon", "Keşif (Recon)"]];
    const x0 = 5.6, x1 = 12.1, X = (v) => x0 + v * (x1 - x0), y0 = 2.15, rh = 0.53;
    [0, 0.25, 0.5, 0.75, 1].forEach((v) => { vline(s, X(v), 2.0, rh * 8 + 0.05, GREY, 0.5); T(s, "%" + v * 100, X(v) - 0.4, 1.68, 0.8, 0.28, { fontSize: 13, color: MUTED, align: "center" }); });
    cats.forEach(([c, name], i) => {
      const y = y0 + i * rh + 0.18, a = cat("random_forest", c), b = cat("xgboost", c), few = a.n_test < 100;
      T(s, name, L, y - 0.22, 3.4, 0.44, { fontSize: 16, bold: few ? false : i > 2, valign: "middle" });
      T(s, nf(a.n_test) + " satır", 4.0, y - 0.22, 1.35, 0.44, { fontSize: 13, color: MUTED, align: "right", valign: "middle" });
      if (Math.abs(a.rate - b.rate) > 0.005) hline(s, X(Math.min(a.rate, b.rate)), y, Math.abs(a.rate - b.rate) * (x1 - x0), INK, 2);
      dot(s, X(a.rate), y, 0.2, INK); dot(s, X(b.rate), y, i < 3 ? 0.11 : 0.2, BLUE);
      if (i > 2) {
        const lo = a.rate < b.rate ? a : b, hi = a.rate < b.rate ? b : a;
        T(s, "%" + nf(lo.rate * 100, i === 3 ? 1 : 0), X(lo.rate) - 0.75, y - 0.18, 0.6, 0.36, { fontSize: 14, align: "right", valign: "middle", color: lo === b ? BLUE : INK });
        T(s, "%" + nf(hi.rate * 100, i === 3 ? 1 : 0), X(hi.rate) + 0.15, y - 0.13, i === 3 ? 0.55 : 0.42, 0.26, { fill: { color: WHITE }, fontSize: 14, valign: "middle", color: hi === b ? BLUE : INK });
      }
    });
    T(s, "Web ve parola deneme saldırılarında 100’den az test satırı var; bu iki sonuç gürültülü.", L, 6.45, 11.9, 0.36, { fontSize: 16, bold: true });
    s.addNotes("[YEDEK] Kaynak: per_label_test.csv, 33 öznitelikli set. Normal trafikte oran, yanlış alarm verilmeyen satırların payı. DDoS, DoS ve Mirai'de iki model de saldırıların en az %99,9'unu yakalıyor. 1.000 satır için çıkarım süresi: Random Forest 1,14 ms, XGBoost 0,97 ms, karar ağacı 0,05 ms.");
  }

  // 15 A'nın sınırları
  {
    const s = slide("A", "A deneyi neyi göstermiyor?", B);
    const it = [
      ["Başka bir ağda da çalışacağını", "Verinin tamamı 105 cihazlık tek bir laboratuvardan geliyor."],
      ["Benzer kayıtların sonucu etkilemediğini", "Kopyaları çıkardık ama satırlarda cihaz kimliği ve zaman bilgisi yok; kayıt düzeyindeki sızıntıyı tümüyle dışlayamayız."],
      ["Modelin yalnızca saldırı davranışını öğrendiğini", "Bilinen kestirmeleri tek tek aradık. Birkaç özniteliğin birlikte oluşturduğu kestirmeler kalmış olabilir."],
      ["DDoS ile DoS’un ayırt edilebildiğini", "32.215 grupta ölçümler aynı, etiketler farklıydı; çoğu aynı saldırının DDoS ve DoS sürümleri."],
      ["Makaledeki sonuçtan iyi ya da kötü olduğunu", "Veri sürümü, bölme yöntemi ve ölçüt farklı [Neto2023]."],
      ["B deneyindeki sistemin başarılı olduğunu", "Veri, izlenen katman ve öğrenme biçimi farklı."],
    ];
    it.forEach(([a, b], i) => {
      const y = 1.4 + i * 0.92;
      if (i) hline(s, L, y - 0.08, RX - L, GREY, 0.5);
      T(s, a, L, y, 5.0, 0.76, { fontSize: 18, bold: true, fontFace: HEAD, valign: "middle" });
      T(s, b, 6.0, y, 6.63, 0.76, { fontSize: 16, valign: "middle" });
    });
    s.addNotes("[YEDEK] Makale, rastgele bölmeyle Random Forest için 0,9968 ikili doğruluk veriyor [Neto2023]. Bizim verimiz 39 öznitelikli sürüm; kopyalar çıkarıldı ve makro F1 raporlandı. Bu yüzden iki sonucu kıyaslamıyoruz.");
  }

  // 16 Test ortamı
  {
    const s = slide("S", "Dedektörler neye bakıyor, neyle sınandı?", B);
    T(s, "8 öznitelik", L, 1.3, 5, 0.4, { fontSize: 20, bold: true, fontFace: HEAD, color: BLUE });
    T(s, "Cihaz başına son 5 saniye, her saniye yeniden", L, 1.7, 5, 0.32, { fontSize: 14, color: MUTED });
    const f = [["message_count", "mesaj sayısı"], ["total_payload_bytes", "toplam boyut"], ["mean_payload", "ortalama boyut"], ["std_payload", "boyuttaki değişkenlik"], ["mean_iat", "ortalama mesaj aralığı"], ["std_iat", "aralıktaki değişkenlik"], ["unique_topics", "farklı konu sayısı"], ["unexpected_topic_ratio", "izinsiz konu oranı"]];
    f.forEach(([a, b], i) => { const y = 2.15 + i * 0.41; T(s, b, L, y, 2.55, 0.36, { fontSize: 16, valign: "middle" }); T(s, a, 3.25, y, 2.7, 0.36, { fontSize: 13, fontFace: "Consolas", color: MUTED, valign: "middle" }); });
    vline(s, 6.3, 1.4, 4.0, GREY, 0.75);
    T(s, "4 senaryo", 6.65, 1.3, 5, 0.4, { fontSize: 20, bold: true, fontFace: HEAD, color: BLUE });
    T(s, "Normalde: saniyede yaklaşık 1 mesaj, ölçüm mesajı 88 bayt", 6.65, 1.7, 6, 0.32, { fontSize: 14, color: MUTED });
    const sc = [["Çok sık mesaj", "saniyede 20 mesaj", "Örnek: mesaj taşkını (DoS)", "20 sn"], ["Çok büyük mesaj", "mesaj başına 1.500–3.000 bayt", "Örnek: veri sızdırma, tampon zorlama", "20 sn"], ["İzinsiz konu", "saniyede 1 ek mesaj, ör. cmd/exec", "Örnek: yetkisiz komut gönderme", "20 sn"], ["Düzensiz aralık", "50 ms arayla 5 mesaj, 4–7 sn sessizlik", "Örnek: patlamalı, gizlenen trafik", "30 sn"]];
    sc.forEach(([a, b, e, c], i) => { const y = 2.15 + i * 0.82; if (i) hline(s, 6.65, y - 0.04, RX - 6.65, GREY, 0.5); T(s, a, 6.65, y, 1.95, 0.72, { fontSize: 16, bold: true, valign: "middle" }); T(s, [{ text: b, options: { breakLine: true } }, { text: e, options: { color: MUTED } }], 8.65, y, 3.35, 0.72, { fontSize: 14, valign: "middle" }); T(s, c, 11.9, y, 0.73, 0.72, { fontSize: 16, align: "right", valign: "middle" }); });
    hline(s, L, 5.75, RX - L, INK, 1.25);
    [["Eğitim", "20 dakika normal trafik"], ["Eşik belirleme", "ayrı bir 20 dakikalık normal kayıt, skorların %99’luk dilimi"], ["Değerlendirme", "3 oturum, 24 senaryo olayı"]].forEach(([a, b], i) => { const x = [L, 4.1, 9.1][i]; T(s, a, x, 5.9, 3.5, 0.36, { fontSize: 17, bold: true, fontFace: HEAD }); T(s, b, x, 6.27, [3.1, 4.6, 3.5][i], 0.6, { fontSize: 15 }); });
    s.addNotes("[YEDEK] Kaynak: configs/testbed.toml, src/iotguard/testbed/features.py. Simülatörün ölçüm mesajları sabit uzunluktadır; ilk sürümde sayaç büyüdükçe mesaj da uzuyordu ve model davranışı değil çalışma süresini öğrenebilirdi. Zaman bilgisi, mesajın izleme programına ulaştığı andır. İzinsiz konular: cmd/exec, config/dump, debug/shell, ota/upload. Örnekler senaryonun neye benzediğini anlatır; gerçek saldırı verisi değildir.");
  }

  // 17 Oturum zaman çizelgesi
  {
    const s = slide("S", "Bir oturumun on iki dakikası", B);
    T(s, [{ text: "Çizgi: cihazın Isolation Forest skoru.  Kesikli çizgi: eşik.  ", options: { color: MUTED } }, { text: "Mavi alan: senaryo.", options: { color: BLUE, bold: true } }], L, 1.15, 10.2, 0.36, { fontSize: 15 });
    const x = 1.9, w = RX - x, X = (t) => x + (t / D.t_max) * w;
    T(s, "Alarm", L, 1.72, 1.1, 0.32, { fontSize: 15, bold: true, valign: "middle" });
    strip(s, "hybrid", x, 1.66, w, 0.42);
    DEV.forEach((d, i) => {
      const y = 2.42 + i * 1.32, h = 1.0, lo = 0.35, hi = 0.8, Y = (v) => h - ((v - lo) / (hi - lo)) * h;
      T(s, d, L, y, 1.1, h, { fontSize: 15, bold: true, valign: "middle" });
      D.intervals.filter((v) => v.dev === d).forEach((v) => { rect(s, X(v.start), y, X(v.end) - X(v.start), h, PALE, SCN[v.scenario]); T(s, SCN[v.scenario], X((v.start + v.end) / 2) - 0.95, y - 0.25, 1.9, 0.24, { fontSize: 12, color: BLUE, bold: true, align: "center" }); });
      const p = D.if_scores[d];
      poly(s, p.map(([t, v], j) => ({ x: X(t) - x, y: Y(v), moveTo: j === 0 })), x, y, w, h, { color: INK, width: 1 }, `${d} skoru`);
      hline(s, x, y + Y(D.if_threshold), w, INK, 1, "dash");
    });
    for (let m = 0; m <= 10; m += 2) T(s, m ? `${m}. dk` : "0", X(m * 60) - (m ? 0.4 : 0), 6.12, 0.8, 0.26, { fontSize: 12, color: MUTED, align: m ? "center" : "left" });
    T(s, "Skor, senaryo yokken de eşiği aşabiliyor. Aşmalar üst üste gelince ışık boşuna yanıyor.", L, 6.45, 11.9, 0.4, { fontSize: 16, bold: true, valign: "middle" });
    source(s, "Oturum: sim_eval_04 (simülasyon).");
    s.addNotes("[YEDEK] Veri: window_scores.csv.gz, sim_eval_04. Çok büyük mesaj senaryosunda Isolation Forest skoru eşiği aşmıyor; alarmı z-skoru veriyor. Eşik 0,712.");
  }

  // 18 İzleme ekranı
  {
    const s = slide("S", "İzleme ekranı", B);
    const h = 5.35, w = (h * 2400) / 1670, y = 1.3;
    s.addImage({ path: path.join(__dirname, "assets/dashboard_live_alarm.png"), x: L, y, w, h, altText: "Canlı izleme sayfası: sim02 cihazında çok sık mesaj senaryosu, alarm kırmızı" });
    const rx = L + w + 0.35, rw = RX - rx;
    s.addImage({ path: path.join(__dirname, "assets/dashboard_event_history.png"), x: rx, y: 1.6, w: rw, h: (rw * 1410) / 2400, altText: "Olay geçmişi sayfası: üç dedektör olayı" });
    T(s, "Solda canlı izleme: alarm ışığı, cihazlar, mesaj hızı ve her dedektörün skoru.", rx, 4.2, rw, 1.0, { fontSize: 16 });
    T(s, "Üstte olay geçmişi: hangi dedektör, ne zaman, ne kadar süre uyardı?", rx, 5.2, rw, 0.9, { fontSize: 16 });
    source(s, "11 Aralık 2026 simülasyon gösteriminden ekran görüntüleri; değerlendirme verisi değildir.");
    s.addNotes("[YEDEK] Canlı gösterim açılmazsa bu ekran görüntülerini kullan ve simülasyon olduğunu söyle. Oturum: sim_demo_slides_20261211. Ekran yalnızca bu bilgisayardan (127.0.0.1) açılır ve veri tabanını salt okunur kullanır.");
  }

  // 19 Güvenlik
  {
    const s = slide("S", "Senaryolar sınırlı ve yalnızca kendi ağımızda", B, "simülasyon ve ESP32");
    T(s, "Kullandığımız değer ve yazılımın izin verdiği üst sınır", L, 1.3, 8, 0.36, { fontSize: 16, color: MUTED });
    [["Mesaj hızı", 20, 50, "saniyede 20 mesaj", "sınır 50"], ["Mesaj boyutu", 3000, 4096, "en çok 3.000 bayt", "sınır 4.096"], ["Süre", 30, 60, "en çok 30 saniye", "sınır 60"]].forEach(([a, v, m, t, lim], i) => {
      const y = 1.95 + i * 0.82, x = 3.0, w = 8.05;
      T(s, a, L, y, 2.2, 0.5, { fontSize: 18, bold: true, fontFace: HEAD, valign: "middle" });
      rect(s, x, y + 0.05, w, 0.4, WHITE, "Üst sınır"); rect(s, x, y + 0.05, (w * v) / m, 0.4, BLUE, "Kullanılan değer");
      T(s, t, x + 0.15, y + 0.05, 3, 0.4, { fontSize: 15, bold: true, color: WHITE, valign: "middle" });
      T(s, lim, x + w + 0.12, y, 1.5, 0.5, { fontSize: 17, bold: true, valign: "middle" });
    });
    hline(s, L, 4.6, RX - L, GREY, 0.75);
    const q = [["Ağ", "Trafik yalnızca kendi broker’ımıza gider: simülasyonda aynı bilgisayara, ESP32’de yalıtılmış erişim noktasına."], ["Erişim", "ESP32 ağındaki broker kullanıcı adı ve parola ister. Parolalar kod deposunda tutulmaz."], ["Etiket", "Senaryo bilgisi dedektörlere ulaşmaz; bu, birim testiyle denetlenir."]];
    q.forEach(([a, b], i) => { const x = L + i * 4.1; T(s, a, x, 4.8, 3.6, 0.4, { fontSize: 19, bold: true, fontFace: HEAD, color: BLUE }); T(s, b, x, 5.22, 3.6, 1.4, { fontSize: 16 }); });
    s.addNotes("[YEDEK] Sınırlar configs/testbed.toml [limits] bölümünde; her oturumdan önce denetlenir. ESP32 yazılımında aynı sınırlar derleme sırasında denetlenir (static_assert). Üçüncü taraf hiçbir sisteme trafik gönderilmedi.");
  }

  // 20 Karışıklık matrisleri
  {
    const s = slide("A", "Hatalar nerede yapılıyor?", B);
    T(s, "Kayda göre bölme, test kümesi: 6.287 normal, 94.885 saldırı satırı. Koyu: doğru karar, açık: hata.", L, 1.15, 10.2, 0.6, { fontSize: 15, color: MUTED });
    [["dummy", "Hep “saldırı”"], ["decision_tree", "Karar ağacı"], ["random_forest", "Random Forest"], ["xgboost", "XGBoost"]].forEach(([k, name], i) => {
      const m = met("S2_capture", k), c = 1.24, x = 2.15 + i * 2.68, y = 2.75;
      T(s, name, x, 1.95, 2.5, 0.4, { fontSize: 18, bold: true, fontFace: HEAD });
      T(s, "“normal”", x, 2.38, c, 0.3, { fontSize: 13, color: MUTED, align: "center" }); T(s, "“saldırı”", x + c, 2.38, c, 0.3, { fontSize: 13, color: MUTED, align: "center" });
      const cell = (cx, cy, v, tot, ok) => s.addText([{ text: "%" + nf((v / tot) * 100, 1), options: { fontSize: 20, bold: true, breakLine: true } }, { text: nf(v), options: { fontSize: 13 } }], { shape: S.RECTANGLE, x: cx, y: cy, w: c - 0.04, h: c - 0.04, fill: { color: ok ? (v ? BLUE : GREY) : TINT }, color: ok && v ? WHITE : INK, align: "center", valign: "middle", margin: 0, fontFace: HEAD, objectName: name });
      const N0 = m.tn + m.fp, N1 = m.fn + m.tp;
      cell(x, y, m.tn, N0, true); cell(x + c, y, m.fp, N0, false); cell(x, y + c, m.fn, N1, false); cell(x + c, y + c, m.tp, N1, true);
    });
    T(s, "modelin kararı", 0.5, 2.38, 1.5, 0.3, { fontSize: 13, color: MUTED, align: "right" });
    T(s, "gerçekte\nnormal", L, 2.75, 1.3, 1.2, { fontSize: 15, valign: "middle", align: "right" }); T(s, "gerçekte\nsaldırı", L, 3.99, 1.3, 1.2, { fontSize: 15, valign: "middle", align: "right" });
    T(s, "Random Forest 437, XGBoost 157 normal satıra yanlış alarm veriyor. Buna karşılık Random Forest 1.122, XGBoost 1.610 saldırıyı kaçırıyor.", L, 5.7, 11.6, 0.8, { fontSize: 19, bold: true, fontFace: HEAD });
    s.addNotes("[YEDEK] Kaynak: metrics.csv, kayda göre bölme, 33 öznitelikli set. Yüzdeler satır içinde: gerçek sınıfın ne kadarı hangi kararı aldı.");
  }

  // 21 Gecikme
  {
    const s = slide("S", "Uyarı, senaryodan ne kadar sonra geliyor?", B);
    T(s, "Her nokta bir olay: senaryonun başlamasından o dedektörün ilk uyarısına kadar geçen süre. Dik çizgi ortanca.", L, 1.15, 10.2, 0.6, { fontSize: 15, color: MUTED });
    const x0 = 5.6, x1 = 12.3, X = (v) => x0 + (v / 4) * (x1 - x0), y0 = 2.3; let y = y0;
    const pts = Object.keys(SCN).flatMap((sc) => DET.map(([k, nm]) => ({ sc, k, nm, e: D.events.filter((q) => q.scenario === sc && q.detector === k && q.detected) })));
    const rh = 0.33, gh = 0.14, H = 12 * rh + 3 * gh;
    for (let v = 0; v <= 4; v++) { vline(s, X(v), y0 - 0.05, H + 0.1, GREY, 0.5); T(s, v ? `${v} sn` : "0", X(v) - 0.4, y0 - 0.37, 0.8, 0.28, { fontSize: 13, color: MUTED, align: "center" }); }
    pts.forEach((p, i) => {
      if (i % 3 === 0) { if (i) { y += gh; } T(s, SCN[p.sc], L, y, 2.4, 3 * rh, { fontSize: 17, bold: true, fontFace: HEAD, valign: "middle" }); }
      T(s, p.nm, 3.5, y, 1.9, rh, { fontSize: 14, valign: "middle", color: p.k === "baseline_zscore" ? BLUE : INK });
      const c = p.k === "baseline_zscore" ? BLUE : INK, l = p.e.map((q) => q.latency_s).sort((a, b) => a - b);
      if (!l.length) T(s, "yakalamadı", X(0) + 0.1, y, 3, rh, { fontSize: 13, italic: true, color: MUTED, valign: "middle" });
      else { l.forEach((v) => s.addShape(S.OVAL, { x: X(v) - 0.07, y: y + rh / 2 - 0.07, w: 0.14, h: 0.14, fill: { color: c, transparency: 35 }, objectName: `${p.nm}: ${nf(v, 2)} sn` })); const md = (l[2] + l[3]) / 2; vline(s, X(md), y + 0.03, rh - 0.06, c, 2.5); }
      y += rh;
    });
    source(s, "24 simülasyon olayı. Süreler dedektörlerin ilk uyarısına ait; alarmın kırmızıya dönmesi daha uzun sürer.");
    s.addNotes("[YEDEK] Kaynak: event_detection.csv (live). z-skorunun ortancaları 0,80–1,05 sn. Yeni kuralda kırmızıya ulaşmanın ortancası 2,8 sn, en uzunu 3,8 sn. İzleme programı uyarıyı pencere bittikten yaklaşık 15 ms sonra yayınlıyor. Kayıttan yeniden hesaplanan skorlar canlı skorlarla birebir aynı.");
  }

  // 22 Tüm sonuçlar
  {
    const s = slide("A", "A deneyinin tüm test sonuçları", B);
    const H = (t, al = "right") => ({ text: t, options: { bold: true, color: MUTED, align: al, border: [{ type: "none" }, { type: "none" }, { type: "solid", color: HEX.ink, pt: 1.25 }, { type: "none" }] } });
    const rows = [[H("Bölme", "left"), H("Öznitelik"), H("Model", "left"), H("Makro F1"), H("Yanlış alarm"), H("Kaçırma"), H("ROC-AUC"), H("Süre (ms)")]];
    const mn = { dummy: "Hep “saldırı”", decision_tree: "Karar ağacı", random_forest: "Random Forest", xgboost: "XGBoost" };
    for (const [sch, sn] of [["S1_random", "Rastgele"], ["S2_capture", "Kayda göre"]]) for (const [fs, fn] of [["F0_full", "39"], ["F1_no_window_count", "33"]]) for (const k of Object.keys(mn)) {
      if (k === "dummy" && fn === "33") continue;
      const m = met(sch, k, fs), best = k === "random_forest", last = k === "xgboost";
      const bd = [{ type: "none" }, { type: "none" }, last ? { type: "solid", color: HEX.grey, pt: 0.75 } : { type: "none" }, { type: "none" }];
      const c = (t, al = "right", o = {}) => ({ text: t, options: { align: al, border: bd, ...o } });
      rows.push([c(sn, "left"), c(fn), c(mn[k], "left"), c(nf(m.f1_macro, 3), "right", best ? { bold: true, color: BLUE } : {}), c(nf(m.fpr, 3), "right", last ? { bold: true, color: BLUE } : {}), c(nf(m.fnr, 3)), c(nf(m.roc_auc, 3)), c(k === "dummy" ? "–" : nf(m.infer_ms_per_1k, 2))]);
    }
    s.addTable(rows, { x: L, y: 1.4, w: RX - L, colW: [1.5, 1.2, 2.2, 1.35, 1.55, 1.35, 1.25, 1.533], rowH: 0.335, fontSize: 14, fontFace: "Segoe UI", color: INK, valign: "middle", margin: [0.02, 0.08, 0.02, 0.08] });
    T(s, "Mavi: o gruptaki en yüksek makro F1 ve en düşük yanlış alarm oranı. Süre: 1.000 satır için çıkarım.", L, 6.6, 11.9, 0.32, { fontSize: 14, color: MUTED });
    s.addNotes("[YEDEK] Kaynak: metrics.csv. Yanlış alarm = FPR, kaçırma = FNR. Hiçbir öznitelik kestirme eşiğine ulaşmadığı için üçüncü öznitelik seti (F2) 33 öznitelikli setle aynı; ayrıca gösterilmedi. Süreler tek çalıştırmaya ait, yaklaşık değerlerdir.");
  }

  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.PPTX_SKILL_THEME || "./apply_theme.js");
  await applyTheme(OUT, THEME);
  // proofing language: Turkish
  const JSZip = require("jszip"), z = await JSZip.loadAsync(fs.readFileSync(OUT));
  for (const f of Object.keys(z.files).filter((k) => /^ppt\/(slides|slideLayouts|notesSlides)\/[^/]+\.xml$/.test(k)))
    z.file(f, (await z.file(f).async("string")).replace(/lang="en-US"/g, 'lang="tr-TR"'));
  fs.writeFileSync(OUT, await z.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
