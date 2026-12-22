#!/usr/bin/env python3
"""news.json を今日の内容に更新し、Claudeアーティファクト用のHTMLも書き出す。

  python3 -I tools/update_data.py --today today.json [--prices prices.json] [--n225 n225.txt] [--page page.html]

today.json: {"date","updatedAt","brief","items":[...],"skill":{...},"extraSkills":[...],
             "aiSkill":{...},"extraAiSkills":[...],
             "terms":[{"term","aliases":[...],"category","desc","why"}],"extraTerms":[...],
             "asOf":"12/18(金)","prices":{"id":["価格","前日比","前日比%"]}}
             (skill / extraSkills / aiSkill / extraAiSkills / terms / extraTerms / prices は省略可)
prices.json: GitHub Actions(tools/fetch_prices.py)が毎朝保存する全銘柄の終値。これを最優先で使い、
             日本株の基準日(asOf)もここから決める。古いファイルや、基準日がそろわない銘柄は使わない
n225.txt  : (予備)1行に「コード|現値|前日比|騰落率」。日経225の全銘柄

quotes.items の銘柄・並び・名前と、過去の skills / aiSkills / terms は変更しない。
終値の履歴(quotes.hist、チャート用)には、今日の値を自動で1日分足す。
  hist = {"dates":"2026-12-17,2026-12-18", "v":{"銘柄id":"3273,3314"}}(値がない日は空欄)
今日の値がない銘柄、計算が合わない銘柄は「取得できず」(null)にする。
"""
import argparse, datetime, json, pathlib, re, sys, unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
NUM = re.compile(r"^\d[\d,]*(\.\d+)?$")
DIFF = re.compile(r"^([+-]\d[\d,]*(\.\d+)?|±?0(\.0+)?)$")
PCT = re.compile(r"^([+-]?\d+(\.\d+)?)%$")
CATS = {"politics", "economy", "markets", "geopolitics", "semis", "ai", "top"}


def norm(s):
    return str(s or "").strip().replace("−", "-").replace("－", "-").replace("＋", "+")


def num(s):
    return float(s.replace(",", "").replace("+", "").replace("±", ""))


def check(price, chg, pct):
    """形式と、前日比÷前日終値=騰落率 を確かめる。だめなら理由を返す"""
    if not NUM.match(price):
        return "価格の形式"
    if chg and not DIFF.match(chg):
        return "前日比の形式"
    if pct and not PCT.match(pct):
        return "騰落率の形式"
    if chg and pct:
        p, c = num(price), num(chg)
        if p <= c or abs(c / (p - c) * 100 - num(pct[:-1])) > 0.06:
            return "前日比と騰落率が合わない"
    return ""


def weekday_before(day):
    day -= datetime.timedelta(days=1)
    while day.weekday() > 4:
        day -= datetime.timedelta(days=1)
    return day


def add_history(q, today, as_of, warn, keep=260):
    """終値の履歴に今日の値を足す。日本株は基準日、米国株・為替は直前の米国の平日の値とみなす"""
    h = q.setdefault("hist", {"dates": "", "v": {}})
    dates = [x for x in h["dates"].split(",") if x]
    data = {k: {d: x for d, x in zip(dates, v.split(",")) if x} for k, v in h["v"].items()}
    run = datetime.date.fromisoformat(today)
    us_day = weekday_before(run)
    m = re.match(r"^(\d{1,2})/(\d{1,2})", as_of or "")
    jp_day = None
    if m:
        jp_day = datetime.date(run.year, int(m[1]), int(m[2]))
        if jp_day > run:
            jp_day = jp_day.replace(year=run.year - 1)
    else:
        warn.append("asOf が読めないため、日本株の履歴は追加せず: " + str(as_of))
    for x in q["items"]:
        day = jp_day if x["group"] == "jp" or x["id"] in ("n225", "topix") else us_day
        if not day or x["price"] is None:
            continue
        s, key, price = data.setdefault(x["id"], {}), day.isoformat(), x["price"].replace(",", "")
        before = sorted(d for d in s if d < key)
        if before and key not in s:
            last = float(s[before[-1]])
            chg = num(x["chg"]) if x["chg"] else None
            if float(price) == last and chg != 0:
                continue  # 休場日: 前回と同じ終値なので足さない
            if chg is not None and before[-1] == weekday_before(day).isoformat():
                ratio = (float(price) - chg) / last
                if not 0.8 < ratio < 1.25:  # 株式分割など。過去の値を今の基準にそろえる
                    for d in before:
                        s[d] = f"{float(s[d]) * ratio:.10g}"
                    warn.append(f"{x['name']}({x['code']}): 株式分割などとみて過去の履歴を{ratio:.4g}倍に調整")
        s[key] = price
    dates = sorted({d for s in data.values() for d in s})[-keep:]
    h["dates"] = ",".join(dates)
    h["v"] = {k: ",".join(s.get(d, "") for d in dates) for k, s in data.items()}
    return len(dates)


def load_prices(path, items, run, warn):
    """prices.json から {id: [価格, 前日比, 騰落率]} と日本株の基準日を返す。使えないときは ({}, None)"""
    try:
        p = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        made = datetime.datetime.fromisoformat(p["generatedAt"])
    except (OSError, ValueError, KeyError) as e:
        warn.append(f"prices.json を読めないため使わず: {e}")
        return {}, None
    if made.astimezone(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat() != run:
        warn.append(f"prices.json が今日のものではないため使わず: {p['generatedAt']}")
        return {}, None
    kind = {x["id"]: "fx" if x["id"] == "usdjpy" else "jp" if x["group"] == "jp" or x["id"] in ("n225", "topix") else "us"
            for x in items}
    got = {k: v for k, v in p["items"].items() if k in kind}
    out, jp_day = {}, None
    for m in ("jp", "us", "fx"):
        days = [v["date"] for k, v in got.items() if kind[k] == m]
        if not days:
            continue
        day = max(set(days), key=days.count)  # その市場の大半の銘柄の取引日
        if (datetime.date.fromisoformat(run) - datetime.date.fromisoformat(day)).days > 7:
            warn.append(f"{m} の株価の日付が古いため使わず: {day}")
            continue
        jp_day = day if m == "jp" else jp_day
        for k, v in got.items():
            if kind[k] == m and v["date"] == day:
                out[k] = [v["price"], v["chg"], v["pct"]]
    return out, jp_day


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True)
    ap.add_argument("--prices")
    ap.add_argument("--n225")
    ap.add_argument("--page")
    a = ap.parse_args()

    path = ROOT / "news.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    t = json.loads(pathlib.Path(a.today).read_text(encoding="utf-8"))
    warn = []

    if not re.match(r"^\d{4}-\d\d-\d\d$", t["date"]):
        sys.exit("date は YYYY-MM-DD")
    for it in t["items"]:
        if it.get("category") not in CATS or not it.get("title") or not re.match(r"^https?://", it.get("link", "")):
            sys.exit("記事の形式が不正: " + str(it.get("title")))
    d["date"], d["updatedAt"], d["brief"], d["items"] = t["date"], t["updatedAt"], t["brief"], t["items"]
    d["targetMin"] = d.get("targetMin", 45)

    # スキル: 過去分は残し、今日の1件だけ置き換え/追加
    def merge(key, one, extra, name):
        skills = d.setdefault(key, [])
        for s in extra or []:
            if not any(x["date"] == s["date"] and x["title"] == s["title"] for x in skills):
                skills.append(s)
        if one:
            if one["date"] != t["date"]:
                sys.exit(name + ".date が今日ではありません")
            same = [i for i, x in enumerate(skills) if x["date"] == t["date"]]
            if same:
                skills[same[-1]] = one
            else:
                skills.append(one)
        return skills

    skills = merge("skills", t.get("skill"), t.get("extraSkills"), "skill")
    ai = t.get("aiSkill")
    if ai and ai.get("category") not in {c["id"] for c in d["aiSkillCategories"]}:
        sys.exit("aiSkill.category が不正: " + str(ai.get("category")))
    ai_skills = merge("aiSkills", ai, t.get("extraAiSkills"), "aiSkill")

    # 用語集: 過去分は残し、まだない用語だけ追加する(今日追加した用語は書き直せる)
    terms = d.setdefault("terms", [])

    def key(s):
        return re.sub(r"[\s・()()]", "", unicodedata.normalize("NFKC", s)).lower()

    for g in t.get("extraTerms", []) + [dict(x, date=t["date"]) for x in t.get("terms", [])]:
        if g.get("category") not in CATS or not g.get("term") or not g.get("desc"):
            sys.exit("用語の形式が不正: " + str(g.get("term")))
        names = {key(x) for x in [g["term"], *g.get("aliases", [])]}
        old = next((i for i, x in enumerate(terms) if key(x["term"]) == key(g["term"])), None)
        if old is not None:
            if terms[old]["date"] == g["date"]:
                terms[old] = g
            continue
        dup = next((x["term"] for x in terms if names & {key(y) for y in [x["term"], *x.get("aliases", [])]}), None)
        if dup:
            warn.append(f"用語「{g['term']}」は「{dup}」と重なるため追加せず")
            continue
        terms.append(g)

    # 株価
    q = d["quotes"]
    by_id = {x["id"]: x for x in q["items"]}
    by_code = {x["code"]: x for x in q["items"] if x["group"] == "jp"}
    new = {}
    for k, v in t.get("prices", {}).items():
        if k in by_id:
            new[k] = v
        else:
            warn.append("一覧にない銘柄ID: " + k)
    if a.n225:
        for line in pathlib.Path(a.n225).read_text(encoding="utf-8").splitlines():
            f = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(f) != 4:
                continue
            if f[0] in by_code:
                new[by_code[f[0]]["id"]] = f[1:]
            else:
                warn.append("一覧にないコード(日経225の入れ替えの可能性): " + f[0])
    if a.prices:
        got, jp_day = load_prices(a.prices, q["items"], t["date"], warn)
        if jp_day:
            j = datetime.date.fromisoformat(jp_day)
            as_of = f"{j.month}/{j.day}({'月火水木金土日'[j.weekday()]})"
            if t.get("asOf") != as_of:  # 基準日が違う手入力の日本の値は混ぜない
                if "topix" in new:
                    warn.append(f"TOPIX: 基準日が {as_of} と違うため使わず")
                new = {k: v for k, v in new.items() if by_id[k]["group"] != "jp" and k not in ("n225", "topix")}
                t["asOf"] = as_of
        new.update(got)
    for x in q["items"]:
        v = [norm(y) for y in new.get(x["id"], ["", "", ""])]
        why = check(*v) if v[0] else "値なし"
        if why:
            v = [None, "", ""]
            warn.append(f"{x['name']}({x['code']}): {why}")
        x["price"], x["chg"], x["pct"] = v
    q["asOf"], q["updatedAt"] = t.get("asOf", ""), t["updatedAt"]

    days = add_history(q, t["date"], t.get("asOf", ""), warn)

    path.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if a.page:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        body = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
        html, n = re.subn(r'(<script id="news-data" type="application/json">).*?(</script>)',
                          lambda m: m[1] + "\n" + body + "\n" + m[2], html, count=1, flags=re.S)
        if n != 1:
            sys.exit("index.html に news-data がありません")
        pathlib.Path(a.page).write_text(html, encoding="utf-8")

    ok = sum(x["price"] is not None for x in q["items"])
    print(f"記事 {len(d['items'])} / スキル {len(skills)} / AIスキル {len(ai_skills)} / 用語 {len(terms)} / 株価 {ok}/{len(q['items'])} / 履歴 {days}日")
    for w in warn[:40]:
        print("注意:", w)
    if len(warn) > 40:
        print(f"注意: ほか {len(warn) - 40} 件")


main()
