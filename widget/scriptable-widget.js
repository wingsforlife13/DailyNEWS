// 朝のニュース ウィジェット (Scriptable用)
// ウィジェットの「Parameter」で表示内容を切り替えます:
//   (空)=ニュース全分野 / politics=政治 / economy=経済 / markets=株価指数 / geopolitics=地政学 / semis=半導体・技術 / top=注目
//   skill=今日のスキル(コンサル向けトピック)

// ★自分の公開URLに書き換える(末尾の / まで)
const BASE = "https://wingsforlife13.github.io/DailyNEWS/";

const fm = FileManager.local();
const cachePath = fm.joinPath(fm.cacheDirectory(), "morning-news.json");
async function loadData() {
  try {
    const d = await new Request(BASE + "news.json?t=" + Date.now()).loadJSON();
    fm.writeString(cachePath, JSON.stringify(d));
    return d;
  } catch (e) {
    return fm.fileExists(cachePath) ? JSON.parse(fm.readString(cachePath)) : null;
  }
}

const data = await loadData();
const param = (args.widgetParameter || "all").trim();
const family = config.widgetFamily || "medium";
const SUB = new Color("#8e93a8");

const w = new ListWidget();
const grad = new LinearGradient();
grad.colors = [new Color("#151824"), new Color("#0b0d14")];
grad.locations = [0, 1];
w.backgroundGradient = grad;
w.setPadding(14, 14, 12, 14);
w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);

function text(parent, str, font, color, lines) {
  const t = parent.addText(str);
  t.font = font;
  t.textColor = color;
  if (lines) t.lineLimit = lines;
  return t;
}

if (!data) {
  text(w, "データを読み込めません", Font.semiboldSystemFont(13), Color.white());
  w.url = BASE;
} else if (param === "skill") {
  // ---------- 今日のスキル ----------
  const list = (data.skills || []).slice().sort((a, b) => String(b.date).localeCompare(String(a.date)));
  const t = list.find((x) => x.date === data.date) || list[0];
  const cats = data.skillCategories || [];
  const cat = t ? cats.find((c) => c.id === t.category) : null;
  const col = new Color(cat ? cat.color : "#f76707");
  w.url = BASE + "#skills";
  const head = w.addStack();
  head.centerAlignContent();
  text(head, "📚 今日のスキル", Font.heavySystemFont(family === "small" ? 12 : 14), col);
  head.addSpacer();
  if (cat && family !== "small") text(head, cat.label, Font.boldSystemFont(10), SUB);
  w.addSpacer(8);
  if (!t) {
    text(w, "まだスキルがありません", Font.systemFont(12), SUB);
  } else {
    text(w, t.title, Font.boldSystemFont(family === "small" ? 13 : 15), Color.white(), family === "small" ? 5 : 3).minimumScaleFactor = 0.85;
    if (family !== "small") {
      w.addSpacer(6);
      const pts = (t.points || []).slice(0, family === "large" ? 3 : 1);
      pts.forEach((p, i) => {
        text(w, `${i + 1}. ${p}`, Font.systemFont(12), new Color("#c9cde0"), family === "large" ? 3 : 2);
        w.addSpacer(4);
      });
      if (family === "large" && t.action) {
        w.addSpacer(4);
        text(w, "▶ " + t.action, Font.semiboldSystemFont(12), col, 3);
      }
    }
  }
  w.addSpacer();
} else {
  // ---------- ニュース ----------
  const cats = data.categories;
  const sel = cats.find((c) => c.id === param || c.label === param);
  const items = sel ? data.items.filter((i) => i.category === sel.id) : data.items;
  const colorOf = (id) => new Color((cats.find((c) => c.id === id) || { color: "#868e96" }).color);
  const labelOf = (id) => (cats.find((c) => c.id === id) || { label: "" }).label;

  const head = w.addStack();
  head.centerAlignContent();
  const d = new Date(data.date + "T00:00:00+09:00");
  text(head, sel ? sel.label : "今日の重要ニュース", Font.heavySystemFont(family === "small" ? 12 : 14), sel ? new Color(sel.color) : Color.white());
  head.addSpacer();
  text(head, `${d.getMonth() + 1}/${d.getDate()}`, Font.mediumSystemFont(11), SUB);
  w.addSpacer(8);

  const max = { small: 2, medium: 3, large: 6 }[family] ?? 3;
  const shown = items.slice(0, max);
  shown.forEach((it, idx) => {
    const row = w.addStack();
    row.centerAlignContent();
    row.spacing = 8;
    if (family !== "small") row.url = it.link; // 行タップで記事へ
    const bar = row.addText("▍");
    bar.font = Font.boldSystemFont(family === "small" ? 24 : 26);
    bar.textColor = colorOf(it.category);
    const col = row.addStack();
    col.layoutVertically();
    col.spacing = 1;
    if (family !== "small" && !sel) text(col, labelOf(it.category), Font.boldSystemFont(9), colorOf(it.category));
    const tx = text(col, it.title, Font.semiboldSystemFont(family === "small" ? 12 : 13), Color.white(), family === "small" ? 3 : 2);
    tx.minimumScaleFactor = 0.9;
    if (idx < shown.length - 1) w.addSpacer(family === "large" ? 9 : 6);
  });
  if (!shown.length) text(w, "この分野の記事はまだありません", Font.systemFont(12), SUB);
  w.addSpacer();
  w.url = BASE + (sel ? "#" + sel.id : "");
}

if (config.runsInWidget) Script.setWidget(w);
else await w.presentMedium();
Script.complete();
