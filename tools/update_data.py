#!/usr/bin/env python3
"""news.json を今日の内容に更新し、Claudeアーティファクト用のHTMLも書き出す。

  python3 -I tools/update_data.py --today today.json [--n225 n225.txt] [--page page.html]

today.json: {"date","updatedAt","brief","items":[...],"skill":{...},"extraSkills":[...],
             "aiSkill":{...},"extraAiSkills":[...],
             "asOf":"12/18(金)","prices":{"id":["価格","前日比","前日比%"]}}
             (skill / extraSkills / aiSkill / extraAiSkills / prices は省略可)
n225.txt  : 1行に「コード|現値|前日比|騰落率」。日経225の全銘柄

quotes.items の銘柄・並び・名前と、過去の skills / aiSkills は変更しない。
今日の値がない銘柄、計算が合わない銘柄は「取得できず」(null)にする。
"""
import argparse, json, pathlib, re, sys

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True)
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
    for x in q["items"]:
        v = [norm(y) for y in new.get(x["id"], ["", "", ""])]
        why = check(*v) if v[0] else "値なし"
        if why:
            v = [None, "", ""]
            warn.append(f"{x['name']}({x['code']}): {why}")
        x["price"], x["chg"], x["pct"] = v
    q["asOf"], q["updatedAt"] = t.get("asOf", ""), t["updatedAt"]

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
    print(f"記事 {len(d['items'])} / スキル {len(skills)} / AIスキル {len(ai_skills)} / 株価 {ok}/{len(q['items'])}")
    for w in warn[:40]:
        print("注意:", w)
    if len(warn) > 40:
        print(f"注意: ほか {len(warn) - 40} 件")


main()
