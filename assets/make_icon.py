from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

out = Path("assets/workshop.ico")
out.parent.mkdir(exist_ok=True)
base = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(base)
d.rounded_rectangle([8, 8, 248, 248], radius=48, fill=(43, 93, 140, 255))
font = None
for cand in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
    try:
        font = ImageFont.truetype(cand, 150)
        break
    except OSError:
        continue
text = "W"
if font:
    bbox = d.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((256 - w) / 2 - bbox[0], (256 - h) / 2 - bbox[1] - 10), text,
           font=font, fill=(250, 250, 250, 255))
d.rectangle([70, 198, 186, 214], fill=(250, 250, 250, 255))
base.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
print("wrote", out, out.stat().st_size)
