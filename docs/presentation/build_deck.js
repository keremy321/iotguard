// IoTGuard — Turkish presentation generator (pptxgenjs).
// Every number on the slides comes from results/ (see the speaker notes for the file of each one).
// Placeholders marked [DONANIM SONUCU] / [FOTOĞRAF] / [DEMO VİDEOSU] are filled in after the hardware day.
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
  pres.subject = "IoT dersi projesi sunumu";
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
    dbC: ["FaDatabase", CYAN], chartC: ["FaChartLine", CYAN], usb: ["FaUsb", CYAN], video: ["FaVideo", MUTED], camera: ["FaCamera", MUTED],
    check: ["FaCheck", GREEN], hourglass: ["FaHourglassHalf", AMBER], tempC: ["FaTemperatureHalf", CYAN], lightbulb: ["FaLightbulb", AMBER],
    userShield: ["FaUserShield", CYAN], codeBranch: ["FaCodeBranch", CYAN], flaskC: ["FaFlask", CYAN], warn: ["FaTriangleExclamation", AMBER],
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
  const TOTAL = "Toplam ~22–25 dk + 3 dk demo. ";

  // =====================================================================================
  // 1 — Title
  // =====================================================================================
  {
    pres.addSection({ title: "Giriş" });
    const s = pres.addSlide({ masterName: "IG_TITLE", sectionTitle: "Giriş" });
    T(s, "DERS PROJESİ · ARALIK 2026", { x: 0.8, y: 1.45, w: 8, h: 0.35, fontSize: 14, bold: true, color: CYAN, fontFace: MONO, charSpacing: 2 });
    s.addText("IoTGuard", { placeholder: "title" });
    T(s, "IoT Ağlarında Saldırı ve Anomali Tespiti", { x: 0.8, y: 3.4, w: 8.4, h: 0.6, fontSize: 30, color: TXT });
    T(s, "Çevrimdışı NIDS (CICIoT2023)  ·  Canlı MQTT davranışsal izleme  ·  Tek ESP32 ile donanım deneyi",
      { x: 0.8, y: 4.08, w: 8.4, h: 0.4, fontSize: 17, color: MUTED });
    // authors: name + student number, two columns
    [["Kerem Yılmaz", "23120205035"], ["Muhammet Burak Asarcıklı", "23120205038"]].forEach(([n, id], i) => {
      const x = 0.8 + i * 3.6;
      T(s, n, { x, y: 4.85, w: i ? 4.8 : 3.4, h: 0.42, fontSize: 20, bold: true, color: WHITE });
      T(s, "Öğrenci no: " + id, { x, y: 5.3, w: 3.4, h: 0.34, fontSize: 16, color: TXT });
    });
    T(s, "İstanbul Medeniyet Üniversitesi  ·  Bilgisayar Mühendisliği", { x: 0.8, y: 5.95, w: 8.4, h: 0.38, fontSize: 17, bold: true, color: TXT });
    T(s, "Ders: Nesnelerin İnterneti (IoT)", { x: 0.8, y: 6.36, w: 8.4, h: 0.35, fontSize: 15, color: MUTED });
    // alarm panel motif
    card(s, 9.85, 1.2, 2.3, 5.0, { fill: SURF, name: "Alarm paneli" });
    dot(s, 10.4, 1.65, 1.2, GREEN, true);
    dot(s, 10.4, 3.1, 1.2, AMBER, false, 78);
    dot(s, 10.4, 4.55, 1.2, RED, false, 78);
    T(s, "yeşil · sarı · kırmızı", { x: 9.85, y: 6.3, w: 2.3, h: 0.3, fontSize: 12, color: MUTED, align: "center" });
    s.addNotes(
      "[KEREM · ~0:30] " + TOTAL +
      "Kendimizi tanıtıyoruz: İstanbul Medeniyet Üniversitesi Bilgisayar Mühendisliği'nden Kerem Yılmaz ve Muhammet Burak Asarcıklı; bu, Nesnelerin İnterneti dersi projemiz. Proje iki ayrı deneyden oluşuyor: " +
      "CICIoT2023 veri setinde çevrimdışı saldırı tespiti ve kendi MQTT test ortamımızda canlı davranışsal izleme. " +
      "Sağdaki üç ışık sunum boyunca göreceğiniz alarm göstergesini (dashboard'daki sanal alarm) temsil ediyor: yeşil normal, sarı uyarı, kırmızı alarm. " +
      "En baştan söylüyorum: iki deneyin sonuçlarını birbirine karıştırmıyoruz; bu sunumun ana mesajlarından biri.");
  }

  // =====================================================================================
  // 2 — Agenda
  // =====================================================================================
  {
    const s = content("Sunum akışı", "Giriş", "GİRİŞ", TXT);
    const items = [
      ["01", "Problem ve arka plan", "IoT tehditleri, MQTT, iki araştırma sorusu, ilgili çalışmalar", "Kerem · Burak", CYAN],
      ["02", "Deney A — CICIoT2023", "Sızıntıya dikkat eden veri hattı, iki bölme stratejisi, dört model", "Burak", VIOLET],
      ["03", "Deney B — MQTT test ortamı", "Mimari, üç dedektör, hibrit alarm politikası, simülasyon sonuçları", "Kerem", CYAN],
      ["04", "Demo, donanım, sonuç", "Canlı dashboard demosu, tek ESP32 kurulumu, sınırlılıklar", "Burak · Kerem", GREEN],
    ];
    const w = (12.13 - 3 * 0.3) / 4;
    items.forEach(([n, h, d, who, c], i) => {
      const x = 0.6 + i * (w + 0.3), y = 1.85;
      card(s, x, y, w, 4.6, { name: "Bölüm " + n });
      T(s, n, { x: x + 0.3, y: y + 0.3, w: 1.5, h: 0.8, fontSize: 44, bold: true, color: c });
      T(s, h, { x: x + 0.3, y: y + 1.25, w: w - 0.6, h: 0.9, fontSize: 20, bold: true, color: WHITE });
      T(s, d, { x: x + 0.3, y: y + 2.2, w: w - 0.6, h: 1.4, fontSize: 15, color: MUTED });
      dot(s, x + 0.3, y + 3.98, 0.14, c);
      T(s, who, { x: x + 0.52, y: y + 3.88, w: w - 0.8, h: 0.34, fontSize: 14, bold: true, color: TXT, valign: "middle" });
    });
    s.addNotes(
      "[KEREM · ~0:40] Dört bölümden geçeceğiz. Önce problemi ve neden iki ayrı deney yaptığımızı anlatıyorum. " +
      "Sonra Burak Deney A'yı, yani CICIoT2023 üzerindeki çevrimdışı çalışmayı sunacak. Ardından ben Deney B'yi, kendi MQTT test ortamımızı " +
      "ve hibrit alarm politikasını anlatacağım. Son bölümde canlı demo, fiziksel donanım kurulumu ve sınırlılıklar var.");
  }

  // =====================================================================================
  // 3 — Problem & research questions
  // =====================================================================================
  {
    const s = content("IoT cihazları kolay hedef; izleme ağa taşınmalı", "Giriş", "GİRİŞ · PROBLEM", TXT);
    const rows = [
      [I.secret, "Zayıf parola, güncellenmeyen yazılım", "Mirai gibi botnetler bu cihazları büyük ölçekli DDoS için kullandı [Kolias2017]"],
      [I.chip, "Cihazda güvenlik yazılımı çoğu zaman çalışmaz", "Kısıtlı işlemci ve bellek → izlemeyi ağa ve MQTT broker'ına taşıyoruz"],
      [I.chart, "Yüksek doğruluk ≠ güvenilir sonuç", "Veri sızıntısı ve kısayol öğrenme skorları şişirebilir [Arp2022]"],
    ];
    rows.forEach(([ic, h, d], i) => {
      const y = 1.9 + i * 1.6;
      iconIn(s, ic, 0.6, y, 0.85, CYAN);
      T(s, h, { x: 1.7, y: y - 0.02, w: 5.1, h: 0.4, fontSize: 18, bold: true, color: WHITE });
      T(s, d, { x: 1.7, y: y + 0.42, w: 4.9, h: 0.8, fontSize: 15, color: MUTED });
    });
    const qs = [
      ["AS1", VIOLET, "Hazır bir IoT saldırı veri setinde klasik ML, veri sızıntısı kontrol edildiğinde saldırıyı ne kadar iyi ayırt ediyor?", "→ Deney A · CICIoT2023"],
      ["AS2", CYAN, "Kendi MQTT ortamımızda, yalnızca normal trafikle eğitilen dedektörler sınırlı anomalileri canlı yakalayıp fiziksel bir alarmı güvenilir biçimde sürebilir mi?", "→ Deney B · MQTT test ortamı"],
    ];
    qs.forEach(([k, c, q, a], i) => {
      const y = 1.85 + i * 2.45;
      card(s, 7.0, y, 5.73, 2.2, { name: k });
      T(s, k, { x: 7.3, y: y + 0.25, w: 1.2, h: 0.45, fontSize: 20, bold: true, color: c, fontFace: MONO });
      T(s, q, { x: 7.3, y: y + 0.72, w: 5.15, h: 1.0, fontSize: 15, color: TXT });
      T(s, a, { x: 7.3, y: y + 1.72, w: 5.15, h: 0.32, fontSize: 13, bold: true, color: c });
    });
    s.addNotes(
      "[KEREM · ~1:00] IoT cihazları zayıf parolalar ve güncellenmeyen yazılımla geliyor; Mirai botnet'i bunları büyük DDoS saldırıları için kullandı (Kolias ve ark., 2017). " +
      "Bu cihazların çoğunda güvenlik yazılımı çalıştıramıyoruz; bu yüzden izlemeyi ağa ve broker'a taşıyoruz. " +
      "Üçüncü nokta metodolojik: literatürde çok yüksek doğruluklar raporlanıyor, ama Arp ve arkadaşlarının gösterdiği gibi veri sızıntısı bu sayıları şişirebilir. " +
      "Buradan iki araştırma sorusu çıkıyor. AS1: hazır bir veri setinde, sızıntıyı kontrol ettiğimizde klasik ML ne kadar iyi? AS2: kendi ortamımızda, sadece normal trafikle eğitilmiş dedektörler canlı anomali yakalayıp fiziksel bir alarmı güvenilir şekilde sürebilir mi?");
  }

  // =====================================================================================
  // 4 — Two experiments
  // =====================================================================================
  {
    const s = content("İki ayrı deney: sonuçlar birbirine karıştırılmaz", "Giriş", "GİRİŞ · YÖNTEM", TXT);
    const hdr = (t, c) => ({ text: t, options: { bold: true, color: c, fill: { color: SURF2 }, fontSize: 16 } });
    const lab = (t) => ({ text: t, options: { bold: true, color: MUTED, fontSize: 14 } });
    const rows = [
      [{ text: "", options: { fill: { color: SURF2 } } }, hdr("DENEY A · Çevrimdışı NIDS", VIOLET), hdr("DENEY B · Canlı MQTT izleme", CYAN)],
      [lab("Veri"), "CICIoT2023 — 105 cihazlı laboratuvar, 46,6 M satır", "Kendi test ortamımız — 3 sanal cihaz + 1 ESP32 (node02)"],
      [lab("Katman"), "Ağ: paket penceresi istatistikleri (39 öznitelik)", "Uygulama: MQTT mesaj pencereleri (8 öznitelik)"],
      [lab("Öğrenme"), "Denetimli ikili sınıflandırma (benign / saldırı)", "Yalnızca normal trafikle eğitim → anomali tespiti"],
      [lab("Değerlendirme"), "Doğrulamada seçim, test kümesinde tek değerlendirme", "Etiketli senaryolar; canlı skor + çevrimdışı yeniden oynatma"],
      [lab("Ne gösterir"), "Laboratuvar verisinde ayırt edilebilirlik", "Uçtan uca canlı tespit ve fiziksel alarm davranışı"],
    ];
    s.addTable(rows, {
      x: 0.6, y: 1.8, w: 12.13, colW: [2.13, 5.0, 5.0], rowH: 0.62, fontSize: 14, color: TXT, fontFace: "Calibri",
      fill: { color: SURF }, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", margin: [0.06, 0.15, 0.06, 0.15],
    });
    card(s, 0.6, 5.95, 12.13, 0.72, { fill: AMBER, transparency: 88, line: AMBER, name: "Uyarı bandı" });
    s.addImage({ data: I.ban, x: 0.85, y: 6.11, w: 0.4, h: 0.4 });
    T(s, "Deney A, Deney B'yi doğrulamaz  ·  Simülasyon ve donanım sonuçları ayrı modellerle, ayrı raporlanır",
      { x: 1.45, y: 5.95, w: 11.1, h: 0.72, fontSize: 16, bold: true, color: AMBER, valign: "middle" });
    s.addNotes(
      "[KEREM · ~1:00] Bu tabloyu sunumun pusulası olarak görün. Deney A hazır bir laboratuvar veri setinde, ağ katmanında, denetimli sınıflandırma. " +
      "Deney B bizim kurduğumuz MQTT ortamında, uygulama katmanında, sadece normal trafikle eğitilmiş anomali tespiti. " +
      "Veri, katman ve öğrenme düzeni farklı olduğu için Deney A'daki yüksek skorlar Deney B'deki modeli doğrulamaz. " +
      "Aynı şekilde Deney B içinde simülasyon ve fiziksel donanım için ayrı model eğitiyoruz ve sonuçları asla birleştirmiyoruz.");
  }

  // =====================================================================================
  // 5 — MQTT & threat model
  // =====================================================================================
  {
    const s = content("MQTT konu şeması ve tehdit modelimiz", "Giriş", "GİRİŞ · MQTT", TXT);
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
    card(s, 0.6, 6.12, 12.13, 0.6, { fill: AMBER, transparency: 88, line: AMBER });
    s.addImage({ data: I.eye, x: 0.85, y: 6.25, w: 0.34, h: 0.34 });
    T(s, "Kapsam: abone seviyesinde uygulama katmanı izleme — paket seviyesinde saldırı tespiti değil; cihaz kimliği konu adına dayanır",
      { x: 1.35, y: 6.12, w: 11.2, h: 0.6, fontSize: 14, bold: true, color: AMBER, valign: "middle" });
    s.addNotes(
      "[KEREM · ~1:00] MQTT'yi bir dakikada özetliyorum: cihazlar bir broker'a konu (topic) adlarıyla mesaj yayınlıyor, aboneler bu konuları dinliyor. " +
      "Bizim şemamızda cihazlar yalnızca kendi telemetry ve status konularına yazabilir. control konusu sadece deneylerde yer gerçeğini, yani senaryonun başlangıç ve bitişini kaydetmek için var ve modele hiçbir zaman girmiyor; bunun birim testi var. " +
      "Alarm durumu 2 saniyede bir kalp atışıyla yayınlanıyor; monitörün bağlantısı koparsa broker Last Will ile 'offline' mesajını yayınlıyor. " +
      "Sağda dört tehdit tipimiz var: aşırı hız, büyük yük, izinsiz konu ve düzensiz zamanlama. Sınırı açıkça söylüyorum: paketleri değil, broker'dan gelen mesajları görüyoruz; bu tam bir paket seviyesi saldırı tespit sistemi değil.");
  }

  // =====================================================================================
  // 6 — Related work
  // =====================================================================================
  {
    const s = content("İlgili çalışmalar ve konumumuz", "Giriş", "GİRİŞ · LİTERATÜR", TXT);
    const cards = [
      [I.db, "IoT saldırı veri seti", "CICIoT2023: 105 cihaz, 33 saldırı, 7 kategori [Neto2023]", "Makalede rastgele bölmeyle RF ikili doğruluğu 0,9968"],
      [I.net, "MQTT'ye özgü veri setleri", "MQTT-IoT-IDS2020 [Hindy2021] · MQTTset [Vaccari2020]", "MQTT trafiğinde ML tabanlı saldırı tespiti"],
      [I.layers, "Yöntemler", "Isolation Forest [Liu2008] · Random Forest [Breiman2001]", "XGBoost [Chen2016] · anomali tespiti taraması [Chandola2009]"],
      [I.scale, "Metodolojik uyarılar", "Kapalı dünya varsayımının sınırları [Sommer2010]", "Veri sızıntısı, kısayol öğrenme, yanıltıcı metrikler [Arp2022]"],
    ];
    const w = (12.13 - 0.3) / 2;
    cards.forEach(([ic, h, a, b], i) => {
      const x = 0.6 + (i % 2) * (w + 0.3), y = 1.8 + Math.floor(i / 2) * 2.1;
      card(s, x, y, w, 1.85, { name: h });
      iconIn(s, ic, x + 0.3, y + 0.3, 0.75, VIOLET);
      T(s, h, { x: x + 1.3, y: y + 0.28, w: w - 1.55, h: 0.4, fontSize: 18, bold: true, color: WHITE });
      T(s, [{ text: a, options: { color: TXT, breakLine: true } }, { text: b, options: { color: MUTED } }],
        { x: x + 1.3, y: y + 0.74, w: w - 1.55, h: 1.0, fontSize: 14, paraSpaceAfter: 3 });
    });
    card(s, 0.6, 6.0, 12.13, 0.72, { fill: SURF2 });
    T(s, [
      { text: "Katkımız: ", options: { bold: true, color: CYAN } },
      { text: "yeni bir algoritma değil — sızıntıya karşı dikkatli bir değerlendirme ve çalışan, uçtan uca bir sistem", options: { color: TXT } },
    ], { x: 0.9, y: 6.0, w: 11.6, h: 0.72, fontSize: 16, valign: "middle" });
    s.addNotes(
      "[BURAK · ~1:00] Veri seti olarak CICIoT2023'ü seçtik: 105 cihazlı bir laboratuvarda 33 saldırı, 7 kategori (Neto ve ark., 2023). Makalenin kendi temel çalışması rastgele bölmeyle Random Forest için 0,9968 ikili doğruluk veriyor; biz onunla yarışmıyoruz, sadece referans olarak anıyoruz. " +
      "MQTT'ye özgü veri setleri de var: MQTT-IoT-IDS2020 ve MQTTset. Yöntem tarafında Isolation Forest, Random Forest ve XGBoost'u kullanıyoruz. " +
      "Bizim için en önemli kaynaklar metodolojik uyarılar: Sommer ve Paxson'ın kapalı dünya eleştirisi ve Arp ve arkadaşlarının güvenlikte ML hataları listesi: rastgele bölme, kopya satırlar, yanıltıcı metrikler. " +
      "Katkımız yeni bir algoritma değil; dikkatli bir değerlendirme ve çalışan bir uçtan uca sistem.");
  }

  // =====================================================================================
  // 7 — Experiment A pipeline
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
      [I.copy, "402.665", "satır (%40) birebir kopya gruplarındaydı. Kopyalar teke indirildi: bölmeden önce yapılmazsa test, ezberle kazanılır."],
      [I.banV, "32.215", "çelişkili etiketli grup (çoğu DDoS↔DoS aynı taşkın) tamamen silindi: −172.448 satır."],
      [I.search, "%39–43", "val/test satırlarının yakın kopyası (3 anlamlı basamak) eğitimde de var. Giderilemez; raporlanır."],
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
      "[BURAK · ~1:15] Kaynak: results/offline/final/prepare_report.json, dedup_report.json ve methodology.md §A.7. " +
      "CICIoT2023'ün CSV sürümü 309 dosyada 46,6 milyon satır. Tek bir tekdüze oranla, sınıf kotası koymadan yaklaşık 1 milyon satır örnekledik. Böylece doğal sınıf dağılımı korunuyor. " +
      "En önemli nokta kopyalar: 402.665 satır başka satırlarla birebir aynıydı. Bunları bölmeden önce kaldırmazsak aynı satır hem eğitimde hem testte olur ve test kümesi ezberle kazanılır. " +
      "Ayrıca aynı öznitelik vektörüne farklı etiket verilmiş 32.215 grup vardı; çoğu aynı taşkının DDoS ve DoS versiyonu. Doğru etiket belirsiz olduğu için bunları tamamen sildik. " +
      "Sonuçta 661.831 benzersiz satır kaldı; bölmeler arasında birebir örtüşme sıfır ve bu kodda assert ile kontrol ediliyor. Yakın kopya oranını da dürüstçe raporluyoruz: %39–43; bu tamamen giderilemiyor.");
  }

  // =====================================================================================
  // 8 — Splits & shortcut audit
  // =====================================================================================
  {
    const s = content("İki bölme stratejisi ve önceden dondurulan kısayol denetimi", "Deney A", "DENEY A · BÖLME", VIOLET);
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
    s.addNotes(
      "[BURAK · ~1:15] Kaynak: split_report.json, shortcut_audit.csv, feature_sets.json. " +
      "İki bölme kullandık. S1 klasik rastgele katmanlı bölme; ama aynı kaydın komşu pencereleri hem eğitimde hem testte olabiliyor. " +
      "S2 hibrit: en az 3 dosyası olan sınıflarda dosyalar bütün halinde ayrılıyor; az dosyalı 17 sınıfta ise her kayıt zaman sırasıyla bloklara bölünüyor. Bu yeni cihaza veya ağa genellemeyi değil, aynı laboratuvarın yeni kayıtlarına genellemeyi ölçüyor. " +
      "Sağda kısayol denetimi var: her özniteliği tek başına sığ bir ağaçla deniyoruz. CICIoT2023'te pencere boyutu sınıfa bağlı (10 ya da 100 paket); bu yüzden 'Number' gibi sayaçlar etiketi sızdırabiliyor. " +
      "En güçlü tekil öznitelik Number, 0,876 ile 0,95 eşiğinin altında; bu yüzden F2, F1 ile aynı çıktı. Bütün öznitelik setleri test sonuçlarını görmeden önce donduruldu.");
  }

  // =====================================================================================
  // 9 — Results macro-F1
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
      ["≤ 0,006", "F0 → F1 macro-F1 değişimi: modeller pencere sayaçlarına dayanmıyor."],
      ["S2 > S1", "daha iyi genelleme demek değil: S2 testinde benign payı %6,2 (S1: %3,5)."],
    ];
    st.forEach(([n, d], i) => {
      const y = 1.8 + i * 1.7;
      card(s, 8.5, y, 4.23, 1.55, { name: n });
      T(s, n, { x: 8.75, y: y + 0.15, w: 3.8, h: 0.55, fontSize: 28, bold: true, color: VIOLET });
      T(s, d, { x: 8.75, y: y + 0.72, w: 3.8, h: 0.75, fontSize: 13.5, color: TXT });
    });
    s.addNotes(
      "[BURAK · ~1:00] Kaynak: results/offline/final/metrics.csv (F1_no_window_count satırları). " +
      "Modeller doğrulama macro-F1'ine göre seçildi ve test kümesinde yalnızca bir kez değerlendirildi. En iyi sonuç Random Forest: S1'de 0,914, S2'de 0,937; XGBoost çok yakın. " +
      "Doğruluğu ana metrik olarak göstermiyoruz: saldırı sınıfı çoğunlukta olduğu için hiçbir şey öğrenmeyen Dummy bile %96,5 doğruluk alıyor; macro-F1 ise 0,49. " +
      "Pencere sayaçlarını çıkardığımızda macro-F1 en fazla 0,006 değişiyor; yani modeller bu bilinen kısayola dayanmıyor. Ama bu, hiçbir kısayol öğrenmedikleri anlamına gelmiyor. " +
      "S2'nin S1'den yüksek çıkması daha iyi genelleme anlamına gelmiyor: S2 test kümesindeki benign payı farklı (%6,2'ye karşı %3,5), bu da macro-F1'i etkiliyor.");
  }

  // =====================================================================================
  // 10 — Per category & FPR trade-off
  // =====================================================================================
  {
    const s = content("RF zor saldırıları daha iyi yakalıyor, XGBoost daha az yanlış alarm", "Deney A", "DENEY A · ÖDÜNLEŞİM", VIOLET);
    card(s, 0.6, 1.8, 8.0, 4.95, { name: "Kategori grafiği" });
    const cats = ["Benign", "DDoS", "DoS", "Mirai", "Spoofing", "Recon", "Web", "BruteForce"];
    s.addChart(pres.charts.BAR, [
      { name: "Random Forest", labels: cats, values: [0.930, 1.000, 1.000, 1.000, 0.874, 0.612, 0.690, 0.707] },
      { name: "XGBoost", labels: cats, values: [0.975, 1.000, 1.000, 1.000, 0.803, 0.462, 0.429, 0.366] },
    ], Object.assign(chartBase("Doğru sınıflanan test oranı · S2 · F1 seti (Benign: doğru red)"), {
      x: 0.7, y: 1.9, w: 7.8, h: 4.15, barDir: "col", barGrouping: "clustered", chartColors: [M_RF, M_XGB],
      valAxisMinVal: 0, valAxisMaxVal: 1.1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.00",
      dataLabelPosition: "outEnd", barGapWidthPct: 40, catAxisLabelFontSize: 12, dataLabelFontSize: 11,
    }));
    T(s, "Test örnek sayısı: Benign 6.287 · DDoS 64.846 · DoS 17.838 · Mirai 8.290 · Spoofing 1.504 · Recon 2.282 · Web 84 · BruteForce 41 — Web ve BruteForce çok az örnekli, gürültülü",
      { x: 0.85, y: 6.06, w: 7.6, h: 0.64, fontSize: 12, color: MUTED });
    const st = [
      ["0,070", "Random Forest FPR (S2): benign trafiğin %7'si alarm", M_RF],
      ["0,025", "XGBoost FPR (S2): üç kat daha az yanlış alarm", M_XGB],
      ["~1 ms", "1.000 satır çıkarım (CPU): RF 1,14 · XGB 0,97 · DT 0,05", TXT],
    ];
    st.forEach(([n, d, c], i) => {
      const y = 1.8 + i * 1.7;
      card(s, 8.9, y, 3.83, 1.55, { name: n });
      dot(s, 9.15, y + 0.34, 0.16, c);
      T(s, n, { x: 9.42, y: y + 0.15, w: 3.1, h: 0.55, fontSize: 28, bold: true, color: WHITE });
      T(s, d, { x: 9.15, y: y + 0.75, w: 3.4, h: 0.7, fontSize: 13.5, color: TXT });
    });
    s.addNotes(
      "[BURAK · ~1:00] Kaynak: per_label_test.csv (S2, F1 seti; kategori başına toplanmış) ve metrics.csv. " +
      "Hacimsel saldırılar (DDoS, DoS, Mirai) iki modelde de neredeyse %100 yakalanıyor. Farklar düşük hacimli saldırılarda: Recon, Web ve BruteForce'ta Random Forest belirgin şekilde daha iyi. " +
      "Bunun bedeli yanlış alarm: Random Forest benign trafiğin %7'sini saldırı sayıyor, XGBoost %2,5. Bir SOC ortamında bu ödünleşim önemli; hangi modelin seçileceği operasyonel önceliğe bağlı. " +
      "Web ve BruteForce test kümesinde sadece 84 ve 41 örnek; bu oranlar gürültülü, aşırı yorumlamıyoruz. Süreler tek çalıştırmadan, gösterge niteliğinde.");
  }

  // =====================================================================================
  // 11 — Dataset limitations
  // =====================================================================================
  {
    const s = content("Deney A neyi göstermiyor?", "Deney A", "DENEY A · SINIRLILIKLAR", VIOLET);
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
    s.addNotes(
      "[BURAK · ~0:45] Bu slaydı bilerek ayrı tuttuk: sonuçlarımızın neyi göstermediğini söylemek, ne gösterdiğini söylemek kadar önemli. " +
      "Satırlarda kayıt kimliği yok, bu yüzden kayıt seviyesindeki sızıntıyı tamamen dışlayamıyoruz. Ablasyon sadece bilinen tekil kısayolları test ediyor. " +
      "Veri tek bir laboratuvardan geliyor. Kullandığımız sürüm 39 öznitelikli revize CSV olduğu için makaleyle birebir karşılaştırma yapmıyoruz. " +
      "Ve tekrar: Deney A, Deney B'yi doğrulamaz. Şimdi sözü Kerem'e bırakıyorum; Deney B'yi anlatacak.");
  }

  // =====================================================================================
  // 12 — Architecture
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
    box(0.6, 1.95, 2.45, 1.55, I.desktop, "Simülatör", "3 sanal cihaz · seed'li · aynı yük formatı");
    box(0.6, 3.75, 2.45, 1.55, I.chip, "ESP32 · node02", "DHT telemetrisi (1 s) + düğmeyle senaryo");
    T(s, "Senaryo başlangıç/bitişi → iotguard/control (yalnızca yer gerçeği)", { x: 0.6, y: 5.5, w: 2.6, h: 0.95, fontSize: 12.5, color: MUTED });
    box(3.55, 2.85, 1.95, 1.55, I.server, "Mosquitto", "MQTT 3.1.1 · parola · yalıtılmış ağ");
    arrow(s, 3.05, 2.72, 0.5, 0.68);
    arrow(s, 3.05, 3.85, 0.5, 0.68, { flipV: true });
    arrow(s, 5.5, 3.62, 0.45, 0);
    // monitor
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
    // outputs
    const out = (y, ic, title, sub) => {
      card(s, 9.85, y, 2.88, 0.95, { name: title });
      s.addImage({ data: ic, x: 10.05, y: y + 0.17, w: 0.32, h: 0.32 });
      T(s, title, { x: 10.5, y: y + 0.12, w: 2.1, h: 0.4, fontSize: 15, bold: true, color: WHITE, valign: "middle" });
      T(s, sub, { x: 10.05, y: y + 0.55, w: 2.6, h: 0.32, fontSize: 12, color: MUTED });
    };
    out(1.95, I.dbC, "SQLite", "ham mesaj · skor · olay");
    out(3.2, I.chartC, "Dashboard", "Streamlit · DB salt okunur");
    out(4.45, I.chartC, "Sanal alarm", "alarm/state abonesi · AlarmView");
    card(s, 9.85, 5.7, 2.88, 0.95, { name: "Alarm durumu" });
    T(s, "Alarm lambası", { x: 10.05, y: 5.7, w: 1.5, h: 0.95, fontSize: 15, bold: true, color: WHITE, valign: "middle" });
    dot(s, 11.55, 6.04, 0.28, GREEN, true); dot(s, 11.9, 6.04, 0.28, AMBER, false, 70); dot(s, 12.25, 6.04, 0.28, RED, false, 70);
    arrow(s, 9.35, 2.42, 0.5, 0);
    arrow(s, 11.29, 2.9, 0, 0.3);
    arrow(s, 9.35, 4.92, 0.5, 0);
    arrow(s, 11.29, 5.4, 0, 0.3);
    s.addNotes(
      "[KEREM · ~1:15] Diyagramı soldan sağa geziyorum. Mesajlar iki kaynaktan geliyor: geliştirme ve tekrarlanabilir deneyler için seed'li bir simülatör, fiziksel deney için ESP32. İkisi de aynı konu ve yük formatını kullanıyor. " +
      "Mosquitto broker yalnızca yalıtılmış test ağında ve parola ile çalışıyor. Monitör her mesajı SQLite'a yazıyor, cihaz başına 5 saniyelik kayan pencerelerde 8 öznitelik hesaplıyor, üç dedektörü çalıştırıyor ve hibrit alarm politikasını uyguluyor. " +
      "Alarm durumu MQTT üzerinden yayınlanıyor; dashboard'daki sanal alarm bu konuya abone olup durumu kalp atışı, 6 saniye sonra bayatlama ve Last Will kurallarıyla gösteriyor; fiziksel bir alarm cihazımız yok. Dashboard veritabanını salt okunur açıyor; tek yetkisi, simülasyon modunda simülatörden sınırlı bir senaryo istemek. " +
      "Önemli bir tasarım kararı: senaryo etiketleri yalnızca control konusunda ve değerlendirme için kaydediliyor; modele hiçbir zaman girmiyor ve bunun birim testi var.");
  }

  // =====================================================================================
  // 13 — Testbed: features & scenarios
  // =====================================================================================
  {
    const s = content("Test ortamı: 8 öznitelik, 4 sınırlı senaryo", "Deney B", "DENEY B · TEST ORTAMI", CYAN);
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
      { text: "Değerlendirme: ", options: { bold: true, color: CYAN } }, { text: "3 oturum × 8 senaryo = 24 olay" },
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
    s.addNotes(
      "[KEREM · ~1:00] Kaynak: configs/testbed.toml, src/iotguard/testbed/features.py. " +
      "Her cihaz için 5 saniyelik, 1 saniye kayan pencerelerde 8 öznitelik hesaplıyoruz: mesaj sayısı, yük boyutları, mesajlar arası süreler, konu çeşitliliği ve izinsiz konu oranı. " +
      "Bir tasarım dersi: ilk sürümde sıra numarasının basamak sayısı arttıkça yük boyutu da büyüyordu ve model bunu normal sanıyordu; bu yüzden tüm alanları sabit uzunlukta gönderiyoruz, firmware de aynı kuralı uyguluyor. " +
      "Dört senaryomuz var: yüksek hız, büyük yük, beklenmeyen konu ve düzensiz aralık. Hepsi sınırlı: en fazla 50 mesaj/s, 4 KB, 60 saniye ve yalnızca kendi yalıtılmış broker'ımızda. " +
      "Dedektörler 20 dakikalık normal trafikle eğitiliyor, eşikler ayrı bir 20 dakikalık normal oturumda kalibre ediliyor. Hiçbir aşamada anomali verisi kullanılmıyor.");
  }

  // =====================================================================================
  // 14 — Detector comparison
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
      "[KEREM · ~1:15] Kaynak: results/testbed/sim/metrics_tables.md (pencere ve olay seviyesi; sim_eval_04–06). Bunlar simülasyon sonuçları; donanım sonuçları ayrı raporlanacak. " +
      "En güçlü dedektör en basiti çıktı: z-skor tabanı dört senaryonun hepsinde pencere recall'ü 1,00, normal pencerelerde yanlış pozitif oranı %0,03; 24 olayın 24'ünü medyan 0,8–1,05 saniyede yakaladı. " +
      "Konu kuralı kesin (precision 1, FPR 0) ama yalnızca beklenmeyen konu senaryosunu görüyor. " +
      "Isolation Forest büyük yük senaryosunu tamamen kaçırdı. Bu bir ayar hatası değil, yöntemin özelliği: ağaçlar bölme noktalarını eğitim verisinin aralığından seçtiği için 20 kat mesaj bile skoru eşiğin hemen üstünde, 0,715 civarında bırakıyor. Yüksek hızı yakalaması da bir eşik tesadüfü: doymuş skor eşiği yalnızca 0,003 aşıyor ve normal trafikte görülen en yüksek skorun (0,754) altında kalıyor. IF yine de yeni kombinasyonlarda, örneğin beklenmeyen konuda, anlamlı (pencere recall 0,89). " +
      "IF normal trafikte de sık uyarı veriyor; olay seviyesindeki başarısı kısmen tesadüfi olabilir (şans düzeyi 0,20–0,26). Bu da bizi hibrit politikaya götürüyor.");
  }

  // =====================================================================================
  // 15 — Hybrid alarm policy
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
      "[KEREM · ~1:30] Kaynak: results/testbed/sim/policy_comparison.csv, policy_freeze.json. " +
      "İlk sürümde her tekil IF uyarısı alarmı kırmızıya çeviriyordu ve normal çalışmada alarm yalnızca yaklaşık %82 yeşildi. " +
      "Hibrit politikada tek bir z-skor veya IF uyarısı yalnızca kaydediliyor; aynı cihazda aynı dedektörden art arda iki pencere uyarı verirse sarı, üç ve fazlası kırmızı. 'Art arda' 1 saniye aralıklı ardışık pencereler demek; eksik veya ısınma penceresi sayacı sıfırlıyor. Konu kuralı hemen sarı yakıyor ama tek başına asla kırmızı değil. " +
      "Politikayı yeni değerlendirme oturumlarını kaydetmeden önce dondurduk ve SHA-256 özetini kaydettik; eski oturumları yeniden kullanmadık. " +
      "Sonuç: yanlış alarm bölümleri cihaz-saat başına 18,7'den 6,2'ye indi, kırmızıya ulaşan olaylar 18/24'ten 24/24'e çıktı. Bedeli gecikme: medyan 0,8 s yerine 2,8 s. " +
      "Dürüstçe söylüyorum: %95 yeşil süre hedefimize ulaşamadık; çevrimdışı hesapta %93,2, canlı monitörün yayınladığı durumda %92,8. Örtüşen pencereler yüzünden tek bir tuhaf mesaj 5 pencerede birden görünebiliyor; bu yüzden 'art arda' kuralı beklenenden zayıf bir filtre.");
  }

  // =====================================================================================
  // 16 — Session timeline
  // =====================================================================================
  {
    const s = content("Bir değerlendirme oturumunun anatomisi (sim_eval_04)", "Deney B", "DENEY B · ZAMAN ÇİZELGESİ (SİMÜLASYON)", CYAN);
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
    s.addNotes(
      "[KEREM · ~0:45] Şekil repodan: results/testbed/sim/figures/dark/timeline_sim_eval_04.png (etiketleri İngilizce). " +
      "Üstteki şerit hibrit alarmın durumunu, alttaki üç panel her sanal cihazın Isolation Forest skorunu gösteriyor. Gri alanlar enjekte ettiğimiz senaryolar. " +
      "Görüldüğü gibi IF skoru normal dönemlerde de eşiğe sık yaklaşıyor ve aşıyor; tek bir IF uyarısının kırmızı yakmaması bu yüzden önemli. " +
      "Senaryolar kırmızıya ulaşıyor; ama örneğin 40. saniye civarında senaryo dışı kısa bir kırmızı da var. %95 hedefini tutturamamamızın nedeni bu tür bölümler.");
  }

  // =====================================================================================
  // 17 — Dashboard
  // =====================================================================================
  {
    pres.addSection({ title: "Demo ve donanım" });
    const s = content("SOC dashboard: canlı izleme ve olay geçmişi", "Demo ve donanım", "DEMO · DASHBOARD", GREEN);
    const lh = 4.95, lw = lh * 2400 / 1670;
    card(s, 0.6, 1.8, lw, lh, { fill: BG, line: LINE, name: "Canlı monitör çerçevesi" });
    s.addImage({ path: R("docs/presentation/assets/dashboard_live_alarm.png"), x: 0.6, y: 1.8, w: lw, h: lh,
      altText: "Canlı Güvenlik Monitörü: sim02 cihazında yüksek hız senaryosu, hibrit politika ALARM durumunda" });
    const rx = 0.6 + lw + 0.3, rw = 12.73 - rx;
    const hh = rw * 1410 / 2400;
    s.addImage({ path: R("docs/presentation/assets/dashboard_event_history.png"), x: rx, y: 1.8, w: rw, h: hh,
      altText: "Olay Geçmişi sayfası: dedektör olayları, süre ve şiddet" });
    T(s, [
      { text: "Canlı Güvenlik Monitörü: SİMÜLASYON rozeti, cihaz kartları, IF / z-skor skorları ve eşikleri, sanal alarm", options: { bullet: true, breakLine: true } },
      { text: "Olay Geçmişi: dedektör, süre, kurtarma; CSV dışa aktarma", options: { bullet: true, breakLine: true } },
      { text: "Veritabanı salt okunur · yalnızca 127.0.0.1", options: { bullet: true } },
    ], { x: rx, y: 1.8 + hh + 0.25, w: rw, h: 2.0, fontSize: 13.5, color: TXT, paraSpaceAfter: 5 });
    T(s, "Ekran görüntüleri: 11.12.2026 demo oturumu (sim02 · yüksek hız) — değerlendirme verisi değildir",
      { x: rx, y: 6.3, w: rw, h: 0.5, fontSize: 12, color: MUTED });
    s.addNotes(
      "[BURAK · ~0:45] Ekran görüntüleri 11 Aralık 2026'da sim_demo_slides_20261211 demo oturumundan alındı; değerlendirme verisi değil, sadece arayüzü gösteriyor. " +
      "Solda canlı monitör: sim02 cihazında yüksek hız senaryosu çalışıyor; mesaj hızı 20/s'ye çıkmış, z-skor ve IF eşiği aşmış ve hibrit politika ALARM durumuna geçmiş. Diğer iki cihaz normal. " +
      "Sağda olay geçmişi: hangi dedektörün, hangi cihazda, ne kadar süre alarm verdiğini ve olayın kapanıp kapanmadığını gösteriyor; CSV olarak dışa aktarılabiliyor. " +
      "Dashboard veritabanını salt okunur açıyor ve yalnızca bu bilgisayardan (127.0.0.1) erişilebilir. Şimdi canlı demoya geçiyoruz.");
  }

  // =====================================================================================
  // 18 — Live demo
  // =====================================================================================
  {
    const s = content("Canlı demo: senaryodan alarma ve geri dönüşe", "Demo ve donanım", "DEMO · CANLI", GREEN);
    const steps = [
      [CYAN, "Başlat", "demo.ps1 start", "broker + monitör + simülatör + dashboard (127.0.0.1)"],
      [GREEN, "Normal", "alarm YEŞİL", "kalp atışı 2 s · 3 cihaz normal"],
      [AMBER, "Senaryo", "high_rate · sim02", "dashboard'dan: 20 s, 20 msg/s"],
      [RED, "Alarm", "art arda 3 pencere", "aynı dedektörden → KIRMIZI · olay zaman çizelgesi"],
      [CYAN, "Geri dönüş", "kilit → YEŞİL", "demo.ps1 stop → STALE / OFFLINE"],
    ];
    const w = (12.13 - 4 * 0.25) / 5;
    steps.forEach(([c, h, a, b], i) => {
      const x = 0.6 + i * (w + 0.25), y = 1.8;
      card(s, x, y, w, 2.45, { name: h });
      dot(s, x + 0.25, y + 0.25, 0.42, c, true);
      T(s, String(i + 1), { x: x + 0.25, y: y + 0.25, w: 0.42, h: 0.42, fontSize: 15, bold: true, color: BG, align: "center", valign: "middle" });
      T(s, h, { x: x + 0.82, y: y + 0.25, w: w - 0.95, h: 0.42, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
      T(s, a, { x: x + 0.25, y: y + 0.88, w: w - 0.4, h: 0.4, fontSize: 15, color: c, bold: true });
      T(s, b, { x: x + 0.25, y: y + 1.35, w: w - 0.4, h: 0.95, fontSize: 13, color: MUTED });
    });
    card(s, 0.6, 4.5, 6.0, 2.25, { fill: SURF, dash: "dash", line: MUTED, name: "Demo videosu yer tutucu" });
    s.addImage({ data: I.video, x: 3.25, y: 4.75, w: 0.7, h: 0.7 });
    T(s, "[DEMO VİDEOSU — donanım gününden sonra eklenecek]", { x: 0.8, y: 5.55, w: 5.6, h: 0.4, fontSize: 15, bold: true, color: TXT, align: "center" });
    T(s, "Yedek: canlı demo aksarsa kayıtlı video + Olay Geçmişi'ndeki önceki oturum", { x: 0.8, y: 5.98, w: 5.6, h: 0.6, fontSize: 13.5, color: MUTED, align: "center" });
    card(s, 6.9, 4.5, 5.83, 2.25, { name: "Demo notları" });
    T(s, "Demo sırasında vurgulananlar", { x: 7.15, y: 4.68, w: 5.3, h: 0.4, fontSize: 16, bold: true, color: WHITE });
    T(s, [
      { text: "Senaryo etiketi modele girmez — yalnızca değerlendirme için", options: { bullet: true, breakLine: true } },
      { text: "Ekranda SİMÜLASYON rozeti: sonuçlar donanımla karışmaz", options: { bullet: true, breakLine: true } },
      { text: "Donanım modunda aynı akış: ESP32 düğmesi → sanal alarm", options: { bullet: true } },
    ], { x: 7.15, y: 5.15, w: 5.35, h: 1.5, fontSize: 13.5, color: TXT, paraSpaceAfter: 5 });
    s.addNotes(
      "[BURAK yürütür, KEREM anlatır · ~3:00] Hazırlık: sunumdan önce '.\\scripts\\demo.ps1 start' ile her şey çalışır durumda olsun ve dashboard açık olsun. " +
      "1) Dashboard'da alarm yeşil, üç cihaz normal, kalp atışı 2 saniye. 2) Live Security Monitor sayfasından high_rate senaryosunu sim02 için başlat. " +
      "3) Aynı dedektörün art arda ikinci uyarı penceresinde sarı, üçüncüsünde kırmızı; olay zaman çizelgesinde z-skor ve IF olayları görünür. 4) Senaryo 20 saniye sürer; son kırmızı tetiklemeden 10 saniye sonra (kırmızı kilit) alarm yeşile döner. " +
      "5) Event History sayfasında olayı göster. 6) Hata senaryosu: '.\\scripts\\demo.ps1 stop' → alarm STALE / OFFLINE. " +
      "Bir şey ters giderse: kayıtlı demo videosuna geç [video yarın eklenecek] ve Event History'deki önceki oturumu göster. Videoyu bu slayttaki yer tutucuya ekleyin.");
  }

  // =====================================================================================
  // 19 — Physical setup
  // =====================================================================================
  {
    const s = content("Fiziksel kurulum: 1 ESP32 + DHT + düğme, sanal alarm", "Demo ve donanım", "DONANIM · KURULUM", GREEN);
    const ph = [["[FOTOĞRAF: ESP32 + DHT sensörü + düğme]", 0.6], ["[FOTOĞRAF: dashboard sanal alarm ekranı]", 4.45]];
    ph.forEach(([t, x]) => {
      card(s, x, 1.8, 3.55, 3.35, { fill: SURF, dash: "dash", line: MUTED, name: t });
      s.addImage({ data: I.camera, x: x + 1.425, y: 2.75, w: 0.7, h: 0.7 });
      T(s, t, { x: x + 0.2, y: 3.6, w: 3.15, h: 0.8, fontSize: 14, bold: true, color: TXT, align: "center" });
    });
    card(s, 0.6, 5.4, 7.4, 1.35, { name: "Durum" });
    s.addImage({ data: I.check, x: 0.85, y: 5.6, w: 0.3, h: 0.3 });
    T(s, "Hazır: node02 firmware derlendi (ESP32 %69 flash); alarm yazılımı birim testli", { x: 1.3, y: 5.55, w: 6.55, h: 0.4, fontSize: 13.5, color: TXT, valign: "middle" });
    s.addImage({ data: I.hourglass, x: 0.85, y: 6.2, w: 0.3, h: 0.3 });
    T(s, "Bekliyor: flaşlama, kablolama ve ölçüm — sonuçlar uydurulmaz", { x: 1.3, y: 6.15, w: 6.55, h: 0.4, fontSize: 13.5, color: AMBER, valign: "middle" });
    const sp = [
      [I.chip, "ESP32 · node02", ["DHT → GPIO4 · düğme → GPIO27", "1 s telemetri · 2,4 GHz hotspot · MQTT parola", "Düğme → tek sınırlı senaryo + control kaydı"]],
      [I.chartC, "Sanal alarm · dashboard", ["alarm/state abonesi (QoS 1), aynı AlarmView kuralları", "Kalp atışı 2 s · 6 s gelmezse STALE / OFFLINE", "Last Will → anında OFFLINE", "Fiziksel alarm cihazı yok: yalnızca yazılım göstergesi"]],
    ];
    let y = 1.8;
    sp.forEach(([ic, h, lines], i) => {
      const hgt = i === 0 ? 2.05 : 2.65;
      card(s, 8.3, y, 4.43, hgt, { name: h });
      iconIn(s, ic, 8.5, y + 0.2, 0.55, CYAN);
      T(s, h, { x: 9.2, y: y + 0.2, w: 3.4, h: 0.55, fontSize: 16, bold: true, color: WHITE, valign: "middle" });
      T(s, lines.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < lines.length - 1 } })),
        { x: 8.5, y: y + 0.88, w: 4.1, h: hgt - 1.0, fontSize: 13, color: TXT, paraSpaceAfter: 3 });
      y += hgt + 0.25;
    });
    s.addNotes(
      "[KEREM · ~0:45] Kaynak: docs/hardware_plan.md, docs/hardware_day.md, firmware/. " +
      "Elimizde tek bir ESP32 var; bu yüzden fiziksel deney tek cihazlı. ESP32 node02 rolünde: DHT sensöründen sıcaklık ve nem telemetrisi gönderiyor, düğmeye basınca tek bir sınırlı senaryo çalıştırıyor. " +
      "Alarm göstergesi fiziksel değil: dashboard'daki sanal alarm, fiziksel bir alarm düğümüyle aynı abone kurallarını (kalp atışı, bayatlama, Last Will) uyguluyor; bu kuralların birim testleri var. Yani donanımda cihaz → broker → tespit yolunu gerçekten gösteriyoruz, alarm yolunu ise yazılım olarak. " +
      "Durum: node02 firmware'i derleniyor, ama kart henüz flaşlanmadı ve ölçüm yapılmadı. [FOTOĞRAF yer tutucularını donanım gününde doldurun.]");
  }

  // =====================================================================================
  // 20 — Physical results (placeholders)
  // =====================================================================================
  {
    const s = content("Fiziksel deney sonuçları (donanım günü)", "Demo ve donanım", "DONANIM · SONUÇLAR", GREEN);
    const h = (t) => ({ text: t, options: { bold: true, color: MUTED, fill: { color: SURF2 }, fontSize: 14 } });
    const P = { text: "[DONANIM SONUCU]", options: { color: AMBER, italic: true, bold: true } };
    const rows = [
      [h("Ölçüt (yalnızca donanım modeli)"), h("node02 · hw_eval_01–03")],
      ["Olay tespiti (alarm)", { text: "[DONANIM SONUCU] / 24", options: P.options }],
      ["Kırmızıya ulaşan olay", { text: "[DONANIM SONUCU] / 24", options: P.options }],
      ["Medyan tespit gecikmesi (s)", P],
      ["Yanlış alarm bölümü / cihaz-saat", P],
      ["Senaryosuz yeşil süre (%)", P],
      ["Canlı ↔ yeniden oynatma uyuşması", P],
      ["Stale testi (monitör durdurma → sanal alarm)", P],
    ];
    s.addTable(rows, {
      x: 0.6, y: 1.8, w: 7.4, colW: [4.2, 3.2], rowH: 0.6, fontSize: 14, color: TXT, fontFace: "Calibri",
      fill: { color: SURF }, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", margin: [0.05, 0.15, 0.05, 0.15],
    });
    card(s, 8.3, 1.8, 4.43, 3.0, { name: "Protokol" });
    T(s, "Protokol (önceden sabit)", { x: 8.55, y: 1.98, w: 4.0, h: 0.4, fontSize: 16, bold: true, color: WHITE });
    T(s, [
      { text: "20 dk normal eğitim (hw_train_normal)", options: { bullet: true, breakLine: true } },
      { text: "Ayrı 20 dk kalibrasyon (hw_cal_normal_20m)", options: { bullet: true, breakLine: true } },
      { text: "3 oturum × 8 düğme senaryosu = 24 olay", options: { bullet: true, breakLine: true } },
      { text: "Politika ve eşik kuralları veriden önce donduruldu", options: { bullet: true } },
    ], { x: 8.55, y: 2.45, w: 4.0, h: 2.2, fontSize: 13.5, color: TXT, paraSpaceAfter: 5 });
    card(s, 8.3, 5.05, 4.43, 1.7, { fill: AMBER, transparency: 88, line: AMBER, name: "Uyarı" });
    s.addImage({ data: I.warn, x: 8.52, y: 5.25, w: 0.32, h: 0.32 });
    T(s, "Tek cihaz → yanlış alarm oranı daha az kesin. Simülasyon sonuçlarıyla birleştirilmez veya karşılaştırma tablosuna konmaz.",
      { x: 8.98, y: 5.2, w: 3.6, h: 1.45, fontSize: 13.5, color: TXT });
    s.addNotes(
      "[KEREM · ~0:45] DONANIM GÜNÜNDEN SONRA DOLDURULACAK: değerleri results/testbed/hw/ altındaki dosyalardan (metrics_tables.md, policy_comparison.csv, evaluation_summary.json) aynen kopyalayın; tahmin veya yuvarlanmış 'güzel' sayı yazmayın. " +
      "Ölçüm yapılmadıysa bu slaydı 'yazılım hazır, ölçüm bekliyor' olarak sunun: firmware derleniyor, prosedür docs/hardware_day.md içinde; sayı uydurmuyoruz. " +
      "Anlatım: donanım modeli simülasyondan tamamen ayrı eğitildi; 20 dakika normal eğitim, ayrı 20 dakika kalibrasyon ve 3 oturumda 8'er düğme senaryosu. Tek cihaz olduğu için yanlış alarm oranı daha az kesin.");
  }

  // =====================================================================================
  // 21 — Limitations & safety
  // =====================================================================================
  {
    pres.addSection({ title: "Kapanış" });
    const s = content("Sınırlılıklar ve güvenlik önlemleri", "Kapanış", "KAPANIŞ", TXT);
    const cols = [
      ["Deney B sınırlılıkları", AMBER, I.warn, [
        "Senaryolar sentetik ve önceden biliniyor",
        "Küçük değerlendirme: 24 olay (simülasyon)",
        "Abone seviyesi: cihaz kimliği konu adına dayanır, taklit edilebilir",
        "Simülasyon jitter'ı gerçek Wi-Fi'dan küçük",
        "%95 yeşil süre hedefi kaçırıldı (%92,8)",
        "Donanım deneyi tek ESP32 ile; alarm göstergesi sanal (fiziksel alarm cihazı yok)",
      ]],
      ["Güvenlik ve etik", GREEN, I.lock, [
        "Tüm senaryolar sınırlı: ≤50 msg/s, ≤4 KB, ≤60 s",
        "Yalnızca kendi yalıtılmış ağımız ve broker'ımız; üçüncü taraf sistem yok",
        "Broker: yalnızca loopback + test arayüzü, kullanıcı/parola",
        "Parolalar repoda yok (ortam değişkeni); secrets.h git dışında",
        "Senaryo etiketleri modele girmez (birim testi)",
        "Sonuç uydurulmaz; eksik ölçüm açıkça işaretlenir",
      ]],
    ];
    const w = (12.13 - 0.3) / 2;
    cols.forEach(([h, c, ic, lines], i) => {
      const x = 0.6 + i * (w + 0.3);
      card(s, x, 1.8, w, 4.95, { name: h });
      iconIn(s, ic, x + 0.3, 2.05, 0.62, c);
      T(s, h, { x: x + 1.1, y: 2.05, w: w - 1.4, h: 0.62, fontSize: 19, bold: true, color: WHITE, valign: "middle" });
      T(s, lines.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < lines.length - 1 } })),
        { x: x + 0.35, y: 3.0, w: w - 0.7, h: 3.6, fontSize: 16.5, color: TXT, paraSpaceAfter: 13 });
    });
    s.addNotes(
      "[BURAK · ~0:45] Deney B'nin sınırlılıklarını açıkça sayıyoruz: senaryolar sentetik ve önceden biliniyor, değerlendirme 24 olayla küçük, abone seviyesinde cihaz kimliği konu adına dayandığı için taklit edilebilir, simülasyondaki zamanlama oynaması gerçek Wi-Fi'dan küçük. %95 hedefini kaçırdık ve donanım deneyi tek ESP32 ile. " +
      "Güvenlik tarafında: bütün senaryolar sınırlı ve yalnızca kendi yalıtılmış ağımızda çalışıyor; hiçbir üçüncü taraf sisteme trafik gönderilmiyor. Broker yalnızca loopback ve test arayüzünde, parolayla. Parolalar repoda tutulmuyor. Ve hiçbir sonucu uydurmuyoruz; ölçülmeyen her şey açıkça işaretli.");
  }

  // =====================================================================================
  // 22 — Conclusion
  // =====================================================================================
  {
    const s = content("Sonuç ve gelecek çalışmalar", "Kapanış", "KAPANIŞ", TXT);
    const big = [
      ["DENEY A", VIOLET, "0,937", "en iyi macro-F1 (RF, S2) — kopya temizliği ve sızıntı farkında bölmeyle; kısayollar tamamen dışlanamaz"],
      ["DENEY B · SİMÜLASYON", CYAN, "24/24", "senaryo kırmızıya ulaştı (medyan 2,8 s); en güçlü dedektör basit z-skor, IF hacimsel anomalilerde doydu"],
      ["DÜRÜST SONUÇ", AMBER, "%92,8", "senaryosuz yeşil süre — %95 hedefinin altında; yanlış alarmlar 18,7 → 6,2 / cihaz-saat"],
    ];
    const w = (12.13 - 2 * 0.3) / 3;
    big.forEach(([lab, c, n, d], i) => {
      const x = 0.6 + i * (w + 0.3);
      card(s, x, 1.8, w, 2.85, { name: lab });
      T(s, lab, { x: x + 0.3, y: 2.0, w: w - 0.6, h: 0.32, fontSize: 12, bold: true, color: c, fontFace: MONO, charSpacing: 1 });
      T(s, n, { x: x + 0.3, y: 2.35, w: w - 0.6, h: 0.9, fontSize: 48, bold: true, color: WHITE });
      T(s, d, { x: x + 0.3, y: 3.3, w: w - 0.6, h: 1.25, fontSize: 14, color: TXT });
    });
    card(s, 0.6, 4.95, 12.13, 1.8, { fill: SURF2, name: "Gelecek çalışmalar" });
    T(s, "Gelecek çalışmalar", { x: 0.9, y: 5.1, w: 6, h: 0.4, fontSize: 17, bold: true, color: WHITE });
    const fw = [
      [I.userShield, "Broker seviyesinde istemci kimliği (konu taklidine karşı)"],
      [I.flaskC, "Daha uzun normal kayıtlar, gerçek cihaz çeşitliliği"],
      [I.codeBranch, "Tam yakalama-ayrık değerlendirme, yeni veri setleri (ör. CIC IoT-DIAD 2024)"],
    ];
    const fwW = (12.13 - 0.6) / 3;
    fw.forEach(([ic, t], i) => {
      const x = 0.9 + i * fwW;
      s.addImage({ data: ic, x, y: 5.68, w: 0.38, h: 0.38 });
      T(s, t, { x: x + 0.55, y: 5.6, w: fwW - 0.75, h: 0.95, fontSize: 14, color: TXT });
    });
    s.addNotes(
      "[BURAK · ~1:00] Üç cümleyle bitiriyorum. Ne yaptık: iki ayrı deney ve çalışan uçtan uca bir sistem kurduk. " +
      "Ne bulduk: Deney A'da kopya temizliği ve sızıntı farkında bölmeyle en iyi macro-F1 0,937, ama kısayolları tamamen dışlayamıyoruz. Deney B'de simülasyonda hibrit politika 24 senaryonun hepsini kırmızıya taşıdı ve yanlış alarmları üçte bire indirdi; en güçlü dedektör basit z-skordu. " +
      "Neyi iddia etmiyoruz: %95 yeşil hedefini tutturamadık, Deney A Deney B'yi doğrulamıyor ve donanım sonuçları ayrı raporlanacak. " +
      "Gelecekte broker seviyesinde istemci kimliği, daha uzun kayıtlar ve tamamen kayıt-ayrık bir değerlendirme yapmak istiyoruz.");
  }

  // =====================================================================================
  // 23 — References
  // =====================================================================================
  {
    const s = content("Kaynakça", "Kapanış", "KAPANIŞ · KAYNAKLAR", TXT);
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
    s.addNotes("[BURAK · ~0:10] Kaynaklar docs/references.md dosyasında; her biri 4 Aralık 2026'da yayıncı veya dizin kaydına karşı kontrol edildi. Bu slaydı hızlı geçiyoruz.");
  }

  // =====================================================================================
  // 24 — Thanks / Q&A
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
      "Olası sorular ve cevapları konuşma metinlerinde (konusma_metni_kerem.md, konusma_metni_burak.md). Yedek slaytlar: karışıklık matrisleri, gecikme dağılımı, tam metrik tablosu.");
  }

  // =====================================================================================
  // Backup slides
  // =====================================================================================
  pres.addSection({ title: "Yedek" });
  {
    const s = content("Yedek: karışıklık matrisleri (S2 · F1 seti)", "Yedek", "YEDEK · DENEY A", VIOLET);
    const w = 12.13, h = w * 910 / 3282;
    card(s, 0.6, 1.9, w, h + 0.1, { fill: FIGBG });
    s.addImage({ path: R("results/offline/final/figures/dark/confusion_S2_capture_F1_no_window_count.png"), x: 0.6, y: 1.95, w, h,
      altText: "S2 hibrit bölme, F1 öznitelik seti: dört modelin satır-normalize karışıklık matrisleri" });
    T(s, "Satır-normalize, test kümesi. RF: benign'in 437'si (0,070) yanlış alarm; XGB: 157 (0,025). Kaynak: results/offline/final/figures/dark/",
      { x: 0.6, y: 2.1 + h + 0.2, w: 12.13, h: 0.6, fontSize: 13, color: MUTED });
    s.addNotes("[YEDEK] Soru gelirse: RF ve XGBoost arasındaki yanlış alarm farkı benign satırında net görülüyor. Dummy her şeyi saldırı diyor.");
  }
  {
    const s = content("Yedek: olay başına tespit gecikmesi (simülasyon)", "Yedek", "YEDEK · DENEY B", CYAN);
    const w = 12.13, h = w * 1012 / 3598;
    card(s, 0.6, 1.9, w, h + 0.1, { fill: FIGBG });
    s.addImage({ path: R("results/testbed/sim/figures/dark/detection_latency.png"), x: 0.6, y: 1.95, w, h,
      altText: "Senaryo ve dedektör başına olay tespit gecikmesi; canlı ve yeniden oynatma" });
    T(s, "Dolu nokta: canlı yayın zamanı · boş nokta: yeniden oynatma (pencere sonu) · çizgi: medyan. Tespit edilmeyen olaylar gösterilmez (ör. IF · büyük yük 0/6).",
      { x: 0.6, y: 2.1 + h + 0.2, w: 12.13, h: 0.6, fontSize: 13, color: MUTED });
    s.addNotes("[YEDEK] Canlı ve yeniden oynatma skorları birebir aynı (max fark 0); medyan yayın gecikmesi ~15 ms. Kaynak: evaluation_summary.json.");
  }
  {
    const s = content("Yedek: tüm test metrikleri (Deney A)", "Yedek", "YEDEK · DENEY A", VIOLET);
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
    s.addNotes("[YEDEK] Kaynak: methodology.md §A.7 ve results/offline/final/metrics_table.md. F2 = F1 olduğu için ayrı gösterilmedi. Süreler tek çalıştırma, gösterge niteliğinde.");
  }

  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.PPTX_SKILL_THEME || "./apply_theme.js");
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
