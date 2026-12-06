"""Build local demo variants and compare three frame hashes with time alignment."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import cv2
import numpy as np
import pdqhash


def frames(path, perceptual_hash_image):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not capture.isOpened() or fps <= 0:
        raise ValueError(f"Cannot decode {path}")
    duration = capture.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    result = {"phash": [], "dhash": [], "pdq": []}
    previous = -1
    try:
        for ts in np.arange(0, duration, 0.25):
            index = round(ts * fps)
            if index == previous:
                continue
            previous = index
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                continue
            frame = cv2.resize(frame, (192, 192), interpolation=cv2.INTER_AREA)
            for name in ("phash", "dhash"):
                result[name].append(perceptual_hash_image(frame, algo=name, hash_size=16).hash.ravel())
            bits, quality = pdqhash.compute(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            result["pdq"].append(bits if quality >= 50 else np.full(256, 2, dtype=np.uint8))
    finally:
        capture.release()
    return duration, {key: np.array(value, dtype=np.uint8) for key, value in result.items()}


def align(probe, reference, max_distance):
    query_size, ref_size = len(probe), len(reference)
    if not query_size or not ref_size:
        return {"pairs": 0, "probe_pct": 0, "reference_pct": 0, "run_sec": 0}
    distances = np.empty((query_size, ref_size), dtype=np.int16)
    for row, item in enumerate(probe):
        distances[row] = np.count_nonzero(reference != item, axis=1)
        distances[row, reference[:, 0] == 2] = 257
        if item[0] == 2:
            distances[row] = 257
    best = (0, 0, 0)
    answer = {"pairs": 0, "probe_pct": 0, "reference_pct": 0, "run_sec": 0}
    for shift in range(1 - query_size, ref_size):
        diagonal = np.diagonal(distances, offset=shift)
        hits = diagonal <= max_distance
        indices = np.flatnonzero(hits)
        if not len(indices):
            continue
        boundaries = np.flatnonzero(np.diff(np.r_[False, hits, False]))
        lengths = boundaries[1::2] - boundaries[::2]
        run_index = int(lengths.argmax())
        longest = int(lengths[run_index])
        score = (len(indices), longest, -float(diagonal[hits].mean()))
        if score > best:
            best = score
            start = int(boundaries[2 * run_index])
            answer = {"pairs": len(indices), "probe_pct": round(100 * len(indices) / query_size, 1),
                      "reference_pct": round(100 * len(indices) / ref_size, 1),
                      "run_sec": longest / 4, "shift_sec": shift / 4,
                      "probe_start_sec": (start + max(0, -shift)) / 4,
                      "reference_start_sec": (start + max(0, shift)) / 4}
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--negative", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo))
    from app.hashing.perceptual import perceptual_hash_image
    from app.hashing.video_hasher import VideoHasher
    from app.similarity.matcher import compare_signatures

    folder = args.output
    folder.mkdir(parents=True, exist_ok=True)
    reference = folder / "original.mp4"
    shutil.copyfile(args.source, reference)
    variants = [
        ("exact", "کپی بدون تغییر", None),
        ("trim_end", "حذف یک ثانیه از انتها", "trim=start=0"),
        ("trim_start", "برش ۱٫۳۷ ثانیه از ابتدا", "trim=start=1.37,setpts=PTS-STARTPTS"),
        ("cover", "افزودن کاور در ابتدای ویدیو", "tpad=start_duration=1.25:color=0x163556"),
        ("cover_replaced", "جایگزینی ثانیهٔ اول با کاور", "drawbox=color=0x163556:t=fill:enable='lt(t,1)'"),
        ("dark", "کاهش روشنایی", "eq=brightness=-0.18"),
        ("contrast", "افزایش کنتراست", "eq=contrast=1.55"),
        ("combined", "برش ابتدا، کنتراست و کاور", "trim=start=1.37,setpts=PTS-STARTPTS,eq=contrast=1.55,tpad=start_duration=1.25:color=0x163556"),
        ("negative", "کنترل نامرتبط مصنوعی", None),
    ]
    hasher = VideoHasher()
    baseline = hasher.hash_file(reference)
    ref_duration, ref_hashes = frames(reference, perceptual_hash_image)
    sha = hashlib.sha256(reference.read_bytes()).digest()
    records = []
    limits = {"phash": 38, "dhash": 38, "pdq": 31}
    for name, label, vf in variants:
        target = folder / f"{name}.mp4"
        if vf is None:
            shutil.copyfile(args.negative if name == "negative" else reference, target)
        else:
            command = [args.ffmpeg, "-v", "error", "-y", "-i", str(reference), "-an", "-vf", vf,
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
            if name == "trim_end":
                command.extend(["-t", str(max(0.25, ref_duration - 1))])
            subprocess.run([*command, str(target)], check=True)
        duration, hashes = (ref_duration, ref_hashes) if name == "exact" else frames(target, perceptual_hash_image)
        evidence = {algo: align(hashes[algo], ref_hashes[algo], limit) for algo, limit in limits.items()}
        # An exploratory OR rule opens a candidate only. It never triggers enforcement.
        votes = [algo for algo, e in evidence.items() if e["probe_pct"] >= 75 and
                 e["reference_pct"] >= 60 and e["run_sec"] >= min(8, ref_duration * .5)]
        records.append({"name": name, "label": label, "duration": round(duration, 2),
                        "sha_exact": hashlib.sha256(target.read_bytes()).digest() == sha,
                        "baseline": round(100 * compare_signatures(hasher.hash_file(target), baseline).similarity, 2),
                        "evidence": evidence, "votes": votes})
        print(name, records[-1]["baseline"], votes, flush=True)
    result = json.dumps({"duration": round(ref_duration, 2), "rows": records}, ensure_ascii=False, indent=2)
    (folder / "results.json").write_text(result, encoding="utf-8")
    (folder / "results.js").write_text("const videoBenchmark = " + result + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()

