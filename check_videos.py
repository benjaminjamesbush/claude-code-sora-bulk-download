#!/usr/bin/env python3
"""
Validate every Sora draft mp4 in this directory.

Checks per file:
  - ffprobe parses ok
  - has a video stream (h264/hevc/av1)
  - has an audio stream with duration > 0
  - duration >= 3.5s
  - short-side resolution >= 600px (catches preview-quality)
  - video bitrate >= 800 kbps (also catches preview-quality)
  - file size >= 3 MB
  - ffmpeg full decode exits 0 (catches truncation/mid-file corruption)

Coverage check:
  - Every gen_id in draft_ids.txt must be present in at least one file.

Outputs:
  - Console summary (OK / FAIL counts, missing IDs, failure table)
  - check_results.csv with all per-file metadata
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent
DIR = _root / "drafts" if (_root / "drafts").exists() else _root
DRAFT_IDS_FILE = _root / "draft_ids.txt"
CSV_OUT = DIR / "check_results.csv"

MIN_DURATION_S = 3.5
MIN_SHORT_SIDE = 600
MIN_VIDEO_BITRATE_KBPS = 800
MIN_FILE_SIZE_MB = 3.0
ALLOWED_VIDEO_CODECS = {"h264", "hevc", "av1"}

GEN_ID_RE = re.compile(r"(?:01k[a-z0-9]+|s_[0-9a-f]{32,})")

# Reasons that demote status to WARN (file is real but sub-threshold) instead of FAIL
WARN_PREFIXES = ("size ", "short side ", "bitrate ", "duration ")


def ffprobe(path: Path) -> dict | None:
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if out.returncode != 0:
            return None
        return json.loads(out.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def ffmpeg_full_decode(path: Path) -> str | None:
    """Returns None on success, or an error description on failure."""
    try:
        out = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"],
            capture_output=True, text=True, timeout=120,
        )
        if out.returncode != 0:
            return f"ffmpeg exit {out.returncode}: {out.stderr.strip()[:200]}"
        if out.stderr.strip():
            return f"decode warnings: {out.stderr.strip()[:200]}"
        return None
    except subprocess.TimeoutExpired:
        return "ffmpeg decode timeout"


def check_file(path: Path) -> dict:
    result = {
        "filename": path.name,
        "gen_id": "",
        "status": "FAIL",
        "fail_reasons": [],
        "duration_s": "",
        "width": "",
        "height": "",
        "video_bitrate_kbps": "",
        "size_mb": "",
        "video_codec": "",
        "audio_codec": "",
        "has_audio": "",
    }
    m = GEN_ID_RE.search(path.name)
    if m:
        result["gen_id"] = m.group(0)
    else:
        result["fail_reasons"].append("no gen_id in filename")

    size_mb = path.stat().st_size / (1024 * 1024)
    result["size_mb"] = f"{size_mb:.2f}"
    if size_mb < MIN_FILE_SIZE_MB:
        result["fail_reasons"].append(f"size {size_mb:.2f}MB < {MIN_FILE_SIZE_MB}MB")

    probe = ffprobe(path)
    if probe is None:
        result["fail_reasons"].append("ffprobe failed")
        return result

    fmt = probe.get("format", {})
    streams = probe.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]

    if not video_streams:
        result["fail_reasons"].append("no video stream")
    else:
        v = video_streams[0]
        result["video_codec"] = v.get("codec_name", "")
        result["width"] = v.get("width", "")
        result["height"] = v.get("height", "")
        if v.get("codec_name") not in ALLOWED_VIDEO_CODECS:
            result["fail_reasons"].append(f"video codec {v.get('codec_name')!r} not in {ALLOWED_VIDEO_CODECS}")
        w, h = v.get("width") or 0, v.get("height") or 0
        if w == 0 or h == 0:
            result["fail_reasons"].append("video dimensions 0")
        else:
            short_side = min(w, h)
            if short_side < MIN_SHORT_SIDE:
                result["fail_reasons"].append(f"short side {short_side} < {MIN_SHORT_SIDE}")
        # bitrate: prefer stream bit_rate, fall back to format bit_rate
        br = v.get("bit_rate") or fmt.get("bit_rate")
        if br:
            kbps = int(br) // 1000
            result["video_bitrate_kbps"] = kbps
            if kbps < MIN_VIDEO_BITRATE_KBPS:
                result["fail_reasons"].append(f"bitrate {kbps}kbps < {MIN_VIDEO_BITRATE_KBPS}kbps")

    result["has_audio"] = "yes" if audio_streams else "no"
    if not audio_streams:
        result["fail_reasons"].append("no audio stream")
    else:
        a = audio_streams[0]
        result["audio_codec"] = a.get("codec_name", "")
        a_dur = float(a.get("duration") or fmt.get("duration") or 0)
        if a_dur <= 0:
            result["fail_reasons"].append("audio duration 0")

    dur = float(fmt.get("duration") or 0)
    result["duration_s"] = f"{dur:.2f}"
    if dur < MIN_DURATION_S:
        result["fail_reasons"].append(f"duration {dur:.2f}s < {MIN_DURATION_S}s")

    # Full decode pass — catches mid-file corruption ffprobe misses
    decode_err = ffmpeg_full_decode(path)
    if decode_err:
        result["fail_reasons"].append(decode_err)

    if not result["fail_reasons"]:
        result["status"] = "OK"
    elif all(any(r.startswith(p) for p in WARN_PREFIXES) for r in result["fail_reasons"]):
        result["status"] = "WARN"
    return result


def main():
    files = sorted(DIR.glob("*.mp4"))
    if not files:
        print("no mp4 files found", file=sys.stderr)
        sys.exit(1)

    expected_ids = set()
    if DRAFT_IDS_FILE.exists():
        for line in DRAFT_IDS_FILE.read_text().splitlines():
            line = line.strip()
            if line.startswith("gen_"):
                line = line[4:]
            if line:
                expected_ids.add(line)

    print(f"checking {len(files)} files...")
    rows = []
    for i, f in enumerate(files, 1):
        print(f"  [{i}/{len(files)}] {f.name}", flush=True)
        r = check_file(f)
        r["fail_reasons"] = "; ".join(r["fail_reasons"])
        rows.append(r)

    # Write CSV
    fields = [
        "filename", "gen_id", "status", "fail_reasons",
        "duration_s", "width", "height", "video_bitrate_kbps",
        "size_mb", "video_codec", "audio_codec", "has_audio",
    ]
    with CSV_OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    # Summary
    ok = [r for r in rows if r["status"] == "OK"]
    warn = [r for r in rows if r["status"] == "WARN"]
    fail = [r for r in rows if r["status"] == "FAIL"]
    print()
    print(f"OK:   {len(ok)}")
    print(f"WARN: {len(warn)}")
    print(f"FAIL: {len(fail)}")

    if warn:
        print("\nWarnings (real files, sub-threshold):")
        for r in warn:
            print(f"  {r['filename']}")
            print(f"    -> {r['fail_reasons']}")

    if fail:
        print("\nFailures:")
        for r in fail:
            print(f"  {r['filename']}")
            print(f"    -> {r['fail_reasons']}")

    # Coverage check
    if expected_ids:
        present_ids = {r["gen_id"] for r in rows if r["gen_id"]}
        missing = expected_ids - present_ids
        extra = present_ids - expected_ids
        print(f"\nCoverage: {len(present_ids & expected_ids)}/{len(expected_ids)} expected IDs present")
        if missing:
            print(f"  MISSING ({len(missing)}):")
            for i in sorted(missing):
                print(f"    {i}")
        if extra:
            print(f"  EXTRA ({len(extra)}):")
            for i in sorted(extra):
                print(f"    {i}")

    print(f"\nCSV written: {CSV_OUT}")
    sys.exit(0 if not fail and not (expected_ids and (expected_ids - {r['gen_id'] for r in rows if r['gen_id']})) else 2)


if __name__ == "__main__":
    main()
