#!/usr/bin/env python3
"""mine_stats.py — 从 company-market-research 产出的 daily_qfq.csv 挖「反差数字」候选。

只依赖 Python 标准库（python 3.8+）。默认输出 Markdown 到 stdout，--json 可另存结构化结果。
数据口径：前复权（qfq）。所有数字都是「候选」，写进卡片前请对照 summary.md / 公告，并写明口径与算法。
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime

LEVELS = [1, 5, 10, 20, 50, 100, 200, 500, 1000, 1500, 2000]


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_rows(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            ds = (r.get("date") or "").strip()[:10]
            c = fnum(r.get("close"))
            if not ds or c is None or c <= 0:
                continue
            rows.append({
                "date": datetime.strptime(ds, "%Y-%m-%d").date(),
                "open": fnum(r.get("open")),
                "high": fnum(r.get("high")) or c,
                "low": fnum(r.get("low")) or c,
                "close": c,
                "volume": fnum(r.get("volume")),
                "amount": fnum(r.get("amount")),
                "osh": fnum(r.get("outstanding_share")),
            })
    rows.sort(key=lambda x: x["date"])
    return rows


def pct(a, b):
    return (a / b - 1.0) * 100.0


def iso(d):
    return d.isoformat() if d else None


def compute(rows, lot=100):
    out = {"rows": len(rows), "lot": lot}
    first, last = rows[0], rows[-1]
    n = len(rows)
    out.update({
        "start": iso(first["date"]), "end": iso(last["date"]),
        "first_close": first["close"], "last_close": last["close"],
        "since_start_multiple": last["close"] / first["close"],
        "since_start_pct": pct(last["close"], first["close"]),
    })

    # 极值（盘中 high/low 与收盘）
    hi = max(rows, key=lambda r: r["high"])
    lo = min(rows, key=lambda r: r["low"])
    hi_c = max(rows, key=lambda r: r["close"])
    out.update({
        "high": hi["high"], "high_date": iso(hi["date"]),
        "low": lo["low"], "low_date": iso(lo["date"]),
        "high_close": hi_c["close"], "high_close_date": iso(hi_c["date"]),
        "high_low_multiple": hi["high"] / lo["low"] if lo["low"] else None,
    })

    # 有序最大涨幅：某日 low → 之后某日 high
    best = None
    min_low, min_low_date = None, None
    for r in rows:
        if min_low is None or r["low"] < min_low:
            min_low, min_low_date = r["low"], r["date"]
        ratio = r["high"] / min_low
        if best is None or ratio > best["ratio"]:
            best = {"ratio": ratio, "from": iso(min_low_date), "from_low": min_low,
                    "to": iso(r["date"]), "to_high": r["high"]}
    out["ordered_max_gain"] = best

    # 最大回撤：收盘口径（close 对 close）& 盘中口径（high 峰值 → 之后 low）
    def max_drawdown_close():
        peak, peak_date = None, None
        dd, pk_d, tr_d, tr_v, pk_v = 0.0, None, None, None, None
        for r in rows:
            v = r["close"]
            if peak is None or v > peak:
                peak, peak_date = v, r["date"]
            cur = v / peak - 1.0
            if cur < dd:
                dd, pk_d, tr_d, tr_v, pk_v = cur, peak_date, r["date"], v, peak
        return {"pct": dd * 100.0, "peak": pk_v, "peak_date": iso(pk_d),
                "trough": tr_v, "trough_date": iso(tr_d)}

    def max_drawdown_intraday():
        peak, peak_date = None, None
        dd, pk_d, tr_d, tr_v, pk_v = 0.0, None, None, None, None
        for r in rows:
            if peak is None or r["high"] > peak:
                peak, peak_date = r["high"], r["date"]
            cur = r["low"] / peak - 1.0
            if cur < dd:
                dd, pk_d, tr_d, tr_v, pk_v = cur, peak_date, r["date"], r["low"], peak
        return {"pct": dd * 100.0, "peak": pk_v, "peak_date": iso(pk_d),
                "trough": tr_v, "trough_date": iso(tr_d)}
    out["max_drawdown_close"] = max_drawdown_close()
    out["max_drawdown_intraday"] = max_drawdown_intraday()

    # 高点（盘中）到最新
    hi_idx = rows.index(hi)
    out["from_high_to_last_pct"] = pct(last["close"], hi["high"])
    out["from_high_close_to_last_pct"] = pct(last["close"], hi_c["close"])
    out["since_high_trading_days"] = (n - 1) - hi_idx
    out["since_high_calendar_days"] = (last["date"] - hi["date"]).days

    # 52 周（最近 252 个交易日）
    w = rows[-252:]
    w_hi = max(w, key=lambda r: r["high"])
    w_lo = min(w, key=lambda r: r["low"])
    out.update({"high_52w": w_hi["high"], "high_52w_date": iso(w_hi["date"]),
                "low_52w": w_lo["low"], "low_52w_date": iso(w_lo["date"])})

    # 年初至今 & 年度收益
    prev = [r for r in rows if r["date"].year < last["date"].year]
    ytd = None
    if prev:
        ytd = {"base_date": iso(prev[-1]["date"]), "base_close": prev[-1]["close"],
               "pct": pct(last["close"], prev[-1]["close"])}
    out["ytd"] = ytd

    year_end = {}
    for r in rows:
        year_end[r["date"].year] = r
    years = sorted(year_end)
    yreturns = []
    for i, y in enumerate(years):
        end_r = year_end[y]
        if i == 0:
            yreturns.append({"year": y, "pct": pct(end_r["close"], first["close"]), "note": "自首日收盘"})
        else:
            prev_r = year_end[years[i - 1]]
            yreturns.append({"year": y, "pct": pct(end_r["close"], prev_r["close"]), "note": ""})
    out["year_returns"] = yreturns
    full = [x for x in yreturns if not x["note"]]
    if full:
        out["best_year"] = max(full, key=lambda x: x["pct"])
        out["worst_year"] = min(full, key=lambda x: x["pct"])

    # 单日涨跌（收盘对收盘）
    moves = []
    for i in range(1, n):
        moves.append((rows[i]["close"] / rows[i - 1]["close"] - 1.0, rows[i]["date"]))
    up = max(moves, key=lambda x: x[0])
    dn = min(moves, key=lambda x: x[0])
    out["best_day"] = {"pct": up[0] * 100.0, "date": iso(up[1])}
    out["worst_day"] = {"pct": dn[0] * 100.0, "date": iso(dn[1])}

    # 单日成交额最大
    amt_rows = [r for r in rows if r["amount"]]
    if amt_rows:
        am = max(amt_rows, key=lambda r: r["amount"])
        out["max_amount"] = {"yi": am["amount"] / 1e8, "date": iso(am["date"])}

    # 市值（收盘 × 流通股本）与「一手」
    osh_rows = [r for r in rows if r["osh"] and r["osh"] > 0]
    if osh_rows:
        last_osh = osh_rows[-1]["osh"]
        out["shares_yi"] = last_osh / 1e8
        out["market_cap_yi"] = last["close"] * last_osh / 1e8
        pk = max((r for r in osh_rows), key=lambda r: r["close"] * r["osh"])
        out["market_cap_peak_close_yi"] = pk["close"] * pk["osh"] / 1e8
        out["market_cap_peak_close_date"] = iso(pk["date"])
        pk2 = max((r for r in osh_rows), key=lambda r: r["high"] * r["osh"])
        out["market_cap_peak_intraday_yi"] = pk2["high"] * pk2["osh"] / 1e8
        out["market_cap_peak_intraday_date"] = iso(pk2["date"])
        out["market_cap_from_peak_pct"] = pct(out["market_cap_yi"], out["market_cap_peak_close_yi"])
        out["market_cap_evaporated_yi"] = out["market_cap_peak_close_yi"] - out["market_cap_yi"]
    out["lot_cost"] = last["close"] * lot
    out["lot_cost_peak_close"] = hi_c["close"] * lot
    out["lot_cost_peak_close_date"] = iso(hi_c["date"])

    # 首次收盘站上整数关口
    thr = []
    for lv in LEVELS:
        for r in rows:
            if r["close"] >= lv:
                thr.append({"level": lv, "date": iso(r["date"]),
                            "years_from_start": round((r["date"] - first["date"]).days / 365.25, 1)})
                break
    out["thresholds"] = thr
    return out


def fmt(x, nd=2):
    if x is None:
        return "-"
    return f"{x:,.{nd}f}"


def render(d, name="", code=""):
    head = " ".join(s for s in [(name or "").strip(), (code or "").strip()] if s)
    L = []
    L.append(f"== {head or '标的'} · 反差数字候选（前复权，数据截至 {d['end']}）==")
    L.append(f"样本：{d['rows']} 个交易日（{d['start']} ~ {d['end']}）｜最新收盘 {fmt(d['last_close'])}")
    L.append("")
    L.append(f"[累计] 首日收盘 {fmt(d['first_close'])} → 最新 {fmt(d['last_close'])}："
             f"+{fmt(d['since_start_pct'])}%（约 {fmt(d['since_start_multiple'], 1)} 倍）")
    og = d["ordered_max_gain"]
    L.append(f"[极值] 盘中最高 {fmt(d['high'])}（{d['high_date']}）｜盘中最低 {fmt(d['low'])}（{d['low_date']}）"
             f"｜最低→之后最高约 {fmt(og['ratio'], 1)} 倍（{og['from']} → {og['to']}）")
    mc = d["max_drawdown_close"]
    mi = d["max_drawdown_intraday"]
    L.append(f"[回撤] 收盘最大回撤 -{fmt(abs(mc['pct']))}%（{fmt(mc['peak'])} {mc['peak_date']} → {fmt(mc['trough'])} {mc['trough_date']}）"
             f"｜盘中最大回撤 -{fmt(abs(mi['pct']))}%（{fmt(mi['peak'])} → {fmt(mi['trough'])}）"
             f"｜盘中高点至今 {fmt(d['from_high_to_last_pct'])}%（{d['since_high_trading_days']} 个交易日 / {d['since_high_calendar_days']} 天）")
    L.append(f"[52周] 低 {fmt(d['low_52w'])}（{d['low_52w_date']}）~ 高 {fmt(d['high_52w'])}（{d['high_52w_date']}）")
    if d.get("ytd"):
        y = d["ytd"]
        L.append(f"[年内] 年初至最新 {fmt(y['pct'])}%（基期 {y['base_date']} 收盘 {fmt(y['base_close'])}）")
    yr = "｜".join(f"{x['year']} {'+' if x['pct'] >= 0 else ''}{fmt(x['pct'])}%" + (f"（{x['note']}）" if x['note'] else "")
                  for x in d["year_returns"][-8:])
    extra = ""
    if d.get("best_year"):
        extra = f"｜最佳 {d['best_year']['year']} +{fmt(d['best_year']['pct'])}%｜最差 {d['worst_year']['year']} {fmt(d['worst_year']['pct'])}%"
    L.append(f"[年度] {yr}{extra}")
    L.append(f"[单日] 最大单日涨幅 +{fmt(d['best_day']['pct'])}%（{d['best_day']['date']}）"
             f"｜最大单日跌幅 {fmt(d['worst_day']['pct'])}%（{d['worst_day']['date']}）")
    if d.get("max_amount"):
        L.append(f"[成交] 单日成交额最大 {fmt(d['max_amount']['yi'], 1)} 亿元（{d['max_amount']['date']}）")
    if d.get("market_cap_yi") is not None:
        L.append(f"[市值] 最新 {fmt(d['market_cap_yi'], 1)} 亿元（收盘 × 股本 {fmt(d['shares_yi'])} 亿股）"
                 f"｜收盘峰值 {fmt(d['market_cap_peak_close_yi'], 1)} 亿元（{d['market_cap_peak_close_date']}）"
                 f"｜峰值→最新蒸发 {fmt(d['market_cap_evaporated_yi'], 1)} 亿元（{fmt(d['market_cap_from_peak_pct'])}%）")
    L.append(f"[一手] 最新一手（{d['lot']} 股）{fmt(d['lot_cost'], 0)} 元｜按收盘价最贵一手 {fmt(d['lot_cost_peak_close'], 0)} 元（{d['lot_cost_peak_close_date']}）")
    if d.get("thresholds"):
        t = "；".join(f"{x['level']} 元 {x['date']}（上市后 {x['years_from_start']} 年）" for x in d["thresholds"])
        L.append(f"[整数关口·首次收盘站上] {t}")
    L.append("")
    L.append("注：以上均为候选素材；口径=前复权、未标注的为收盘价口径。市值按 Sina 流通股本（A 股口径）计算，"
             "若有 H 股 / 限售股请以 summary.md 口径提示为准。写进卡片前对照 summary.md / 公告，并注明口径与算法。")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="从 daily_qfq.csv 挖「反差数字」候选")
    ap.add_argument("--dir", default=".", help="调研目录（含 daily_qfq.csv 与 summary.json）")
    ap.add_argument("--file", default="", help="直接指定 daily_qfq.csv 路径")
    ap.add_argument("--lot", type=int, default=100, help="一手股数：A 股 100，美股 1（默认 100）")
    ap.add_argument("--name", default="", help="标的名称（覆盖自动识别）")
    ap.add_argument("--code", default="", help="标的代码（覆盖自动识别）")
    ap.add_argument("--json", dest="json_out", default="", help="另存结构化 JSON 的路径")
    args = ap.parse_args()

    path = args.file or os.path.join(args.dir, "daily_qfq.csv")
    if not os.path.isfile(path):
        print(f"ERR 找不到 {path}（先跑 company-market-research 的 fetch_market.py）", file=sys.stderr)
        return 2

    name, code = args.name, args.code
    sj = os.path.join(args.dir, "summary.json")
    if (not name or not code) and os.path.isfile(sj):
        try:
            meta = json.load(open(sj, encoding="utf-8")).get("target", {})
            name = name or meta.get("name", "")
            code = code or meta.get("code", "")
        except Exception:
            pass

    rows = load_rows(path)
    if len(rows) < 2:
        print("ERR daily_qfq.csv 行数太少，无法计算", file=sys.stderr)
        return 2

    d = compute(rows, lot=args.lot)
    d["name"], d["code"] = name, code
    print(render(d, name, code))
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        json.dump(d, open(args.json_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"saved -> {args.json_out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
