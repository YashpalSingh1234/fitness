from pathlib import Path
from math import pi, sin
import struct
import wave

from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
assets = root / 'assets'
assets.mkdir(exist_ok=True)
dark, orange, white = '#0F1117', '#FF6B35', '#FFFFFF'


def logo(canvas, x, y, size):
    draw = ImageDraw.Draw(canvas)
    bounds = (x, y, x + size, y + size)
    draw.rounded_rectangle(bounds, radius=size * .22, fill=orange)
    path = [(x + size * a, y + size * b) for a, b in (
        (.17, .60), (.36, .42), (.46, .57), (.64, .30), (.82, .30), (.64, .55), (.53, .71), (.44, .67), (.36, .55), (.25, .66)
    )]
    draw.polygon(path, fill=dark)
    draw.ellipse((x+size*.70, y+size*.48, x+size*.82, y+size*.60), fill=dark)


icon = Image.new('RGB', (512, 512), dark)
logo(icon, 38, 38, 436)
icon.save(assets / 'icon.png', optimize=True)

splash = Image.new('RGB', (1080, 1920), dark)
draw = ImageDraw.Draw(splash)
logo(splash, 432, 663, 216)
for y, text, size, fill in ((990, 'FIT60', 100, white), (1090, 'THE COMEBACK', 42, orange)):
    font = ImageFont.load_default(size=size)
    draw.text((540, y), text, font=font, anchor='mm', fill=fill)
splash.save(assets / 'splash.png', optimize=True)

with wave.open(str(assets / 'timer.wav'), 'wb') as sound:
    sound.setparams((1, 2, 22050, 0, 'NONE', 'not compressed'))
    samples = [int(11_000 * sin(2 * pi * (660 if i < 3100 else 880) * i / 22050)
                   * (1 - i / 7280)) for i in range(7280)]
    sound.writeframes(struct.pack(f'<{len(samples)}h', *samples))
