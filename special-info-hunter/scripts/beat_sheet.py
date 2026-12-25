#!/usr/bin/env python3
"""beat_sheet.py — 原曲真实低频瞬态检测 → 卡点表（纯原曲 · 40–170 Hz）。

用法：
  python beat_sheet.py song.mp3 --start 0 --end 241.12
  python beat_sheet.py song.wav --min-r 1.5 --json > beats.json
  python beat_sheet.py song.mp3 --start 0 --end 75 --min-r 1.6

方法（纯标准库；mp3 / m4a 解码与带通需要 ffmpeg / ffprobe，wav 可直接读并做双二阶带通）：
  1) 取 40–170 Hz 低频带（ffmpeg: highpass=f=40,lowpass=f=170；wav 无 ffmpeg 时用 RBJ 双二阶）；
  2) 22ms 窗 / 10ms 步长的 RMS 能量包络；
  3) 相对前 0.45s 滑动基线：能量 > 0.55×中位数 且 > 1.38×基线 且为局部峰 → 候选瞬态；
  4) 相邻瞬态至少间隔 --min-gap（默认 0.45s）；相对基线比 r 越大越重：
     r ≥ 2.0 重拍（大数字 / 反转 / 金句）｜1.5–2.0 中（镜切点 / 次锤）｜< 1.5 轻（切点 / 过渡）。
不按 BPM 网格、不按等分秒数推算——卡点一律来自实测瞬态。
"""
import argparse
import array
import json
import math
import os
import shutil
import subprocess
import sys
import wave

LO_HZ, HI_HZ = 40.0, 170.0


def die(msg):
    sys.stderr.write("beat_sheet: " + msg + "\n")
    sys.exit(1)


def find_ffmpeg(explicit=None):
    for cand in (explicit, os.environ.get("FFMPEG"), "ffmpeg"):
        if not cand:
            continue
        if os.path.sep in cand or "/" in cand or "\\" in cand:
            if os.path.isfile(cand):
                return cand
        else:
            p = shutil.which(cand)
            if p:
                return p
    return None


def decode_ffmpeg(path, start, end, sr, ffmpeg):
    cmd = [ffmpeg, "-v", "error", "-ss", "%.3f" % start]
    if end is not None:
        cmd += ["-t", "%.3f" % max(0.0, end - start)]
    cmd += ["-i", path, "-vn", "-ac", "1", "-ar", str(sr),
            "-af", "highpass=f=%g,lowpass=f=%g" % (LO_HZ, HI_HZ),
            "-f", "s16le", "-"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        die("ffmpeg decode failed: " + p.stderr.decode("utf-8", "replace").strip()[:300])
    raw = p.stdout[: len(p.stdout) // 2 * 2]
    a = array.array("h")
    a.frombytes(raw)
    if sys.byteorder != "little":
        a.byteswap()
    return a, sr


def _biquad(samples, sr, kind, fc, q=0.7071):
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    if kind == "hp":
        b0, b1, b2 = (1 + cw) / 2.0, -(1 + cw), (1 + cw) / 2.0
    else:
        b0, b1, b2 = (1 - cw) / 2.0, 1 - cw, (1 - cw) / 2.0
    a0, a1, a2 = 1 + alpha, -2 * cw, 1 - alpha
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    out = array.array("h", bytes(2 * len(samples)))
    x1 = x2 = y1 = y2 = 0.0
    for i, x in enumerate(samples):
        y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1 = x1, x
        y2, y1 = y1, y
        v = int(y)
        out[i] = 32767 if v > 32767 else (-32768 if v < -32768 else v)
    return out


def decode_wav(path, start, end):
    try:
        with wave.open(path, "rb") as w:
            ch, sw, fr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if sw != 2:
                die("wav is not 16-bit; install ffmpeg or export a 16-bit wav")
            i0 = max(0, int(start * fr))
            i1 = n if end is None else min(n, int(end * fr))
            if i1 <= i0:
                die("empty audio range: start=%.2f end=%.2f duration=%.2fs" % (start, end or 0, n / fr))
            w.setpos(i0)
            raw = w.readframes(i1 - i0)
    except wave.Error as e:
        die("cannot read wav (%s); install ffmpeg for mp3 / m4a" % e)
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    if sys.byteorder != "little":
        a.byteswap()
    if ch > 1:
        mono = array.array("h", bytes(2 * (len(a) // ch)))
        for i in range(len(mono)):
            mono[i] = int(sum(a[i * ch + c] for c in range(ch)) / ch)
        a = mono
    a = _biquad(a, fr, "hp", LO_HZ)
    a = _biquad(a, fr, "lp", HI_HZ)
    return a, fr


def envelope(a, sr, win_ms, hop_ms):
    win = max(2, int(sr * win_ms / 1000.0))
    hop = max(1, int(sr * hop_ms / 1000.0))
    if len(a) <= win + hop:
        return [], win, hop
    env = []
    for i in range(0, len(a) - win, hop):
        s = 0
        for j in range(i, i + win, 2):
            v = a[j]
            s += v * v
        env.append(math.sqrt(s / (win / 2.0)) / 32768.0)
    return env, win, hop


def detect(env, sr, hop, start, base_sec, floor, ratio, min_gap, min_r):
    if not env:
        return [], 0.0, 0
    med = sorted(env)[len(env) // 2]
    base_n = max(1, int(round(base_sec * sr / hop)))
    hits = []
    last = -1e9
    for i in range(base_n, len(env) - 1):
        t = round(start + i * hop / sr, 2)
        if t - last < min_gap:
            continue
        b = sum(env[i - base_n:i]) / base_n
        if env[i] > med * floor and env[i] > b * ratio and env[i] > env[i - 1] and env[i] >= env[i + 1]:
            r = env[i] / (b + 1e-9)
            if r >= min_r:
                weight = "重拍" if r >= 2.0 else ("中" if r >= 1.5 else "轻")
                hint = {"重拍": "点名 / 大数字 / 反转 / 金句", "中": "镜切点 / 次一级数字", "轻": "切点 / 过渡"}[weight]
                hits.append({"t": t, "energy": round(env[i], 4), "r": round(r, 2), "weight": weight, "hint": hint})
                last = t
    return hits, med, len(env)


def main():
    ap = argparse.ArgumentParser(description="从原曲检测 40–170Hz 真实低频瞬态，输出卡点表（纯标准库；mp3 需 ffmpeg）")
    ap.add_argument("audio", help="原曲音频：wav / mp3 / m4a / flac ...")
    ap.add_argument("--start", type=float, default=0.0, help="成片裁取起点秒（默认 0）")
    ap.add_argument("--end", type=float, default=None, help="成片裁取终点秒（默认到文件末尾）")
    ap.add_argument("--sr", type=int, default=22050, help="ffmpeg 解码采样率（默认 22050）")
    ap.add_argument("--win-ms", type=float, default=22.0, help="能量包络窗长 ms（默认 22）")
    ap.add_argument("--hop-ms", type=float, default=10.0, help="能量包络步长 ms（默认 10）")
    ap.add_argument("--base-sec", type=float, default=0.45, help="滑动基线秒数（默认 0.45）")
    ap.add_argument("--floor", type=float, default=0.55, help="中位数下限系数（默认 0.55）")
    ap.add_argument("--ratio", type=float, default=1.38, help="相对基线的最小倍数（默认 1.38）")
    ap.add_argument("--min-gap", type=float, default=0.45, help="相邻瞬态最小间隔秒（默认 0.45）")
    ap.add_argument("--min-r", type=float, default=2.0, help="只输出 r ≥ 此值的瞬态（默认 2.0 重拍；想更密用 1.5；1.38 起全量）")
    ap.add_argument("--json", action="store_true", help="输出 JSON（meta + hits）")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg 可执行文件路径（默认 PATH / FFMPEG 环境变量）")
    args = ap.parse_args()

    if not os.path.isfile(args.audio):
        die("file not found: " + args.audio)
    if args.end is not None and args.end <= args.start:
        die("--end must be greater than --start")

    ff = find_ffmpeg(args.ffmpeg)
    ext = os.path.splitext(args.audio)[1].lower()
    if ff:
        a, sr = decode_ffmpeg(args.audio, args.start, args.end, args.sr, ff)
        src = "ffmpeg 解码 + 带通 %g–%g Hz" % (LO_HZ, HI_HZ)
    elif ext == ".wav":
        a, sr = decode_wav(args.audio, args.start, args.end)
        src = "wav 直读 + 双二阶带通 %g–%g Hz（未找到 ffmpeg）" % (LO_HZ, HI_HZ)
    else:
        die("ffmpeg not found: mp3 / m4a 需要 ffmpeg（装 ffmpeg 或先转成 16-bit wav）")

    env, win, hop = envelope(a, sr, args.win_ms, args.hop_ms)
    hits, med, nframes = detect(env, sr, hop, args.start, args.base_sec, args.floor, args.ratio, args.min_gap, args.min_r)
    end_actual = args.start + len(a) / float(sr)
    if not hits:
        die("no transient found in %.2f–%.2fs (try --min-r 1.38 or check that the track has a steady low-end beat)" % (args.start, end_actual))

    if args.json:
        json.dump({
            "file": os.path.abspath(args.audio),
            "start": round(args.start, 2),
            "end": round(end_actual, 2),
            "sample_rate": sr,
            "band_hz": [LO_HZ, HI_HZ],
            "window": {"win_ms": args.win_ms, "hop_ms": args.hop_ms, "base_sec": args.base_sec,
                       "floor": args.floor, "ratio": args.ratio, "min_gap": args.min_gap, "min_r": args.min_r},
            "median_energy": round(med, 4),
            "frames": nframes,
            "count": len(hits),
            "hits": [dict(index=i + 1, **h) for i, h in enumerate(hits)],
        }, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
        return

    heavy = sum(1 for h in hits if h["weight"] == "重拍")
    mid = sum(1 for h in hits if h["weight"] == "中")
    light = len(hits) - heavy - mid
    print("## 卡点表 · %s" % os.path.basename(args.audio))
    print()
    print("- 区间 %.2f–%.2fs（%.2fs）· 采样率 %d Hz · %s · 包络 %gms 窗 / %gms 步长 · 基线 %.2fs" % (
        args.start, end_actual, end_actual - args.start, sr, src, args.win_ms, args.hop_ms, args.base_sec))
    print("- 中位能量 %.4f · 包络帧 %d · 输出瞬态 %d 个（重拍 r≥2.0：%d｜中 1.5–2.0：%d｜轻 r<1.5：%d）" % (
        med, nframes, len(hits), heavy, mid, light))
    print("- 用法：镜切点挑「中 / 重拍」，大数字 / 反转 / 金句落「重拍」；相邻切点间隔 6–18s，点名落片头第一个重拍。")
    print()
    print("| # | 时刻 (s) | 低频能量 | 相对基线 r | 重量 | 建议落点 |")
    print("|---|---|---|---|---|---|")
    for i, h in enumerate(hits, 1):
        print("| %d | %.2f | %.4f | %.2f | %s | %s |" % (i, h["t"], h["energy"], h["r"], h["weight"], h["hint"]))


if __name__ == "__main__":
    main()
