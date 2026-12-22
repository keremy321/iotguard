// IoTGuard — Turkish presentation generator (pptxgenjs), 10-minute version (10 main slides + backup).
// Every number on the slides comes from results/ (see the speaker notes for the file of each one).
// Hardware = live demonstration with one ESP32 only; no quantitative hardware evaluation is reported.
// The previous 24-slide version is in docs/presentation/archive/build_deck_v2_24slayt.js.
//
//   NODE_PATH=<folder with node_modules: pptxgenjs react react-dom react-icons sharp> node docs/presentation/build_deck.js
//
// Output: docs/presentation/IoTGuard_sunum.pptx (run from the repository root).

const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa6");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT = path.join(__dirname, "IoTGuard_sunum.pptx");
const R = (p) => path.join(ROOT, p);

// ---------- palette (dark SOC theme, same surfaces as the Streamlit dashboard) ----------
const BG = "0D1117", SURF = "161B22", SURF2 = "1F2630", LINE = "30363D";
const TXT = "E6EDF3", MUTED = "8B949E", WHITE = "FFFFFF";
const CYAN = "39C5CF", VIOLET = "A371F7", GREEN = "3FB950", AMBER = "E3B341", RED = "F85149";
const FIGBG = "191919";
// series colours = the repository figures / dashboard (identity follows the entity)
const M_DUMMY = "6E7681", M_DT = "3389E8", M_RF = "E8692A", M_XGB = "00A88A";
const D_RULE = "3389E8", D_Z = "E8692A", D_IF = "00A88A";
const MONO = "Courier New";

const THEME = {
  name: "IoTGuard Dark",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: TXT, lt1: BG, dk2: "C9D1D9", lt2: SURF,
    accent1: CYAN, accent2: VIOLET, accent3: GREEN, accent4: AMBER, accent5: RED, accent6: M_RF,
    hlink: "58A6FF", folHlink: VIOLET,
  },
};

// ---------- icons ----------
async function icon(name, color, size = 256) {
  const Comp = fa[name];
  if (!Comp) throw new Error("missing icon " + name);
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).resize(size, size).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
  pres.author = "Kerem Yılmaz, Muhammet Burak Asarcıklı";
  pres.title = "IoTGuard — IoT Ağlarında Saldırı ve Anomali Tespiti";
  pres.subject = "IoT dersi projesi sunumu (10 dk)";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

  // ---------- layouts ----------
  pres.defineSlideMaster({
    title: "IG_TITLE",
    background: { color: BG },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.95, w: 8.2, h: 1.35, fontSize: 66, bold: true, color: WHITE, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "IG_CONTENT",
    background: { color: BG },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.72, w: 12.13, h: 0.78, fontSize: 32, bold: true, color: WHITE, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "IoTGuard · Kerem Yılmaz & Muhammet Burak Asarcıklı", options: { x: 0.6, y: 7.02, w: 8, h: 0.3, fontSize: 10, color: MUTED, margin: 0 } } },
    ],
    slideNumber: { x: 12.23, y: 7.02, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: "right" },
  });

  // ---------- icon cache ----------
  const I = {};
  const need = {
    shield: ["FaShieldHalved", CYAN], secret: ["FaUserSecret", CYAN], chip: ["FaMicrochip", CYAN], chart: ["FaChartLine", CYAN],
    db: ["FaDatabase", VIOLET], net: ["FaNetworkWired", VIOLET], layers: ["FaLayerGroup", VIOLET], scale: ["FaScaleBalanced", VIOLET],
    gauge: ["FaGaugeHigh", CYAN], weight: ["FaWeightHanging", CYAN], route: ["FaRoute", CYAN], wave: ["FaWaveSquare", CYAN],
    eye: ["FaEye", AMBER], ban: ["FaBan", AMBER], lock: ["FaLock", GREEN], copy: ["FaCopy", VIOLET], banV: ["FaBan", VIOLET],
    search: ["FaMagnifyingGlass", VIOLET], clock: ["FaClock", VIOLET], tags: ["FaTags", VIOLET], filter: ["FaFilter", VIOLET],
    flask: ["FaFlask", VIOLET], scaleV: ["FaScaleBalanced", VIOLET], desktop: ["FaDesktop", CYAN], server: ["FaServer", CYAN],
    dbC: ["FaDatabase", CYAN], chartC: ["FaChartLine", CYAN], check: ["FaCheck", GREEN], tempC: ["FaTemperatureHalf", CYAN],
    userShield: ["FaUserShield", CYAN], codeBranch: ["FaCodeBranch", CYAN], flaskC: ["FaFlask", CYAN], warn: ["FaTriangleExclamation", AMBER],
    labA: ["FaDatabase", VIOLET], labB: ["FaTowerBroadcast", CYAN], hand: ["FaHandPointer", CYAN],
  };
  for (const [k, [n, c]] of Object.entries(need)) I[k] = await icon(n, c);

  // ---------- helpers ----------
  const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: TXT, valign: "top" }, o));
  const card = (s, x, y, w, h, o = {}) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || SURF, transparency: o.transparency || 0 },
    line: { color: o.line || LINE, width: o.lineW || 0.75, dashType: o.dash || "solid" }, objectName: o.name,
  });
  const dot = (s, x, y, d, color, glow = false, transparency = 0) => s.addShape(pres.shapes.OVAL, {
    x, y, w: d, h: d, fill: { color, transparency }, line: { color, width: 0.5, transparency },
    shadow: glow ? { type: "outer", color, blur: Math.round(d * 18), offset: 0, angle: 90, opacity: 0.65 } : undefined,
  });
  const tag = (s, label, color) => {
    dot(s, 0.6, 0.445, 0.13, color);
    T(s, label, { x: 0.83, y: 0.36, w: 9, h: 0.3, fontSize: 12, bold: true, color: MUTED, fontFace: MONO, charSpacing: 1, valign: "middle" });
  };
  const iconIn = (s, data, x, y, d, ring) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: ring, transparency: 82 }, line: { color: ring, width: 0.75, transparency: 50 } });
    s.addImage({ data, x: x + d * 0.24, y: y + d * 0.24, w: d * 0.52, h: d * 0.52 });
  };
  const arrow = (s, x, y, w, h, o = {}) => s.addShape(pres.shapes.LINE, {
    x, y, w, h, flipV: !!o.flipV, line: { color: o.color || MUTED, width: o.width || 1.5, endArrowType: "triangle", dashType: o.dash || "solid" },
  });
  const content = (title, section, tagLabel, tagColor) => {
    const s = pres.addSlide({ masterName: "IG_CONTENT", sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    tag(s, tagLabel, tagColor);
    return s;
  };
  const band = (s, y, h, color, ic, text, fontSize = 15) => {
    card(s, 0.6, y, 12.13, h, { fill: color, transparency: 88, line: color, name: "Uyarı bandı" });
    s.addImage({ data: ic, x: 0.85, y: y + (h - 0.36) / 2, w: 0.36, h: 0.36 });
    T(s, text, { x: 1.4, y, w: 11.15, h, fontSize, bold: true, color, valign: "middle" });
  };
  const chartBase = (title) => ({
    chartArea: { fill: { color: SURF } }, plotArea: { fill: { color: SURF } },
    showTitle: true, title, titleColor: TXT, titleFontSize: 14, titleFontFace: "+mn-lt",
    catAxisLabelColor: TXT, valAxisLabelColor: MUTED, catAxisLabelFontSize: 13, valAxisLabelFontSize: 12,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    catAxisLineShow: true, catAxisLineColor: LINE, valAxisLineShow: false,
    valGridLine: { color: LINE, size: 0.75 }, catGridLine: { style: "none" },
    showValue: true, dataLabelColor: TXT, dataLabelFontSize: 12, dataLabelFontFace: "+mn-lt",
    showLegend: true, legendPos: "t", legendColor: TXT, legendFontSize: 13, legendFontFace: "+mn-lt",
  });
  const TOTAL = "Toplam ~10 dk (demo dahil): Kerem ~5 dk, Burak ~3 dk, demo ~2 dk. ";

  // =====================================================================================
  // 1 — Title
  // =====================================================================================
  {
    pres.addSection({ title: "Giriş" });
    const s = pres.addSlide({ masterName: "IG_TITLE", sectionTitle: "Giriş" });
    T(s, "DERS PROJESİ · ARALIK 2026", { x: 0.8, y: 1.45, w: 8, h: 0.35, fontSize: 14, bold: true, color: CYAN, fontFace: MONO, charSpacing: 2 });
    s.addText("IoTGuard", { placeholder: "title" });
    T(s, "IoT Ağlarında Saldırı ve Anomali Tespiti", { x: 0.8, y: 3.4, w: 8.4, h: 0.6, fontSize: 30, color: TXT });
    T(s, "Çevrimdışı NIDS (CICIoT2023)  ·  Canlı MQTT davranışsal izleme  ·  ESP32 ile canlı demo",
      { x: 0.8, y: 4.08, w: 8.4, h: 0.4, fontSize: 17, color: MUTED });
    [["Kerem Yılmaz", "23120205035"], ["Muhammet Burak Asarcıklı", "23120205038"]].forEach(([n, id], i) => {
      const x = 0.8 + i * 3.6;
      T(s, n, { x, y: 4.85, w: i ? 4.8 : 3.4, h: 0.42, fontSize: 20, bold: true, color: WHITE });
      T(s, "Öğrenci no: " + id, { x, y: 5.3, w: 3.4, h: 0.34, fontSize: 16, color: TXT });
    });
    T(s, "İstanbul Medeniyet Üniversitesi  ·  Bilgisayar Mühendisliği", { x: 0.8, y: 5.95, w: 8.4, h: 0.38, fontSize: 17, bold: true, color: TXT });
    T(s, "Ders: Nesnelerin İnterneti (IoT)", { x: 0.8, y: 6.36, w: 8.4, h: 0.35, fontSize: 15, color: MUTED });
    card(s, 9.85, 1.2, 2.3, 5.0, { fill: SURF, name: "Alarm paneli" });
    dot(s, 10.4, 1.65, 1.2, GREEN, true);
    dot(s, 10.4, 3.1, 1.2, AMBER, false, 78);
    dot(s, 10.4, 4.55, 1.2, RED, false, 78);
    T(s, "yeşil · sarı · kırmızı", { x: 9.85, y: 6.3, w: 2.3, h: 0.3, fontSize: 12, color: MUTED, align: "center" });
    s.addNotes(
      "[KEREM · ~0:20] " + TOTAL +
      "Merhaba, ben Kerem Yılmaz, bu da Muhammet Burak Asarcıklı. Projemiz IoTGuard: IoT ağlarında saldırı ve anomali tespiti. " +
      "Sağdaki üç ışık, birazdan canlı göreceğiniz alarm göstergesi: yeşil normal, sarı uyarı, kırmızı alarm.");
  }

  // =====================================================================================
  // 2 — Problem + two experiments
  // =====================================================================================
  {
    const s = content("IoT cihazları kolay hedef: iki ayrı deneyle inceledik", "Giriş", "GİRİŞ · PROBLEM", TXT);
    const rows = [
      [I.secret, "Zayıf parola, güncellenmeyen yazılım", "Mirai botnet'i bu cihazları büyük DDoS saldırılarında kullandı [Kolias2017]"],
      [I.chip, "Cihazda güvenlik yazılımı çalışmaz", "Kısıtlı işlemci ve bellek → izlemeyi ağa ve MQTT broker'ına taşıyoruz"],
      [I.chart, "Yüksek doğruluk ≠ güvenilir sonuç", "Veri sızıntısı ve kısayol öğrenme skorları şişirebilir [Arp2022]"],
    ];
    rows.forEach(([ic, h, d], i) => {
      const y = 1.9 + i * 1.4;
      iconIn(s, ic, 0.6, y, 0.8, CYAN);
      T(s, h, { x: 1.65, y: y - 0.02, w: 4.95, h: 0.4, fontSize: 18, bold: true, color: WHITE });
      T(s, d, { x: 1.65, y: y + 0.42, w: 4.95, h: 0.75, fontSize: 15, color: MUTED });
    });
    const ex = [
      [I.labA, VIOLET, "DENEY A · Çevrimdışı NIDS", "CICIoT2023 laboratuvar verisi · ağ katmanı · denetimli sınıflandırma",
        "Veri sızıntısı kontrol edilince klasik ML saldırıyı ne kadar iyi ayırt ediyor?"],
      [I.labB, CYAN, "DENEY B · Canlı MQTT izleme", "Kendi test ortamımız (simülatör + 1 ESP32) · uygulama katmanı",
        "Yalnızca normal trafikle eğitilen dedektörler anomaliyi canlı yakalayıp güvenilir alarm verebilir mi?"],
    ];
    ex.forEach(([ic, c, h, d, q], i) => {
      const y = 1.8 + i * 2.1;
      card(s, 6.9, y, 5.83, 1.9, { name: h });
      iconIn(s, ic, 7.15, y + 0.2, 0.55, c);
      T(s, h, { x: 7.85, y: y + 0.2, w: 4.7, h: 0.55, fontSize: 17, bold: true, color: c, valign: "middle" });
      T(s, d, { x: 7.15, y: y + 0.85, w: 5.4, h: 0.35, fontSize: 14, color: MUTED });
      T(s, q, { x: 7.15, y: y + 1.2, w: 5.4, h: 0.6, fontSize: 14, color: TXT });
    });
    band(s, 6.05, 0.65, AMBER, I.ban, "Deney A, Deney B'yi doğrulamaz  ·  Simülasyon ve donanım ayrı modellerle, ayrı raporlanır");
    s.addNotes(
      "[KEREM · ~1:00] IoT cihazları zayıf parolalarla geliyor, yazılımları güncellenmiyor; Mirai bunları büyük DDoS saldırılarında kullandı. " +
      "Cihazların üzerinde güvenlik yazılımı çalıştıramadığımız için izlemeyi ağa ve MQTT broker'ına taşıyoruz. " +
      "Üçüncü nokta metodolojik: literatürdeki çok yüksek doğruluklar veri sızıntısıyla şişebiliyor. " +
      "Bu yüzden iki ayrı deney yaptık. Deney A: hazır bir laboratuvar veri setinde, sızıntıyı kontrol ederek klasik ML. " +
      "Deney B: kendi MQTT ortamımızda, yalnızca normal trafikle eğitilen dedektörlerle canlı anomali tespiti. " +
      "Veri, katman ve öğrenme düzeni farklı; bu yüzden Deney A'nın skorları Deney B'yi doğrulamaz. Deney A'yı Burak anlatacak.");
  }

  // =====================================================================================
  // 3 — Experiment A pipeline
  // =====================================================================================
  {
    pres.addSection({ title: "Deney A" });
    const s = content("Veri hattı: 46,6 milyon satırdan 661.831 benzersiz örneğe", "Deney A", "DENEY A · VERİ HATTI", VIOLET);
    const st = [
      ["46.649.056", "satır · 309 CSV dosyası (tam sürüm)"],
      ["1.000.862", "seed'li tekdüze örnekleme, oran ≈ 0,0214 · sınıf kotası yok"],
      ["1.000.842", "temizlik: Rate'te sonsuz değer olan 20 satır atıldı"],
      ["661.831", "benzersiz vektör · %3,53 benign · bölmeler arası birebir örtüşme = 0"],
    ];
    const w = (12.13 - 3 * 0.45) / 4;
    st.forEach(([n, d], i) => {
      const x = 0.6 + i * (w + 0.45), y = 1.8;
      const last = i === 3;
      card(s, x, y, w, 1.95, { line: last ? VIOLET : LINE, lineW: last ? 1.5 : 0.75, name: "Adım " + (i + 1) });
      T(s, n, { x: x + 0.25, y: y + 0.22, w: w - 0.5, h: 0.6, fontSize: 28, bold: true, color: last ? VIOLET : WHITE });
      T(s, d, { x: x + 0.25, y: y + 0.88, w: w - 0.5, h: 0.95, fontSize: 13, color: MUTED });
      if (i < 3) arrow(s, x + w + 0.07, y + 0.97, 0.31, 0, { color: MUTED });
    });
    const call = [
      [I.copy, "402.665", "satır (%40) birebir kopya gruplarındaydı. Kopyalar bölmeden önce teke indirildi; yoksa test ezberle kazanılır."],
      [I.banV, "32.215", "çelişkili etiketli grup (çoğu DDoS↔DoS aynı taşkın) tamamen silindi."],
      [I.search, "2 bölme", "S1 rastgele katmanlı · S2 dosya/blok ayrık. Kısayol denetimi ve öznitelik setleri testten önce donduruldu."],
    ];
    const cw = (12.13 - 2 * 0.3) / 3;
    call.forEach(([ic, n, d], i) => {
      const x = 0.6 + i * (cw + 0.3), y = 4.1;
      card(s, x, y, cw, 2.6, { name: n });
      iconIn(s, ic, x + 0.25, y + 0.28, 0.7, VIOLET);
      T(s, n, { x: x + 1.12, y: y + 0.3, w: cw - 1.35, h: 0.65, fontSize: 28, bold: true, color: WHITE, valign: "middle" });
      T(s, d, { x: x + 0.25, y: y + 1.15, w: cw - 0.5, h: 1.3, fontSize: 14, color: TXT });
    });
    s.addNotes(
      "[BURAK · ~1:00] Kaynak: results/offline/final/prepare_report.json, dedup_report.json, split_report.json. " +
      "CICIoT2023'ün 309 dosyasında 46,6 milyon satır var; sınıf kotası koymadan yaklaşık 1 milyon satır örnekledik. " +
      "En önemli nokta kopyalar: 402.665 satır başka satırlarla birebir aynıydı. Bölmeden önce kaldırmazsak aynı satır hem eğitimde hem testte olur ve test ezberle kazanılır. " +
      "Aynı vektöre farklı etiket verilmiş 32.215 grubu da sildik. Sonuçta 661.831 benzersiz satır kaldı. " +
      "İki bölme kullandık: rastgele ve dosya/zaman bloğu ayrık. Kısayol denetimini ve öznitelik setlerini test sonuçlarını görmeden dondurduk.");
  }

  // =====================================================================================
  // 4 — Experiment A results
  // =====================================================================================
  {
    const s = content("Sonuçlar: en iyi macro-F1 0,937; doğruluk yanıltıcı", "Deney A", "DENEY A · SONUÇLAR", VIOLET);
    card(s, 0.6, 1.8, 7.6, 4.95, { name: "macro-F1 grafiği" });
    const cats = ["S1 · rastgele", "S2 · hibrit"];
    s.addChart(pres.charts.BAR, [
      { name: "Dummy", labels: cats, values: [0.4910, 0.4840] },
      { name: "Karar Ağacı", labels: cats, values: [0.8892, 0.9240] },
      { name: "Random Forest", labels: cats, values: [0.9144, 0.9371] },
      { name: "XGBoost", labels: cats, values: [0.9081, 0.9323] },
    ], Object.assign(chartBase("macro-F1 · test kümesi · F1 öznitelik seti (33)"), {
      x: 0.7, y: 1.9, w: 7.4, h: 4.75, barDir: "col", barGrouping: "clustered", chartColors: [M_DUMMY, M_DT, M_RF, M_XGB],
      valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.000",
      dataLabelPosition: "outEnd", barGapWidthPct: 70, catAxisLabelFontSize: 14,
    }));
    const st = [
      ["%96,5", "Dummy'nin doğruluğu (S1) — hiçbir şey öğrenmeden. Bu yüzden macro-F1 raporluyoruz."],
      ["0,070 · 0,025", "FPR (S2): Random Forest benign trafiğin %7'sini alarm sayıyor, XGBoost %2,5."],
      ["≈ %100", "DDoS, DoS, Mirai yakalanıyor; Recon, Web, BruteForce zor (RF %61–71, XGB %37–46)."],
    ];
    st.forEach(([n, d], i) => {
      const y = 1.8 + i * 1.7;
      card(s, 8.5, y, 4.23, 1.55, { name: n });
      T(s, n, { x: 8.75, y: y + 0.15, w: 3.8, h: 0.55, fontSize: 28, bold: true, color: VIOLET });
      T(s, d, { x: 8.75, y: y + 0.72, w: 3.8, h: 0.75, fontSize: 13.5, color: TXT });
    });
    s.addNotes(
      "[BURAK · ~1:15] Kaynak: results/offline/final/metrics.csv ve per_label_test.csv (F1 seti). " +
      "Modeller doğrulama macro-F1'ine göre seçildi, test kümesinde bir kez değerlendirildi. En iyi Random Forest: S1'de 0,914, S2'de 0,937; XGBoost çok yakın. " +
      "Doğruluğu göstermiyoruz: saldırı çoğunlukta olduğu için hiçbir şey öğrenmeyen Dummy bile %96,5 doğruluk alıyor. " +
      "Ödünleşim: RF düşük hacimli saldırıları (Recon, Web, BruteForce) daha iyi yakalıyor ama benign trafiğin %7'sini alarm sayıyor; XGBoost %2,5. Hacimsel saldırılar ikisinde de ~%100. " +
      "Sınır: bu laboratuvar verisi; kayıt seviyesindeki sızıntıyı ve kısayolları tamamen dışlayamıyoruz. Şimdi Deney B için sözü Kerem'e bırakıyorum.");
  }

  // =====================================================================================
  // 5 — Experiment B architecture
  // =====================================================================================
  {
    pres.addSection({ title: "Deney B" });
    const s = content("Mimari: cihazdan sanal alarma uçtan uca", "Deney B", "DENEY B · MİMARİ", CYAN);
    const box = (x, y, w, h, ic, title, sub, o = {}) => {
      card(s, x, y, w, h, { line: o.line || LINE, lineW: o.lineW || 0.75, name: title });
      if (ic) s.addImage({ data: ic, x: x + 0.2, y: y + 0.2, w: 0.36, h: 0.36 });
      T(s, title, { x: x + (ic ? 0.66 : 0.2), y: y + 0.16, w: w - (ic ? 0.8 : 0.4), h: 0.42, fontSize: 15, bold: true, color: WHITE, valign: "middle" });
      if (sub) T(s, sub, { x: x + 0.2, y: y + 0.62, w: w - 0.4, h: h - 0.7, fontSize: 12.5, color: MUTED });
    };
    box(0.6, 1.95, 2.45, 1.55, I.desktop, "Simülatör", "3 sanal cihaz · seed'li · ölçülen sonuçlar");
    box(0.6, 3.75, 2.45, 1.55, I.chip, "ESP32 · node02", "Telemetri 1 s (sentetik sıcaklık/nem) + seri komutla senaryo · canlı demo");
    T(s, "Senaryo başlangıç/bitişi → iotguard/control (yalnızca yer gerçeği)", { x: 0.6, y: 5.5, w: 2.6, h: 0.95, fontSize: 12.5, color: MUTED });
    box(3.55, 2.85, 1.95, 1.55, I.server, "Mosquitto", "MQTT 3.1.1 · parola · yalıtılmış ağ");
    arrow(s, 3.05, 2.72, 0.5, 0.68);
    arrow(s, 3.05, 3.85, 0.5, 0.68, { flipV: true });
    arrow(s, 5.5, 3.62, 0.45, 0);
    card(s, 5.95, 1.95, 3.4, 3.4, { line: CYAN, lineW: 1.5, name: "Monitör" });
    T(s, "Monitör (Python, paho-mqtt)", { x: 6.15, y: 2.08, w: 3.0, h: 0.4, fontSize: 15, bold: true, color: WHITE });
    const steps = ["5 s pencere · 1 s adım", "Cihaz başına 8 öznitelik", "Kural · z-skor · Isolation Forest", "Hibrit alarm politikası"];
    steps.forEach((t, i) => {
      const y = 2.6 + i * 0.66;
      card(s, 6.15, y, 3.0, 0.5, { fill: SURF2 });
      T(s, t, { x: 6.3, y, w: 2.8, h: 0.5, fontSize: 13, color: TXT, valign: "middle" });
      if (i < 3) arrow(s, 7.65, y + 0.5, 0, 0.16, { width: 1 });
    });
    T(s, "Etiketler / control konusu hiçbir zaman öznitelik değildir (birim testi)", { x: 5.95, y: 5.5, w: 3.4, h: 0.95, fontSize: 12.5, color: MUTED });
    const out = (y, ic, title, sub) => {
      card(s, 9.85, y, 2.88, 0.95, { name: title });
      s.addImage({ data: ic, x: 10.05, y: y + 0.17, w: 0.32, h: 0.32 });
      T(s, title, { x: 10.5, y: y + 0.12, w: 2.1, h: 0.4, fontSize: 15, bold: true, color: WHITE, valign: "middle" });
      T(s, sub, { x: 10.05, y: y + 0.55, w: 2.6, h: 0.32, fontSize: 12, color: MUTED });
    };
    out(1.95, I.dbC, "SQLite", "ham mesaj · skor · olay");
    out(3.2, I.chartC, "Dashboard", "Streamlit · DB salt okunur");
    out(4.45, I.chartC, "Sanal alarm", "alarm/state abonesi · 2 s kalp atışı");
    card(s, 9.85, 5.7, 2.88, 0.95, { name: "Alarm durumu" });
    T(s, "Alarm lambası", { x: 10.05, y: 5.7, w: 1.5, h: 0.95, fontSize: 15, bold: true, color: WHITE, valign: "middle" });
    dot(s, 11.55, 6.04, 0.28, GREEN, true); dot(s, 11.9, 6.04, 0.28, AMBER, false, 70); dot(s, 12.25, 6.04, 0.28, RED, false, 70);
    arrow(s, 9.35, 2.42, 0.5, 0);
    arrow(s, 11.29, 2.9, 0, 0.3);
    arrow(s, 9.35, 4.92, 0.5, 0);
    arrow(s, 11.29, 5.4, 0, 0.3);
    s.addNotes(
      "[KEREM · ~1:00] Soldan sağa: mesajlar iki kaynaktan geliyor. Ölçülen sonuçlar için seed'li bir simülatör (3 sanal cihaz), canlı demo için ESP32; ikisi de aynı konu ve yük formatını kullanıyor. " +
      "ESP32'nin DHT22 sensörü okuma vermediği için sıcaklık/nem değerlerini ESP32 kendisi sentetik olarak üretiyor; Wi-Fi, MQTT ve mesaj zamanlaması gerçek. " +
      "Mosquitto broker yalıtılmış ağda, parolayla çalışıyor. Monitör cihaz başına 5 saniyelik kayan pencerelerde 8 öznitelik hesaplıyor (mesaj sayısı, yük boyutu, mesajlar arası süre, konu çeşitliliği), " +
      "üç dedektörü çalıştırıyor ve hibrit alarm politikasını uyguluyor. Alarm durumu MQTT ile yayınlanıyor ve dashboard'daki sanal alarm bunu gösteriyor; fiziksel alarm cihazımız yok. " +
      "Dört sınırlı senaryomuz var: yüksek hız, büyük yük, izinsiz konu ve düzensiz aralık; hepsi en fazla 50 mesaj/s, 4 KB ve 60 saniye, yalnızca kendi broker'ımızda. " +
      "Senaryo etiketleri sadece değerlendirme için kaydediliyor, modele hiç girmiyor.");
  }

  // =====================================================================================
  // 6 — Detector comparison
  // =====================================================================================
  {
    const s = content("z-skor her senaryoyu yakaladı; Isolation Forest doydu", "Deney B", "DENEY B · DEDEKTÖRLER (SİMÜLASYON)", CYAN);
    card(s, 0.6, 1.8, 7.4, 4.95, { name: "Recall grafiği" });
    const cats = ["Yüksek hız", "Büyük yük", "Beklenmeyen konu", "Düzensiz aralık"];
    s.addChart(pres.charts.BAR, [
      { name: "Konu kuralı", labels: cats, values: [0, 0, 1.0, 0] },
      { name: "z-skor", labels: cats, values: [1.0, 1.0, 1.0, 1.0] },
      { name: "Isolation Forest", labels: cats, values: [0.842, 0, 0.892, 0.100] },
    ], Object.assign(chartBase("Pencere recall · sim_eval_04–06 · yeniden oynatma"), {
      x: 0.7, y: 1.9, w: 7.2, h: 4.75, barDir: "col", barGrouping: "clustered", chartColors: [D_RULE, D_Z, D_IF],
      valAxisMinVal: 0, valAxisMaxVal: 1.1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.00",
      dataLabelPosition: "outEnd", barGapWidthPct: 60, catAxisLabelFontSize: 13,
    }));
    const h = (t) => ({ text: t, options: { bold: true, color: MUTED, fill: { color: SURF2 }, fontSize: 13 } });
    s.addTable([
      [h("Dedektör"), h("Pencere FPR"), h("Olay tespiti")],
      ["Konu kuralı", "0", "6 / 24 (yalnızca konu)"],
      ["z-skor", "%0,03", "24 / 24"],
      ["Isolation Forest", "%0,87", "18 / 24 (büyük yük 0/6)"],
    ], {
      x: 8.3, y: 1.8, w: 4.43, colW: [1.45, 0.95, 2.03], rowH: 0.44, fontSize: 13, color: TXT, fontFace: "Calibri",
      fill: { color: SURF }, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", margin: [0.04, 0.1, 0.04, 0.1],
    });
    card(s, 8.3, 3.85, 4.43, 2.9, { name: "Neden doydu" });
    T(s, "Isolation Forest neden doydu?", { x: 8.55, y: 4.03, w: 4.0, h: 0.4, fontSize: 16, bold: true, color: WHITE });
    T(s, "Bölme noktaları eğitim aralığından seçilir: 20× mesaj hızı bile skoru ~0,715'te bırakır — eşiğin (0,712) yalnızca 0,003 üstünde, en yüksek normal skorun (0,754) altında. z-skor ise sınırsız büyür.",
      { x: 8.55, y: 4.48, w: 4.0, h: 1.55, fontSize: 13.5, color: TXT });
    T(s, "z-skor medyan tespit gecikmesi: 0,8–1,05 s", { x: 8.55, y: 6.15, w: 4.0, h: 0.4, fontSize: 13, bold: true, color: D_Z });
    s.addNotes(
      "[KEREM · ~1:00] Kaynak: results/testbed/sim/metrics_tables.md (sim_eval_04–06). Bunlar simülasyon sonuçları. " +
      "Üç dedektör yalnızca 20 dakikalık normal trafikle eğitildi, eşikler ayrı 20 dakikalık normal oturumda kalibre edildi. " +
      "En güçlü dedektör en basiti çıktı: z-skor dört senaryonun hepsinde pencere recall 1,00, yanlış pozitif %0,03; 24 olayın 24'ünü medyan 1 saniye civarında yakaladı. " +
      "Konu kuralı kesin ama yalnızca izinsiz konu senaryosunu görüyor. " +
      "Isolation Forest büyük yükü tamamen kaçırdı. Bu ayar hatası değil, yöntemin özelliği: ağaçlar bölme noktalarını eğitim aralığından seçtiği için 20 kat mesaj bile skoru eşiğin hemen üstünde bırakıyor. IF ayrıca normal trafikte sık uyarı veriyor; bu bizi hibrit politikaya götürdü.");
  }

  // =====================================================================================
  // 7 — Hybrid alarm policy
  // =====================================================================================
  {
    const s = content("Hibrit alarm politikası yanlış alarmları üçte bire indirdi", "Deney B", "DENEY B · ALARM POLİTİKASI (SİMÜLASYON)", CYAN);
    card(s, 0.6, 1.8, 5.3, 4.95, { name: "Politika kuralları" });
    T(s, "Kurallar — yeni oturumlar kaydedilmeden önce donduruldu", { x: 0.9, y: 2.0, w: 4.8, h: 0.62, fontSize: 16, bold: true, color: WHITE });
    const rules = [
      [GREEN, "1 z-skor / IF uyarısı → yalnızca kayıt"],
      [AMBER, "Aynı cihaz ve aynı dedektör: art arda 2 pencere → SARI"],
      [RED, "Art arda ≥ 3 pencere → KIRMIZI"],
      [AMBER, "İzinsiz konu kuralı → hemen SARI (tek başına asla kırmızı değil)"],
    ];
    rules.forEach(([c, t], i) => {
      const y = 2.75 + i * 0.68;
      dot(s, 0.95, y + 0.01, 0.32, c, true);
      T(s, t, { x: 1.5, y, w: 4.2, h: 0.6, fontSize: 14.5, color: TXT });
    });
    T(s, "Kilit: kırmızı 10 s · sarı 5 s · kalp atışı 2 s · 6 s sessizlik → STALE · Last Will → OFFLINE",
      { x: 0.9, y: 5.6, w: 4.8, h: 0.66, fontSize: 13.5, color: MUTED });
    T(s, "SHA-256 2583802a… · 2026-12-04", { x: 0.9, y: 6.32, w: 4.8, h: 0.3, fontSize: 12, color: MUTED, fontFace: MONO });
    const st = [
      ["Senaryosuz yeşil süre", "%81,6", "%93,2", "canlı yayınlanan: %92,8 · %95 hedefi tutmadı", AMBER],
      ["Yanlış alarm bölümü / cihaz-saat", "18,7", "6,2", "aynı sim_eval_04–06 pencereleri", MUTED],
      ["Kırmızıya ulaşan olay", "18/24", "24/24", "tüm olaylar alarm verdi (24/24)", MUTED],
      ["Medyan kırmızıya gecikme", "0,8 s", "2,8 s", "bedel: 2 pencere daha kanıt", MUTED],
    ];
    const w = (12.73 - 6.2 - 0.3) / 2;
    st.forEach(([lab, a, b, note, nc], i) => {
      const x = 6.2 + (i % 2) * (w + 0.3), y = 1.8 + Math.floor(i / 2) * 2.62;
      card(s, x, y, w, 2.33, { name: lab });
      T(s, lab, { x: x + 0.25, y: y + 0.22, w: w - 0.5, h: 0.35, fontSize: 14, bold: true, color: MUTED });
      T(s, [
        { text: a + "  →  ", options: { fontSize: 20, color: MUTED } },
        { text: b, options: { fontSize: 32, bold: true, color: WHITE } },
      ], { x: x + 0.25, y: y + 0.68, w: w - 0.5, h: 0.75, valign: "middle" });
      T(s, note, { x: x + 0.25, y: y + 1.55, w: w - 0.5, h: 0.6, fontSize: 13, color: nc === AMBER ? AMBER : MUTED });
    });
    s.addNotes(
      "[KEREM · ~1:15] Kaynak: results/testbed/sim/policy_comparison.csv, policy_freeze.json. " +
      "İlk sürümde her tekil uyarı alarmı kırmızıya çeviriyordu; normal çalışmada alarm yalnızca %82 yeşildi. " +
      "Hibrit politikada tek bir uyarı sadece kaydediliyor; aynı cihazda aynı dedektörden art arda 2 pencere sarı, 3 ve fazlası kırmızı. Konu kuralı hemen sarı, ama tek başına asla kırmızı değil. " +
      "Politikayı yeni oturumları kaydetmeden önce dondurduk. Sonuç: yanlış alarmlar cihaz-saat başına 18,7'den 6,2'ye indi, kırmızıya ulaşan olaylar 24'te 24 oldu; bedeli 2 saniyelik ek gecikme. " +
      "Dürüstçe: %95 yeşil süre hedefini tutturamadık, %92,8'de kaldık. Şimdi bunu canlı göstereceğiz.");
  }

  // =====================================================================================
  // 8 — Live demo with the ESP32
  // =====================================================================================
  {
    pres.addSection({ title: "Demo" });
    const s = content("Canlı demo: ESP32'den sanal alarma", "Demo", "DEMO · CANLI (DONANIM)", GREEN);
    card(s, 0.6, 1.8, 4.0, 4.05, { name: "ESP32 kurulumu" });
    iconIn(s, I.chip, 0.85, 2.0, 0.62, CYAN);
    T(s, "ESP32 · node02", { x: 1.65, y: 2.0, w: 2.8, h: 0.62, fontSize: 18, bold: true, color: WHITE, valign: "middle" });
    const hw = [
      "1 s'de bir telemetri: gerçek Wi-Fi + MQTT",
      "Sıcaklık/nem SENTETİK: ESP32'de üretiliyor (DHT22 okunamadı)",
      "Yalıtılmış hotspot · MQTT parolalı",
      "USB seri komut \"1\": sınırlı senaryo (yüksek hız, 20 msg/s · 20 s)",
      "Ayrı donanım modeli: yalnızca ESP32'nin normal trafiğiyle",
    ];
    T(s, hw.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < hw.length - 1 } })),
      { x: 0.85, y: 2.85, w: 3.55, h: 2.9, fontSize: 14, color: TXT, paraSpaceAfter: 6 });
    const steps = [
      [GREEN, "Normal", "ESP32 telemetri gönderiyor · alarm YEŞİL · kalp atışı 2 s"],
      [CYAN, "Komut", "seri komut \"1\" → ESP32 sınırlı bir anomali senaryosu başlatıyor"],
      [AMBER, "Uyarı", "aynı dedektörden art arda 2 pencere → SARI"],
      [RED, "Alarm", "art arda ≥ 3 pencere → KIRMIZI · olay zaman çizelgesinde"],
      [GREEN, "Geri dönüş", "senaryo biter, 10 s kilit → YEŞİL · monitör durursa STALE"],
    ];
    steps.forEach(([c, h, d], i) => {
      const y = 1.8 + i * 0.83, x = 4.9;
      card(s, x, y, 7.83, 0.7, { name: "Adım " + (i + 1) });
      dot(s, x + 0.2, y + 0.14, 0.42, c, true);
      T(s, String(i + 1), { x: x + 0.2, y: y + 0.14, w: 0.42, h: 0.42, fontSize: 15, bold: true, color: BG, align: "center", valign: "middle" });
      T(s, h, { x: x + 0.8, y, w: 1.55, h: 0.7, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
      T(s, d, { x: x + 2.4, y, w: 5.3, h: 0.7, fontSize: 14, color: TXT, valign: "middle" });
    });
    band(s, 6.05, 0.65, AMBER, I.warn, "Donanım = canlı gösterim: nicel değerlendirme yok · sıcaklık/nem sentetik (tespit bunları kullanmaz)", 14.5);
    s.addNotes(
      "[KEREM anlatır, BURAK yürütür · ~2:00] Hazırlık (sunumdan önce): hotspot açık, '.\\scripts\\demo.ps1 start -Mode hw' çalışıyor, dashboard açık, ESP32 USB'ye bağlı, alarm yeşil. " +
      "1) Dashboard'da node02 kartını göster: telemetri 1 saniyede bir gerçek Wi-Fi ve MQTT üzerinden geliyor, alarm yeşil. Açıkça söyle: DHT22 sensörümüz okuma vermedi, bu yüzden sıcaklık/nem değerleri ESP32'nin kendi ürettiği sentetik değerler (mesajda err=3). Tespit bu değerleri hiç kullanmıyor; yalnızca mesaj sayısı, boyutu, zamanlaması ve konusu kullanılıyor. " +
      "2) Burak ikinci bir PowerShell penceresinde '.\\scripts\\esp32_scenario.ps1' çalıştırır (seri komut 1 = yüksek hız): 20 saniye boyunca saniyede 20 mesaj. Fiziksel düğme yok; firmware aynı senaryoyu seri komutla başlatıyor. " +
      "3) Birkaç saniye içinde sarı, sonra kırmızı; olay zaman çizelgesinde z-skor olayı görünür. " +
      "4) Senaryo 20 saniyede biter; son kırmızıdan 10 saniye sonra alarm yeşile döner. (30 s soğuma süresinde yeni komut kabul edilmez.) " +
      "Vurgu: bu canlı bir gösterim; donanımda 24 olaylık nicel değerlendirme yapmadık, bu yüzden donanım için sayı vermiyoruz. " +
      "YEDEK: ESP32 bağlanmazsa '.\\scripts\\demo.ps1 start' (simülasyon modu) ile aynı akışı dashboard'dan sim02 için high_rate başlatarak gösterin ve bunun simülasyon olduğunu söyleyin.");
  }

  // =====================================================================================
  // 9 — Conclusion & limitations
  // =====================================================================================
  {
    pres.addSection({ title: "Kapanış" });
    const s = content("Sonuç, sınırlılıklar ve gelecek çalışmalar", "Kapanış", "KAPANIŞ", TXT);
    const big = [
      ["DENEY A", VIOLET, "0,937", "en iyi macro-F1 (RF, S2) — kopya temizliği ve sızıntı farkında bölmeyle"],
      ["DENEY B · SİMÜLASYON", CYAN, "24/24", "senaryo kırmızıya ulaştı (medyan 2,8 s); en güçlü dedektör basit z-skor"],
      ["DÜRÜST SONUÇ", AMBER, "%92,8", "senaryosuz yeşil süre — %95 hedefinin altında; yanlış alarm 18,7 → 6,2"],
    ];
    const w = (12.13 - 2 * 0.3) / 3;
    big.forEach(([lab, c, n, d], i) => {
      const x = 0.6 + i * (w + 0.3);
      card(s, x, 1.8, w, 2.6, { name: lab });
      T(s, lab, { x: x + 0.3, y: 2.0, w: w - 0.6, h: 0.32, fontSize: 12, bold: true, color: c, fontFace: MONO, charSpacing: 1 });
      T(s, n, { x: x + 0.3, y: 2.35, w: w - 0.6, h: 0.9, fontSize: 48, bold: true, color: WHITE });
      T(s, d, { x: x + 0.3, y: 3.3, w: w - 0.6, h: 0.95, fontSize: 14, color: TXT });
    });
    const cols = [
      ["Sınırlılıklar", AMBER, I.warn, [
        "Laboratuvar verisi: sızıntı ve kısayollar tamamen dışlanamaz",
        "Senaryolar sentetik ve önceden biliniyor; 24 olay (simülasyon)",
        "Donanım: tek ESP32, yalnızca demo, sentetik sensör değerleri",
      ]],
      ["Gelecek çalışmalar", CYAN, I.userShield, [
        "Broker seviyesinde istemci kimliği (konu taklidine karşı)",
        "Daha uzun kayıtlar ve nicel donanım değerlendirmesi",
        "Kayıt-ayrık değerlendirme, yeni veri setleri",
      ]],
    ];
    const cw = (12.13 - 0.3) / 2;
    cols.forEach(([h, c, ic, lines], i) => {
      const x = 0.6 + i * (cw + 0.3), y = 4.65;
      card(s, x, y, cw, 2.1, { fill: SURF2, name: h });
      iconIn(s, ic, x + 0.25, y + 0.2, 0.5, c);
      T(s, h, { x: x + 0.9, y: y + 0.2, w: cw - 1.2, h: 0.5, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
      T(s, lines.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < lines.length - 1 } })),
        { x: x + 0.3, y: y + 0.82, w: cw - 0.55, h: 1.2, fontSize: 14, color: TXT, paraSpaceAfter: 4 });
    });
    s.addNotes(
      "[BURAK · ~1:00] Üç cümleyle bitiriyorum. Deney A'da kopya temizliği ve sızıntı farkında bölmeyle en iyi macro-F1 0,937. " +
      "Deney B'de simülasyonda hibrit politika 24 senaryonun hepsini kırmızıya taşıdı ve yanlış alarmları üçte bire indirdi; en güçlü dedektör basit z-skordu. " +
      "Neyi iddia etmiyoruz: %95 yeşil hedefini tutturamadık; Deney A, Deney B'yi doğrulamıyor; donanımda yalnızca canlı gösterim yaptık, sayı vermiyoruz. " +
      "Gelecekte broker seviyesinde istemci kimliği, daha uzun kayıtlar ve nicel donanım değerlendirmesi yapmak istiyoruz.");
  }

  // =====================================================================================
  // 10 — Thanks / Q&A
  // =====================================================================================
  {
    const s = pres.addSlide({ masterName: "IG_TITLE", sectionTitle: "Kapanış" });
    T(s, "IOTGUARD", { x: 0.8, y: 1.45, w: 8, h: 0.35, fontSize: 14, bold: true, color: CYAN, fontFace: MONO, charSpacing: 2 });
    s.addText("Teşekkürler", { placeholder: "title" });
    T(s, "Sorular?", { x: 0.8, y: 3.4, w: 8.4, h: 0.7, fontSize: 32, color: TXT });
    T(s, "Kerem Yılmaz  ·  Muhammet Burak Asarcıklı", { x: 0.8, y: 5.45, w: 8.4, h: 0.45, fontSize: 20, bold: true, color: WHITE });
    T(s, "İstanbul Medeniyet Üniversitesi  ·  Bilgisayar Mühendisliği", { x: 0.8, y: 5.95, w: 8.4, h: 0.38, fontSize: 16, color: MUTED });
    card(s, 9.85, 1.2, 2.3, 5.0, { fill: SURF, name: "Alarm paneli" });
    dot(s, 10.4, 1.65, 1.2, GREEN, true);
    dot(s, 10.4, 3.1, 1.2, AMBER, false, 78);
    dot(s, 10.4, 4.55, 1.2, RED, false, 78);
    T(s, "durum: normal", { x: 9.85, y: 6.3, w: 2.3, h: 0.3, fontSize: 12, color: MUTED, align: "center" });
    s.addNotes(
      "[KEREM + BURAK] Teşekkür ediyoruz. Sorularda: Deney A soruları Burak, Deney B / donanım soruları Kerem. " +
      "Kaynakça ve ayrıntılar yedek slaytlarda: MQTT konu şeması, bölmeler ve kısayol denetimi, kategori sonuçları, test ortamı, zaman çizelgesi, dashboard, güvenlik önlemleri, karışıklık matrisleri.");
  }

  // =====================================================================================
  // Backup slides (not presented; for questions)
  // =====================================================================================
  pres.addSection({ title: "Yedek" });
  const B = "Yedek";

  // B1 — References
  {
    const s = content("Kaynakça", B, "YEDEK · KAYNAKLAR", TXT);
    const refs = [
      ["Arp2022", "D. Arp ve ark., \"Dos and Don'ts of Machine Learning in Computer Security,\" USENIX Security 2022, ss. 3971–3988."],
      ["Breiman2001", "L. Breiman, \"Random Forests,\" Machine Learning 45(1):5–32, 2001. doi:10.1023/A:1010933404324"],
      ["Chandola2009", "V. Chandola, A. Banerjee, V. Kumar, \"Anomaly Detection: A Survey,\" ACM Computing Surveys 41(3), 2009. doi:10.1145/1541880.1541882"],
      ["Chen2016", "T. Chen, C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" KDD '16, 2016. doi:10.1145/2939672.2939785"],
      ["Hindy2021", "H. Hindy ve ark., \"ML Based IoT Intrusion Detection System: An MQTT Case Study (MQTT-IoT-IDS2020),\" INC 2020, LNNS 180, ss. 73–84, 2021. doi:10.1007/978-3-030-64758-2_6"],
      ["Kolias2017", "C. Kolias, G. Kambourakis, A. Stavrou, J. Voas, \"DDoS in the IoT: Mirai and Other Botnets,\" Computer 50(7):80–84, 2017. doi:10.1109/MC.2017.201"],
      ["Liu2008", "F. T. Liu, K. M. Ting, Z.-H. Zhou, \"Isolation Forest,\" ICDM 2008, ss. 413–422. doi:10.1109/ICDM.2008.17"],
      ["MQTT311", "A. Banks, R. Gupta (ed.), MQTT Version 3.1.1, OASIS Standard, 29 Ekim 2014."],
      ["Neto2023", "E. C. P. Neto ve ark., \"CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment,\" Sensors 23(13):5941, 2023. doi:10.3390/s23135941"],
      ["Pedregosa2011", "F. Pedregosa ve ark., \"Scikit-learn: Machine Learning in Python,\" JMLR 12:2825–2830, 2011."],
      ["Sommer2010", "R. Sommer, V. Paxson, \"Outside the Closed World: On Using Machine Learning for Network Intrusion Detection,\" IEEE S&P 2010, ss. 305–316. doi:10.1109/SP.2010.25"],
      ["Vaccari2020", "I. Vaccari ve ark., \"MQTTset, a New Dataset for Machine Learning Techniques on MQTT,\" Sensors 20(22):6578, 2020. doi:10.3390/s20226578"],
    ];
    const w = (12.13 - 0.4) / 2;
    [refs.slice(0, 6), refs.slice(6)].forEach((col, ci) => {
      const runs = [];
      col.forEach(([k, t], j) => {
        runs.push({ text: "[" + k + "] ", options: { bold: true, color: CYAN } });
        runs.push({ text: t, options: { color: TXT, breakLine: j < col.length - 1 } });
      });
      T(s, runs, { x: 0.6 + ci * (w + 0.4), y: 1.75, w, h: 5.05, fontSize: 13, paraSpaceAfter: 7 });
    });
    s.addNotes("[YEDEK] Kaynaklar docs/references.md dosyasında; her biri 4 Aralık 2026'da yayıncı veya dizin kaydına karşı kontrol edildi.");
  }

  // B2 — MQTT & threat model
  {
    const s = content("MQTT konu şeması ve tehdit modelimiz", B, "YEDEK · MQTT", TXT);
    card(s, 0.6, 1.8, 6.3, 4.1, { name: "Konu şeması" });
    T(s, "Yayınla / abone ol · broker merkezli · MQTT 3.1.1 [MQTT311]", { x: 0.9, y: 2.0, w: 5.8, h: 0.4, fontSize: 16, bold: true, color: WHITE });
    const topics = [
      ["iotguard/dev/<cihaz>/telemetry", "izinli", GREEN],
      ["iotguard/dev/<cihaz>/status", "izinli", GREEN],
      ["iotguard/control/…", "etiket · modele girmez", MUTED],
      ["iotguard/alarm/state", "alarm · 2 s kalp atışı · LWT", CYAN],
    ];
    topics.forEach(([t, d, c], i) => {
      const y = 2.6 + i * 0.66;
      card(s, 0.9, y, 5.7, 0.54, { fill: SURF2 });
      T(s, t, { x: 1.05, y, w: 3.4, h: 0.54, fontSize: 13, color: TXT, fontFace: MONO, valign: "middle" });
      dot(s, 4.35, y + 0.2, 0.14, c);
      T(s, d, { x: 4.57, y, w: 2.0, h: 0.54, fontSize: 12, color: c === MUTED ? MUTED : TXT, valign: "middle" });
    });
    T(s, "QoS 1 · retained alarm durumu · Last Will: bağlantı koparsa \"offline\"", { x: 0.9, y: 5.32, w: 5.8, h: 0.4, fontSize: 13, color: MUTED });
    const th = [
      [I.gauge, "Aşırı mesaj hızı", "Taşkın / DoS benzeri yayın"],
      [I.weight, "Büyük yük", "Veri sızdırma, tampon zorlama"],
      [I.route, "İzinsiz konu", "Komut / konfigürasyon konularına yazma"],
      [I.wave, "Düzensiz zamanlama", "Patlamalı, gizlenmeye çalışan trafik"],
    ];
    const tw = (12.73 - 7.2 - 0.3) / 2;
    th.forEach(([ic, h, d], i) => {
      const x = 7.2 + (i % 2) * (tw + 0.3), y = 1.8 + Math.floor(i / 2) * 2.2;
      card(s, x, y, tw, 1.9, { name: h });
      iconIn(s, ic, x + 0.25, y + 0.25, 0.62, CYAN);
      T(s, h, { x: x + 0.25, y: y + 0.98, w: tw - 0.5, h: 0.38, fontSize: 16, bold: true, color: WHITE });
      T(s, d, { x: x + 0.25, y: y + 1.36, w: tw - 0.5, h: 0.45, fontSize: 13, color: MUTED });
    });
    band(s, 6.12, 0.6, AMBER, I.eye, "Kapsam: abone seviyesinde uygulama katmanı izleme — paket seviyesinde saldırı tespiti değil; cihaz kimliği konu adına dayanır", 14);
    s.addNotes("[YEDEK] Cihazlar yalnızca kendi telemetry/status konularına yazar. control konusu yalnızca yer gerçeği; modele girmez (birim testi). Alarm durumu 2 s kalp atışıyla, monitör koparsa Last Will ile 'offline'.");
  }

  // B3 — Splits & shortcut audit
  {
    const s = content("İki bölme stratejisi ve önceden dondurulan kısayol denetimi", B, "YEDEK · DENEY A · BÖLME", VIOLET);
    const sp = [
      ["S1 · Rastgele katmanlı", "70 / 15 / 15, 34 etikete göre katmanlı · 463.281 / 99.275 / 99.275 satır", "Sınır: aynı yakalamanın komşu pencereleri hem eğitimde hem testte olabilir"],
      ["S2 · Hibrit yakalama-farkında", "17 etiket dosya-ayrık, 17 etiket zaman bloğu ayrık · 457.784 / 102.875 / 101.172 satır", "Aynı laboratuvarın yeni kayıtlarına genelleme; yeni cihaz/ağa değil"],
    ];
    sp.forEach(([h, a, b], i) => {
      const y = 1.8 + i * 2.5;
      card(s, 0.6, y, 6.0, 2.25, { name: h });
      T(s, h, { x: 0.9, y: y + 0.25, w: 5.4, h: 0.42, fontSize: 19, bold: true, color: VIOLET });
      T(s, a, { x: 0.9, y: y + 0.75, w: 5.4, h: 0.72, fontSize: 15, color: TXT });
      T(s, b, { x: 0.9, y: y + 1.5, w: 5.4, h: 0.6, fontSize: 14, color: MUTED });
    });
    card(s, 6.9, 1.8, 5.83, 4.95, { name: "Kısayol denetimi" });
    const feats = [["Number", 0.8760], ["HTTPS", 0.8387], ["Header_Length", 0.8162], ["ack_count", 0.8153], ["psh_flag_number", 0.8143], ["Min", 0.7845], ["IAT", 0.7794], ["TCP", 0.7567]];
    const rev = feats.slice().reverse();
    s.addChart(pres.charts.BAR, [{ name: "doğrulama macro-F1", labels: rev.map((f) => f[0]), values: rev.map((f) => f[1]) }], Object.assign(chartBase("Tek öznitelikli ağaç (derinlik 3) · doğrulama macro-F1 · S2"), {
      x: 7.0, y: 1.9, w: 5.63, h: 3.55, barDir: "bar", chartColors: [VIOLET], showLegend: false,
      valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25, valAxisLabelFormatCode: "0.00", dataLabelFormatCode: "0.000",
      dataLabelPosition: "outEnd", barGapWidthPct: 45, catAxisLabelFontSize: 12, titleFontSize: 13,
    }));
    T(s, [
      { text: "Eşik 0,95: hiçbir öznitelik ulaşmadı → F2 = F1. ", options: { bold: true, color: WHITE, breakLine: true } },
      { text: "F1 = F0 (39) − pencere sayaçları: Number, Tot sum, ack/syn/fin/rst_count → 33 öznitelik. Setler test öncesi donduruldu.", options: { color: MUTED } },
    ], { x: 7.2, y: 5.5, w: 5.33, h: 1.1, fontSize: 13 });
    s.addNotes("[YEDEK] Kaynak: split_report.json, shortcut_audit.csv, feature_sets.json. F0 → F1 (pencere sayaçları çıkarıldı) macro-F1 değişimi ≤ 0,006.");
  }

  // B4 — Per category
  {
    const s = content("RF zor saldırıları daha iyi yakalıyor, XGBoost daha az yanlış alarm", B, "YEDEK · DENEY A · KATEGORİ", VIOLET);
    card(s, 0.6, 1.8, 12.13, 4.95, { name: "Kategori grafiği" });
    const cats = ["Benign", "DDoS", "DoS", "Mirai", "Spoofing", "Recon", "Web", "BruteForce"];
    s.addChart(pres.charts.BAR, [
      { name: "Random Forest", labels: cats, values: [0.930, 1.000, 1.000, 1.000, 0.874, 0.612, 0.690, 0.707] },
      { name: "XGBoost", labels: cats, values: [0.975, 1.000, 1.000, 1.000, 0.803, 0.462, 0.429, 0.366] },
    ], Object.assign(chartBase("Doğru sınıflanan test oranı · S2 · F1 seti (Benign: doğru red)"), {
      x: 0.7, y: 1.9, w: 11.93, h: 4.15, barDir: "col", barGrouping: "clustered", chartColors: [M_RF, M_XGB],
      valAxisMinVal: 0, valAxisMaxVal: 1.1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.00",
      dataLabelPosition: "outEnd", barGapWidthPct: 40, catAxisLabelFontSize: 12, dataLabelFontSize: 11,
    }));
    T(s, "Test örnek sayısı: Benign 6.287 · DDoS 64.846 · DoS 17.838 · Mirai 8.290 · Spoofing 1.504 · Recon 2.282 · Web 84 · BruteForce 41 — Web ve BruteForce çok az örnekli, gürültülü. Çıkarım (1.000 satır, CPU): RF 1,14 ms · XGB 0,97 ms · DT 0,05 ms",
      { x: 0.85, y: 6.06, w: 11.7, h: 0.64, fontSize: 12, color: MUTED });
    s.addNotes("[YEDEK] Kaynak: per_label_test.csv (S2, F1 seti; kategori başına toplanmış) ve metrics.csv.");
  }

  // B5 — Dataset limitations
  {
    const s = content("Deney A neyi göstermiyor?", B, "YEDEK · DENEY A · SINIRLILIKLAR", VIOLET);
    const it = [
      [I.clock, "Yakalama seviyesi sızıntı", "Satırlarda yakalama/cihaz kimliği ve zaman damgası yok; tamamen dışlanamaz."],
      [I.tags, "Çelişkili etiketler", "32.215 grupta aynı öznitelik, farklı etiket — çoğu DDoS↔DoS aynı taşkın."],
      [I.filter, "Kısayollar", "Ablasyon bilinen tekil kısayolları kaldırır; çok öznitelikli kısayolları dışlamaz."],
      [I.flask, "Laboratuvar verisi", "Tek topoloji (105 cihaz); başka ağlara genelleme bu deneyle gösterilemez."],
      [I.scaleV, "Makaleyle birebir kıyas yok", "39 öznitelikli revize sürüm, kopya temizliği, farklı metrik."],
      [I.banV, "Deney A ≠ Deney B", "Farklı veri, katman ve öğrenme: Deney A, canlı MQTT modelini doğrulamaz."],
    ];
    const w = (12.13 - 2 * 0.3) / 3;
    it.forEach(([ic, h, d], i) => {
      const x = 0.6 + (i % 3) * (w + 0.3), y = 1.8 + Math.floor(i / 3) * 2.55;
      const last = i === 5;
      card(s, x, y, w, 2.3, { fill: last ? VIOLET : SURF, transparency: last ? 85 : 0, line: last ? VIOLET : LINE, name: h });
      iconIn(s, ic, x + 0.28, y + 0.28, 0.66, VIOLET);
      T(s, h, { x: x + 1.1, y: y + 0.28, w: w - 1.35, h: 0.66, fontSize: 18, bold: true, color: WHITE, valign: "middle" });
      T(s, d, { x: x + 0.28, y: y + 1.12, w: w - 0.56, h: 1.05, fontSize: 15, color: TXT });
    });
    s.addNotes("[YEDEK] CICIoT2023 makalesi rastgele bölmeyle RF ikili doğruluğu 0,9968 veriyor [Neto2023]; farklı sürüm ve metrik nedeniyle birebir kıyaslamıyoruz.");
  }

  // B6 — Testbed features & scenarios
  {
    const s = content("Test ortamı: 8 öznitelik, 4 sınırlı senaryo", B, "YEDEK · DENEY B · TEST ORTAMI", CYAN);
    card(s, 0.6, 1.8, 5.0, 4.95, { name: "Öznitelikler" });
    T(s, "Pencere öznitelikleri (cihaz başına)", { x: 0.9, y: 2.0, w: 4.4, h: 0.4, fontSize: 17, bold: true, color: WHITE });
    T(s, "5 s pencere · 1 s adım · zaman = monitörün alış zamanı", { x: 0.9, y: 2.42, w: 4.4, h: 0.35, fontSize: 13, color: MUTED });
    const f = ["message_count", "total_payload_bytes", "mean_payload", "std_payload", "mean_iat", "std_iat", "unique_topics", "unexpected_topic_ratio"];
    f.forEach((t, i) => {
      const x = 0.9 + (i % 2) * 2.27, y = 2.95 + Math.floor(i / 2) * 0.6;
      card(s, x, y, 2.19, 0.48, { fill: SURF2 });
      T(s, t, { x: x + 0.06, y, w: 2.1, h: 0.48, fontSize: 11, color: TXT, fontFace: MONO, valign: "middle" });
    });
    T(s, [
      { text: "Eğitim: ", options: { bold: true, color: CYAN } }, { text: "20 dk normal trafik", options: { breakLine: true } },
      { text: "Kalibrasyon: ", options: { bold: true, color: CYAN } }, { text: "ayrı 20 dk normal, %99'luk dilim eşiği", options: { breakLine: true } },
      { text: "Değerlendirme: ", options: { bold: true, color: CYAN } }, { text: "3 oturum × 8 senaryo = 24 olay (sim.)" },
    ], { x: 0.9, y: 5.45, w: 4.5, h: 1.1, fontSize: 13.5, color: TXT });
    const sc = [
      [I.gauge, "Yüksek hız", "20 msg/s · 20 s", "normal: ~1 msg/s"],
      [I.weight, "Büyük yük", "1,5–3 KB · 20 s", "normal: ~88 B sabit uzunluk"],
      [I.route, "Beklenmeyen konu", "cmd/exec, config/dump, debug/shell, ota/upload", "1 msg/s · 20 s"],
      [I.wave, "Düzensiz aralık", "5'li patlamalar (50 ms) + 4–7 s duraklama", "30 s"],
    ];
    const w = (12.73 - 5.9 - 0.3) / 2;
    sc.forEach(([ic, h, a, b], i) => {
      const x = 5.9 + (i % 2) * (w + 0.3), y = 1.8 + Math.floor(i / 2) * 2.12;
      card(s, x, y, w, 1.92, { name: h });
      iconIn(s, ic, x + 0.25, y + 0.25, 0.6, CYAN);
      T(s, h, { x: x + 1.0, y: y + 0.25, w: w - 1.2, h: 0.6, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
      T(s, a, { x: x + 0.25, y: y + 0.98, w: w - 0.5, h: 0.5, fontSize: 13.5, color: TXT });
      T(s, b, { x: x + 0.25, y: y + 1.48, w: w - 0.5, h: 0.32, fontSize: 12.5, color: MUTED });
    });
    card(s, 5.9, 6.12, 6.83, 0.63, { fill: GREEN, transparency: 88, line: GREEN });
    s.addImage({ data: I.lock, x: 6.12, y: 6.27, w: 0.33, h: 0.33 });
    T(s, "Sınırlar: ≤50 msg/s · ≤4 KB · ≤60 s · yalnızca kendi yalıtılmış broker'ımız", { x: 6.6, y: 6.12, w: 6.0, h: 0.63, fontSize: 14, bold: true, color: GREEN, valign: "middle" });
    s.addNotes("[YEDEK] Kaynak: configs/testbed.toml, src/iotguard/testbed/features.py. Tüm alanlar sabit uzunlukta gönderilir (ilk sürümde sıra numarasının basamak sayısı yük boyutunu değiştiriyordu); firmware de aynı kuralı uygular.");
  }

  // B7 — Session timeline
  {
    const s = content("Bir değerlendirme oturumunun anatomisi (sim_eval_04)", B, "YEDEK · DENEY B · ZAMAN ÇİZELGESİ", CYAN);
    card(s, 0.6, 1.8, 7.6, 4.95, { fill: FIGBG, line: LINE, name: "Zaman çizelgesi şekli" });
    const ih = 4.85, iw = ih * 3004 / 2011;
    s.addImage({ path: R("results/testbed/sim/figures/dark/timeline_sim_eval_04.png"), x: 0.6 + (7.6 - iw) / 2, y: 1.85, w: iw, h: ih,
      altText: "sim_eval_04 oturumu: hibrit alarm durumu ve cihaz başına Isolation Forest skoru; gri alanlar enjekte edilen senaryolar" });
    card(s, 8.5, 1.8, 4.23, 2.75, { name: "Nasıl okunur" });
    T(s, "Nasıl okunur", { x: 8.75, y: 1.98, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: WHITE });
    T(s, [
      { text: "Üst şerit: hibrit alarm (yeşil / sarı / kırmızı)", options: { bullet: true, breakLine: true } },
      { text: "Çizgiler: cihaz başına IF skoru; kesikli: kalibre eşik", options: { bullet: true, breakLine: true } },
      { text: "Gri alan: enjekte edilen senaryo", options: { bullet: true, breakLine: true } },
      { text: "Turuncu: z-skor uyarısı · mavi: konu kuralı", options: { bullet: true } },
    ], { x: 8.75, y: 2.45, w: 3.85, h: 2.2, fontSize: 13.5, color: TXT, paraSpaceAfter: 5 });
    card(s, 8.5, 4.8, 4.23, 1.95, { fill: AMBER, transparency: 88, line: AMBER, name: "Gözlem" });
    T(s, "IF normal dönemde de eşiği sık aşıyor; senaryolar kırmızıya ulaşıyor ama senaryo dışı kısa kırmızılar da var → %95 yeşil hedefi tutmadı.",
      { x: 8.75, y: 4.8, w: 3.8, h: 1.95, fontSize: 15, color: TXT, valign: "middle" });
    s.addNotes("[YEDEK] Şekil: results/testbed/sim/figures/dark/timeline_sim_eval_04.png (etiketleri İngilizce).");
  }

  // B8 — Dashboard screenshots
  {
    const s = content("SOC dashboard: canlı izleme ve olay geçmişi", B, "YEDEK · DASHBOARD", GREEN);
    const lh = 4.95, lw = lh * 2400 / 1670;
    card(s, 0.6, 1.8, lw, lh, { fill: BG, line: LINE, name: "Canlı monitör çerçevesi" });
    s.addImage({ path: R("docs/presentation/assets/dashboard_live_alarm.png"), x: 0.6, y: 1.8, w: lw, h: lh,
      altText: "Canlı Güvenlik Monitörü: sim02 cihazında yüksek hız senaryosu, hibrit politika ALARM durumunda" });
    const rx = 0.6 + lw + 0.3, rw = 12.73 - rx;
    const hh = rw * 1410 / 2400;
    s.addImage({ path: R("docs/presentation/assets/dashboard_event_history.png"), x: rx, y: 1.8, w: rw, h: hh,
      altText: "Olay Geçmişi sayfası: dedektör olayları, süre ve şiddet" });
    T(s, [
      { text: "Canlı Güvenlik Monitörü: mod rozeti, cihaz kartları, IF / z-skor skorları ve eşikleri, sanal alarm", options: { bullet: true, breakLine: true } },
      { text: "Olay Geçmişi: dedektör, süre, kurtarma; CSV dışa aktarma", options: { bullet: true, breakLine: true } },
      { text: "Veritabanı salt okunur · yalnızca 127.0.0.1", options: { bullet: true } },
    ], { x: rx, y: 1.8 + hh + 0.25, w: rw, h: 2.0, fontSize: 13.5, color: TXT, paraSpaceAfter: 5 });
    T(s, "Ekran görüntüleri: 11.12.2026 demo oturumu (sim02 · yüksek hız) — değerlendirme verisi değildir",
      { x: rx, y: 6.3, w: rw, h: 0.5, fontSize: 12, color: MUTED });
    s.addNotes("[YEDEK] Canlı demo aksarsa bu ekran görüntülerini gösterin: sim_demo_slides_20261211 demo oturumu, değerlendirme verisi değil.");
  }

  // B9 — Safety & ethics
  {
    const s = content("Güvenlik önlemleri", B, "YEDEK · GÜVENLİK", TXT);
    const lines = [
      "Tüm senaryolar sınırlı: ≤50 msg/s, ≤4 KB, ≤60 s (firmware'de derleme zamanı kontrolü)",
      "Yalnızca kendi yalıtılmış ağımız ve broker'ımız; üçüncü taraf sisteme trafik yok",
      "Broker: yalnızca loopback + test arayüzü, kullanıcı/parola",
      "Parolalar repoda yok (ortam değişkeni); secrets.h git dışında",
      "Senaryo etiketleri modele girmez (birim testi)",
      "Sonuç uydurulmaz; ölçülmeyen her şey açıkça işaretlenir (donanım: yalnızca canlı gösterim)",
    ];
    card(s, 0.6, 1.8, 12.13, 4.95, { name: "Güvenlik ve etik" });
    iconIn(s, I.lock, 0.9, 2.05, 0.62, GREEN);
    T(s, "Güvenlik ve etik", { x: 1.7, y: 2.05, w: 10, h: 0.62, fontSize: 19, bold: true, color: WHITE, valign: "middle" });
    T(s, lines.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < lines.length - 1 } })),
      { x: 0.95, y: 3.0, w: 11.5, h: 3.6, fontSize: 16.5, color: TXT, paraSpaceAfter: 13 });
    s.addNotes("[YEDEK] Güvenlik sorusu gelirse.");
  }

  // B10 — Confusion matrices
  {
    const s = content("Karışıklık matrisleri (S2 · F1 seti)", B, "YEDEK · DENEY A", VIOLET);
    const w = 12.13, h = w * 910 / 3282;
    card(s, 0.6, 1.9, w, h + 0.1, { fill: FIGBG });
    s.addImage({ path: R("results/offline/final/figures/dark/confusion_S2_capture_F1_no_window_count.png"), x: 0.6, y: 1.95, w, h,
      altText: "S2 hibrit bölme, F1 öznitelik seti: dört modelin satır-normalize karışıklık matrisleri" });
    T(s, "Satır-normalize, test kümesi. RF: benign'in 437'si (0,070) yanlış alarm; XGB: 157 (0,025). Kaynak: results/offline/final/figures/dark/",
      { x: 0.6, y: 2.1 + h + 0.2, w: 12.13, h: 0.6, fontSize: 13, color: MUTED });
    s.addNotes("[YEDEK] RF ve XGBoost arasındaki yanlış alarm farkı benign satırında net görülüyor. Dummy her şeyi saldırı diyor.");
  }

  // B11 — Latency
  {
    const s = content("Olay başına tespit gecikmesi (simülasyon)", B, "YEDEK · DENEY B", CYAN);
    const w = 12.13, h = w * 1012 / 3598;
    card(s, 0.6, 1.9, w, h + 0.1, { fill: FIGBG });
    s.addImage({ path: R("results/testbed/sim/figures/dark/detection_latency.png"), x: 0.6, y: 1.95, w, h,
      altText: "Senaryo ve dedektör başına olay tespit gecikmesi; canlı ve yeniden oynatma" });
    T(s, "Dolu nokta: canlı yayın zamanı · boş nokta: yeniden oynatma (pencere sonu) · çizgi: medyan. Tespit edilmeyen olaylar gösterilmez (ör. IF · büyük yük 0/6).",
      { x: 0.6, y: 2.1 + h + 0.2, w: 12.13, h: 0.6, fontSize: 13, color: MUTED });
    s.addNotes("[YEDEK] Canlı ve yeniden oynatma skorları birebir aynı (max fark 0); medyan yayın gecikmesi ~15 ms. Kaynak: evaluation_summary.json.");
  }

  // B12 — Full metrics table
  {
    const s = content("Tüm test metrikleri (Deney A)", B, "YEDEK · DENEY A", VIOLET);
    const h = (t) => ({ text: t, options: { bold: true, color: MUTED, fill: { color: SURF2 } } });
    const rows = [[h("Bölme"), h("Öznitelik"), h("Model"), h("macro-F1"), h("FPR"), h("FNR"), h("ROC-AUC"), h("ms / 1k")]];
    const data = [
      ["S1", "F0 (39)", "Dummy", "0,491", "1,000", "0,000", "0,500", "—"],
      ["S1", "F0 (39)", "Karar Ağacı", "0,895", "0,030", "0,017", "0,981", "0,03"],
      ["S1", "F0 (39)", "Random Forest", "0,916", "0,066", "0,011", "0,997", "0,94"],
      ["S1", "F0 (39)", "XGBoost", "0,908", "0,033", "0,014", "0,997", "0,69"],
      ["S1", "F1 (33)", "Karar Ağacı", "0,889", "0,035", "0,018", "0,979", "0,03"],
      ["S1", "F1 (33)", "Random Forest", "0,914", "0,074", "0,011", "0,997", "1,30"],
      ["S1", "F1 (33)", "XGBoost", "0,908", "0,032", "0,014", "0,997", "0,82"],
      ["S2", "F0 (39)", "Dummy", "0,484", "1,000", "0,000", "0,500", "—"],
      ["S2", "F0 (39)", "Karar Ağacı", "0,925", "0,034", "0,018", "0,979", "0,03"],
      ["S2", "F0 (39)", "Random Forest", "0,937", "0,069", "0,012", "0,996", "1,22"],
      ["S2", "F0 (39)", "XGBoost", "0,932", "0,023", "0,017", "0,997", "0,95"],
      ["S2", "F1 (33)", "Karar Ağacı", "0,924", "0,032", "0,019", "0,979", "0,05"],
      ["S2", "F1 (33)", "Random Forest", "0,937", "0,070", "0,012", "0,996", "1,14"],
      ["S2", "F1 (33)", "XGBoost", "0,932", "0,025", "0,017", "0,996", "0,97"],
    ];
    data.forEach((r) => rows.push(r));
    s.addTable(rows, {
      x: 0.6, y: 1.75, w: 12.13, colW: [0.9, 1.35, 2.18, 1.6, 1.4, 1.4, 1.6, 1.7], rowH: 0.322, fontSize: 12, color: TXT, fontFace: "Calibri",
      fill: { color: SURF }, border: { type: "solid", color: LINE, pt: 0.5 }, valign: "middle", margin: [0.02, 0.1, 0.02, 0.1],
    });
    s.addNotes("[YEDEK] Kaynak: methodology.md §A.7 ve results/offline/final/metrics_table.md. F2 = F1 olduğu için ayrı gösterilmedi.");
  }

  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.PPTX_SKILL_THEME || "./apply_theme.js");
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
