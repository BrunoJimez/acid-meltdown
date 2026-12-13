import os
import subprocess
import sys

ROOT = r"C:\Users\Hugo\AppData\Local\Temp\asciifilm\film"
RENDERS = os.path.join(ROOT, "renders")
CHAPTERS = ["00_boot", "01_cancelled", "02_meltdown", "03_hauntology", "04_ontology",
            "05_accelerate", "06_acid", "07_outside", "08_coda"]

listed = []
for ch in CHAPTERS:
    p = os.path.join(RENDERS, f"chap_{ch}.mp4")
    if not os.path.exists(p):
        sys.exit(f"missing: {p}")
    listed.append(p)

txt = os.path.join(RENDERS, "concat_list.txt")
with open(txt, "w", encoding="utf-8") as f:
    for p in listed:
        f.write("file '" + p.replace("\\", "/") + "'\n")

joined = os.path.join(RENDERS, "acid_meltdown_v4_join.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", txt,
                "-c", "copy", joined], check=True)

final = os.path.join(RENDERS, "acid_meltdown_v4.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", joined,
                "-i", os.path.join(ROOT, "assets", "music.m4a"),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "copy", "-shortest", final], check=True)

dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", final], capture_output=True, text=True).stdout.strip()
size = os.path.getsize(final)
print(f"final: {final}  {size/1048576:.1f} MB  {float(dur)/60:.2f} min")
