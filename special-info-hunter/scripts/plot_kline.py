#!/usr/bin/env python3
"""按 daily_qfq.csv（前复权真实行情）画两张真实 K 线素材，供视频画面直接使用：
  1) kline_<code>_weekly.png  全历史周 K（区间够大时用对数坐标），标真实低点 / 高点 / 最新价
  2) kline_<code>_<year>.png  最近一年日 K，标真实高点 / 最新收盘 / 区间回撤（--mark 可加事件标注）
用法：
  python plot_kline.py --dir ./research_data/300308 --name "中际旭创（300308）" --code 300308 \
      --mark "2026-07-30:H 股上市（980 港元）\n同日公告大股东套现 31.6 亿"
  python plot_kline.py --dir ./research_data/002594 --name "比亚迪（002594）" --theme paper   # V10 暖纸底 #f3e3c0
依赖：pandas + matplotlib + 一个中文字体（Windows 微软雅黑 / macOS 苹方 / Linux Noto CJK）。
"""
import argparse
import sys
from pathlib import Path


def _pick_font(fm, candidates, fallbacks):
    for p in candidates:
        if Path(p).exists():
            return p
    for name in fallbacks:
        try:
            return fm.findfont(fm.FontProperties(family=name), fallback_to_default=False)
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser(description="用前复权日线 CSV 画真实 K 线素材（周 K + 最近一年日 K）")
    ap.add_argument("--dir", required=True, help="调研目录，内含 daily_qfq.csv（列：date,open,high,low,close）")
    ap.add_argument("--out", default=None, help="输出目录（默认 <dir>/video_special/assets）")
    ap.add_argument("--name", default=None, help="标题里的公司名 + 代码，如 中际旭创（300308）；默认用 --code")
    ap.add_argument("--code", default=None, help="文件名里的代码；默认取目录名")
    ap.add_argument("--mark", action="append", default=[], help="日 K 额外标注，格式 YYYY-MM-DD:文本（可多次，\\n 换行）")
    ap.add_argument("--theme", choices=["dark", "paper"], default="dark", help="配色：dark 深黑底（默认，V1–V9）/ paper 暖纸底 #f3e3c0（V10 暖黄纸界面）")
    args = ap.parse_args()

    try:
        import pandas as pd
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        from matplotlib import font_manager as fm
    except ImportError as e:
        sys.exit(f"缺少依赖：{e}（需要 pandas + matplotlib）")

    src = Path(args.dir) / "daily_qfq.csv"
    if not src.exists():
        sys.exit(f"找不到 {src}（先跑行情脚本拉前复权日线，或指定 --dir）")
    out = Path(args.out) if args.out else Path(args.dir) / "video_special" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    code = args.code or Path(args.dir).name
    title_name = args.name or code

    if sys.platform == "win32":
        f_reg = _pick_font(fm, ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"], ["Microsoft YaHei", "SimHei"])
        f_bold = _pick_font(fm, ["C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc"], ["Microsoft YaHei"])
    elif sys.platform == "darwin":
        f_reg = _pick_font(fm, ["/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc"], ["PingFang SC", "Heiti SC"])
        f_bold = f_reg
    else:
        f_reg = _pick_font(fm, ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"], ["Noto Sans CJK SC", "WenQuanYi Micro Hei"])
        f_bold = _pick_font(fm, ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"], ["Noto Sans CJK SC"]) or f_reg
    if not f_reg:
        print("警告：未找到中文字体，图中汉字可能显示为方块（Windows 装微软雅黑 / Linux 装 Noto CJK 即可）", file=sys.stderr)
    FONT = fm.FontProperties(fname=f_reg) if f_reg else None
    FONT_B = fm.FontProperties(fname=f_bold) if f_bold else FONT
    plt.rcParams["axes.unicode_minus"] = False

    df = pd.read_csv(src, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    df = df.dropna(subset=["date", "open", "high", "low", "close"])
    if len(df) < 5:
        sys.exit("daily_qfq.csv 行数太少，无法画 K 线")
    df["date"] = pd.to_datetime(df["date"])
    if args.theme == "paper":
        UP, DN, BG, FG, GRID, SUB = "#dc2626", "#15803d", "#f3e3c0", "#1f1a14", "#d9c69a", "#6b5b45"
        GOLD, HI_TXT, RED_TXT, RED_ARROW = "#b45309", "#b45309", "#b91c1c", "#b91c1c"
        BLUE_TXT, BLUE_ARROW = "#1d4ed8", "#1e40af"
    else:
        UP, DN, BG, FG, GRID, SUB = "#ef4444", "#22c55e", "#0d1117", "#e6edf3", "#30363d", "#9ca3af"
        GOLD, HI_TXT, RED_TXT, RED_ARROW = "#facc15", "#fde68a", "#fca5a5", "#f87171"
        BLUE_TXT, BLUE_ARROW = "#93c5fd", "#60a5fa"
    BB = dict(boxstyle="round,pad=0.28", facecolor=BG, edgecolor="none", alpha=0.82)

    def candles(ax, d, w=0.66):
        for i, r in enumerate(d.itertuples(index=False)):
            o, h, l, c = r.open, r.high, r.low, r.close
            col = UP if c >= o else DN
            ax.vlines(i, l, h, color=col, linewidth=0.7)
            body = abs(c - o) if c != o else max((h - l) * 0.02, 1e-9)
            ax.add_patch(Rectangle((i - w / 2, min(o, c)), w, body, facecolor=col, edgecolor=col, linewidth=0.5))

    def style(ax, title, subtitle):
        fig.patch.set_facecolor(BG)
        ax.set_facecolor(BG)
        ax.set_title(title, color=FG, fontproperties=FONT_B, fontsize=20, pad=44)
        ax.text(0.5, 1.012, subtitle, transform=ax.transAxes, ha="center", va="bottom", color=SUB, fontproperties=FONT, fontsize=12)
        ax.grid(True, which="major", color=GRID, linewidth=0.6, alpha=0.7)
        ax.tick_params(colors=SUB)
        for s in ax.spines.values():
            s.set_color(GRID)

    # ---------- 1) 全历史周 K ----------
    wk = (df.set_index("date")
            .resample("W-FRI")
            .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
            .dropna().reset_index())
    n = len(wk)
    use_log = wk["high"].max() / wk["low"].min() > 4
    fig, ax = plt.subplots(figsize=(16, 9), dpi=150)
    candles(ax, wk, w=0.6)
    if use_log:
        ax.set_yscale("log")
    ax.set_xlim(-1, n)
    # 周 K 的 index 是周五标签，标注日期一律回查日线里的真实交易日
    d_first, d_last = df.iloc[0], df.iloc[-1]
    d_lo = df.loc[df["low"].idxmin()]; d_hi = df.loc[df["high"].idxmax()]
    lo_i = int(wk["low"].idxmin()); hi_i = int(wk["high"].idxmax())
    w_lo, w_hi, w_last = wk.loc[lo_i], wk.loc[hi_i], wk.iloc[-1]
    ratio = d_hi.high / d_lo.low
    ratio_txt = f"（≈{ratio:.0f} 倍）" if d_hi.date > d_lo.date else ""
    lo_txt_y = w_lo.low * 3.4 if use_log else w_lo.low + (w_hi.high - w_lo.low) * 0.16
    ax.annotate(f"{d_lo.date:%Y-%m-%d}\n低 {d_lo.low:.2f}", xy=(lo_i, w_lo.low),
                xytext=(lo_i + max(int(n * 0.015), 4), lo_txt_y), color=FG, fontproperties=FONT, fontsize=13, bbox=BB,
                arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.6))
    hi_txt_y = w_hi.high * 0.52 if use_log else w_hi.high - (w_hi.high - w_lo.low) * 0.16
    ax.annotate(f"{d_hi.date:%Y-%m-%d}\n高 {d_hi.high:.2f}{ratio_txt}", xy=(hi_i, w_hi.high),
                xytext=(max(hi_i - int(n * 0.24), 0), hi_txt_y), color=HI_TXT, fontproperties=FONT_B, fontsize=15, bbox=BB,
                arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.8))
    ax.annotate(f"{d_last.date:%Y-%m-%d}\n{d_last.close:.2f}", xy=(n - 1, w_last.close),
                xytext=(max(n - int(n * 0.085), 0), w_last.close * 0.32 if use_log else w_last.close - (w_hi.high - w_lo.low) * 0.14),
                color=RED_TXT, fontproperties=FONT, fontsize=13, bbox=BB,
                arrowprops=dict(arrowstyle="->", color=RED_ARROW, lw=1.5))
    style(ax, f"{title_name} 前复权周 K · {d_first.date:%Y-%m-%d} → {d_last.date:%Y-%m-%d}",
          f"数据：daily_qfq.csv（前复权{'，对数坐标' if use_log else ''}）｜低 {d_lo.low:.2f}（{d_lo.date:%Y-%m-%d}）→ 高 {d_hi.high:.2f}（{d_hi.date:%Y-%m-%d}）{('≈ ' + format(ratio, '.0f') + ' 倍') if ratio_txt else ''}｜最新 {d_last.close:.2f}")
    step = max(1, n // 10)
    ax.set_xticks(range(0, n, step))
    ax.set_xticklabels([wk.loc[i, "date"].strftime("%Y-%m") for i in range(0, n, step)], fontproperties=FONT)
    ax.set_ylabel(f"价格（元，前复权{'，对数' if use_log else ''}）", color=SUB, fontproperties=FONT)
    fig.tight_layout()
    p1 = out / f"kline_{code}_weekly.png"
    fig.savefig(p1, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    wk_summary = f"weekly: {d_first.date:%Y-%m-%d} → {d_last.date:%Y-%m-%d}, low {d_lo.low:.2f} ({d_lo.date:%Y-%m-%d}), high {d_hi.high:.2f} ({d_hi.date:%Y-%m-%d}), {'ratio ' + format(ratio, '.1f') + 'x' if ratio_txt else 'no ratio (high before low)'}, last {d_last.close:.2f}"

    # ---------- 2) 最近一年日 K ----------
    year = int(df["date"].max().year)
    d = df[df["date"] >= pd.Timestamp(f"{year - 1}-12-31")].reset_index(drop=True)
    if len(d) < 20:
        d = df.reset_index(drop=True)
    m = len(d)
    fig, ax = plt.subplots(figsize=(16, 9), dpi=150)
    candles(ax, d, w=0.7)
    ax.set_xlim(-1, m)
    hi_i = int(d["high"].idxmax()); hi_r = d.loc[hi_i]
    lo_r = d.loc[int(d["low"].idxmin())]
    last_r = d.iloc[-1]
    pad_lo = lo_r.low * 0.76
    pad_hi = hi_r.high * 1.15
    ax.set_ylim(pad_lo, pad_hi)
    ax.annotate(f"{hi_r.date:%Y-%m-%d} 高 {hi_r.high:.2f}（区间最高）", xy=(hi_i, hi_r.high),
                xytext=(max(hi_i - int(m * 0.22), 0), hi_r.high * 1.04), color=HI_TXT, fontproperties=FONT_B, fontsize=14, bbox=BB,
                arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.8))
    dd = last_r.close / hi_r.high - 1
    last_head = f"{last_r.date:%Y-%m-%d} 收 {last_r.close:.2f}" + (f"\n自高点回撤 {dd:+.1%}" if dd < 0 else "")
    ax.annotate(last_head, xy=(m - 1, last_r.close),
                xytext=(max(m - int(m * 0.42), 0), pad_lo + (pad_hi - pad_lo) * 0.028), color=RED_TXT, fontproperties=FONT, fontsize=13, bbox=BB,
                arrowprops=dict(arrowstyle="->", color=RED_ARROW, lw=1.5))
    for k, spec in enumerate(args.mark):
        if ":" not in spec:
            print(f"跳过无效 --mark：{spec}（格式 YYYY-MM-DD:文本）", file=sys.stderr)
            continue
        ds, txt = spec.split(":", 1)
        txt = txt.replace("\\n", "\n")
        try:
            ts = pd.Timestamp(ds)
            i = int((d["date"] - ts).abs().idxmin())
        except Exception:
            print(f"跳过无效日期：{ds}", file=sys.stderr)
            continue
        y = d.loc[i, "high"]
        tx = min(i + max(int(m * 0.025), 3), m - 1) if k % 2 == 0 else max(i - int(m * 0.30), 0)
        ax.annotate(txt, xy=(i, y), xytext=(tx, pad_lo + (pad_hi - pad_lo) * (0.78 if k % 2 == 0 else 0.62)),
                    color=BLUE_TXT, fontproperties=FONT, fontsize=12, bbox=BB,
                    arrowprops=dict(arrowstyle="->", color=BLUE_ARROW, lw=1.4))
    style(ax, f"{title_name} {year} 年前复权日 K · 高 {hi_r.high:.2f} → 收 {last_r.close:.2f}",
          f"数据：daily_qfq.csv（前复权）｜{hi_r.date:%Y-%m-%d} 高点 {hi_r.high:.2f} → {last_r.date:%Y-%m-%d} 收盘 {last_r.close:.2f}｜较区间高点 {dd:+.2%}")
    step = max(1, m // 10)
    ax.set_xticks(range(0, m, step))
    ax.set_xticklabels([d.loc[i, "date"].strftime("%Y-%m-%d") for i in range(0, m, step)], fontproperties=FONT, fontsize=9)
    ax.set_ylabel("价格（元，前复权）", color=SUB, fontproperties=FONT)
    fig.tight_layout()
    p2 = out / f"kline_{code}_{year}.png"
    fig.savefig(p2, facecolor=BG, bbox_inches="tight")
    plt.close(fig)

    print(f"saved: {p1}")
    print(f"saved: {p2}")
    print(wk_summary)
    print(f"daily: {d.iloc[0].date:%Y-%m-%d} → {last_r.date:%Y-%m-%d}, high {hi_r.high:.2f} ({hi_r.date:%Y-%m-%d}), last {last_r.close:.2f}, drawdown {dd:+.2%}")


if __name__ == "__main__":
    main()
