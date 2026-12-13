import subprocess, os
from PIL import Image

src = r"\\192.168.0.105\d\ascii\instagram"
out = r"C:\Users\Hugo\AppData\Local\Temp\asciifilm\ref\insta"
os.makedirs(out, exist_ok=True)
files = sorted(f for f in os.listdir(src) if f.endswith(".mp4"))
for f in files:
    p = os.path.join(src, f)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
    frames = []
    for k, frac in enumerate((0.12, 0.38, 0.64, 0.9)):
        t = dur * frac
        fp = os.path.join(out, f"{f[:18]}_{k}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", p, "-frames:v", "1", "-y", fp], check=True)
        frames.append(Image.open(fp).convert("RGB"))
    w, h = 180, 320
    sheet = Image.new("RGB", (w * 4, h), (0, 0, 0))
    for k, im in enumerate(frames):
        sheet.paste(im.resize((w, h), Image.LANCZOS), (w * k, 0))
    sheet.save(os.path.join(out, f"{f[:18]}_strip.png"))
print("done", len(files))
