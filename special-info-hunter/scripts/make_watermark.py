#!/usr/bin/env python3
"""生成占位字标水印 SVG（非官方 Logo）：六边形光束 + 公司名 + 副标。
压在视频画面 / 封面 / 标题上，放在公司名字前面或右上角常驻；建议整体 opacity 0.55–0.8。
用法：
  python make_watermark.py --name 中际旭创 --sub "InnoLight · 300308" \
      --out ./research_data/300308/video_special/assets/logo_watermark.svg
只有标准库依赖。
"""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

TPL = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 160" width="640" height="160" role="img" aria-label="{name} {sub} 水印字标">
  <!-- 占位字标水印（非官方 Logo）：压在视频画面 / 封面 / 标题上，放在公司名字前面或右上角常驻；建议整体 opacity 0.55–0.8 -->
  <defs>
    <linearGradient id="sih-light" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#22d3ee"/>
      <stop offset="0.55" stop-color="#60a5fa"/>
      <stop offset="1" stop-color="#fbbf24"/>
    </linearGradient>
  </defs>

  <!-- 六边形光框 + 旭日射线 -->
  <g fill="none" stroke="url(#sih-light)" stroke-linejoin="round" stroke-linecap="round">
    <polygon points="130,80 105,123.3 55,123.3 30,80 55,36.7 105,36.7" stroke-width="5"/>
    <circle cx="80" cy="80" r="10" fill="url(#sih-light)" stroke="none"/>
    <g stroke-width="4">
      <line x1="101" y1="80" x2="113" y2="80"/>
      <line x1="90.5" y1="61.8" x2="96.5" y2="51.4"/>
      <line x1="69.5" y1="61.8" x2="63.5" y2="51.4"/>
      <line x1="59" y1="80" x2="47" y2="80"/>
      <line x1="69.5" y1="98.2" x2="63.5" y2="108.6"/>
      <line x1="90.5" y1="98.2" x2="96.5" y2="108.6"/>
    </g>
  </g>

  <!-- 字标 -->
  <text x="150" y="{name_y}" font-family="'Microsoft YaHei','PingFang SC','Noto Sans SC','Heiti SC',sans-serif" font-size="{name_size}" font-weight="700" fill="#ffffff" letter-spacing="4">{name}</text>
  <text x="153" y="124" font-family="'Segoe UI','Helvetica Neue',Arial,sans-serif" font-size="22" font-weight="600" fill="#94a3b8" letter-spacing="4">{sub}</text>
</svg>
"""


def main():
    ap = argparse.ArgumentParser(description="生成占位字标水印 SVG（非官方 Logo）")
    ap.add_argument("--name", required=True, help="公司 / 题材名，如 中际旭创")
    ap.add_argument("--sub", default="", help="副标，如 InnoLight · 300308")
    ap.add_argument("--out", required=True, help="输出 SVG 路径（如 <调研目录>/video_special/assets/logo_watermark.svg）")
    args = ap.parse_args()

    n = len(args.name)
    size = 60 if n <= 4 else (48 if n <= 6 else 40)
    name_y = 88 if size == 60 else (84 if size == 48 else 80)
    svg = TPL.format(name=escape(args.name), sub=escape(args.sub), name_size=size, name_y=name_y)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    print(f"saved: {out}（占位字标、非官方 Logo；建议 opacity 0.55–0.8）")


if __name__ == "__main__":
    main()
