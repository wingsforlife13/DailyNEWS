#!/usr/bin/env python3
"""news.json の quotes.items にある全銘柄の直近の終値を Yahoo Finance から取り、prices.json に書く。

  python3 tools/fetch_prices.py

GitHub Actions(.github/workflows/prices.yml)が毎朝実行する。news.json は変更しない。
prices.json: {"generatedAt": "...", "items": {"銘柄id": {"date","price","chg","pct"}}, "missing": [...]}
date はその市場の現地の取引日。取引中の値は使わず、終わった日の終値だけを使う(為替は最新の値)。
取れない銘柄は missing に入れ、値を推測しない。
"""
import datetime, json, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = {"n225": ["^N225"], "topix": ["^TOPX", "^TPX", "998405.T"], "dji": ["^DJI"], "spx": ["^GSPC"],
         "ixic": ["^IXIC"], "sox": ["^SOX"], "usdjpy": ["JPY=X"]}
HOSTS = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]


def symbols(x):
    if x["group"] == "jp":
        return [x["code"] + ".T"]
    return INDEX.get(x["id"], [x["code"]])


def chart(sym):
    err = None
    for n in range(4):
        url = f"https://{HOSTS[n % 2]}/v8/finance/chart/{urllib.parse.quote(sym)}?range=1mo&interval=1d"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)["chart"]["result"][0]
        except Exception as e:
            err = e
            if getattr(e, "code", None) == 404:
                break
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"{sym}: {err}")


def latest(res, fx, now):
    meta = res["meta"]
    off = meta.get("gmtoffset", 0)
    end = meta["currentTradingPeriod"]["regular"]["end"]
    day = lambda ts: datetime.datetime.fromtimestamp(ts + off, datetime.timezone.utc).date().isoformat()
    bars = {}
    for ts, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if c is not None:
            bars[day(ts)] = c
    if not fx and now < end + 900:  # まだ終わっていない取引日の値は使わない
        bars.pop(day(end), None)
    days = sorted(bars)
    return days[-1], bars[days[-1]], bars[days[-2]]


def text(v, dec):
    return f"{v:,.{dec}f}"


def main():
    items = json.loads((ROOT / "news.json").read_text(encoding="utf-8"))["quotes"]["items"]
    now, out, missing = time.time(), {}, []
    for x in items:
        for sym in symbols(x):
            try:
                date, close, prev = latest(chart(sym), x["id"] == "usdjpy", now)
            except Exception as e:
                print("取得できず:", x["id"], e, file=sys.stderr)
                continue
            dec = 2
            if x["group"] == "jp":
                close, prev = round(close, 1), round(prev, 1)
                dec = 0 if close == int(close) and prev == int(prev) else 1
            else:
                close, prev = round(close, 2), round(prev, 2)
            chg = close - prev
            out[x["id"]] = {"date": date, "price": text(close, dec),
                            "chg": ("+" if chg >= 0 else "-") + text(abs(chg), dec),
                            "pct": f"{chg / prev * 100:+.2f}%"}
            break
        else:
            missing.append(x["id"])
        time.sleep(0.15)
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    print(f"取得 {len(out)}/{len(items)} 取得できず: {missing}")
    if len(out) < len(items) * 0.5:
        sys.exit("半分以上取れなかったため、prices.json は更新しない")
    (ROOT / "prices.json").write_text(json.dumps({"generatedAt": stamp, "items": out, "missing": missing},
                                                 ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


main()
