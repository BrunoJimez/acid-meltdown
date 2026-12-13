import subprocess

import numpy as np

chapters = [("boot", 40), ("cancelled", 140), ("meltdown", 265), ("hauntology", 390),
            ("ontology", 505), ("accelerate", 615), ("acid", 730), ("outside", 825), ("coda", 880)]


def stats(path, ss, t=6):
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(t), "-i", path,
                        "-vf", "scale=480:270", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True)
    d = np.frombuffer(p.stdout, dtype=np.uint8)
    n = 480 * 270
    fr = d[: len(d) // n * n].reshape(-1, n).astype(np.int16)
    diffs = np.abs(np.diff(fr, axis=0)).mean(axis=1)
    return round(float(fr.mean()), 2), round(float(diffs.mean()), 3), round(float((diffs > 0.05).mean() * 100), 1)


print("cap          v3 antigo (mean/mov)      v4 novo (mean/mov)")
for name, ss in chapters:
    a = stats(r"renders\acid_meltdown_v3.mp4", ss)
    b = stats(r"renders\acid_meltdown_v4.mp4", ss)
    print(f"{name:12s}  {a[0]:6.2f} / {a[2]:5.1f}%          {b[0]:6.2f} / {b[2]:5.1f}%")
