"""Places the real popup screenshots on a drawn mock desktop for the README.

Run from the project root after the popup screenshots in docs/images exist:
    python scripts/make_readme_scenes.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMAGES = Path(__file__).resolve().parent.parent / "docs" / "images"
WIDTH, HEIGHT = 1280, 720
TASKBAR = 44
MARGIN = 24  # same distances the app uses when placing its popups


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf", size)


def _desktop() -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    for y in range(HEIGHT):  # plain vertical gradient as wallpaper
        shade = y / HEIGHT
        draw.line([(0, y), (WIDTH, y)], fill=(int(28 + 30 * shade), int(72 + 50 * shade), int(120 + 60 * shade)))
    _call_window(draw)
    _taskbar(draw)
    return image


def _call_window(draw: ImageDraw.ImageDraw) -> None:
    left, top, right, bottom = 150, 60, 1010, 590
    draw.rounded_rectangle((left, top, right, bottom), radius=10, fill=(32, 33, 36), outline=(70, 72, 78))
    draw.rounded_rectangle((left, top, right, top + 36), radius=10, fill=(48, 50, 56))
    draw.rectangle((left, top + 20, right, top + 36), fill=(48, 50, 56))
    draw.text((left + 16, top + 8), "Meeting", font=_font(14), fill=(225, 225, 225))
    centre_x, centre_y = (left + right) // 2, (top + bottom) // 2 - 20
    draw.ellipse((centre_x - 70, centre_y - 70, centre_x + 70, centre_y + 70), fill=(86, 98, 140))
    draw.ellipse((centre_x - 26, centre_y - 40, centre_x + 26, centre_y + 12), fill=(215, 220, 235))
    draw.pieslice((centre_x - 48, centre_y + 14, centre_x + 48, centre_y + 100), 180, 360, fill=(215, 220, 235))
    bar_y = bottom - 62
    for index in range(4):
        x = centre_x - 150 + index * 62
        draw.ellipse((x, bar_y, x + 40, bar_y + 40), fill=(70, 72, 80))
    draw.rounded_rectangle((centre_x + 110, bar_y, centre_x + 190, bar_y + 40), radius=20, fill=(196, 43, 28))


def _taskbar(draw: ImageDraw.ImageDraw) -> None:
    top = HEIGHT - TASKBAR
    draw.rectangle((0, top, WIDTH, HEIGHT), fill=(24, 26, 30))
    for index in range(6):
        x = WIDTH // 2 - 132 + index * 44
        draw.rounded_rectangle((x, top + 9, x + 26, top + 35), radius=6, fill=(72, 110, 170) if index == 0 else (66, 70, 80))
    draw.text((WIDTH - 78, top + 6), "14:32", font=_font(12), fill=(230, 230, 230))
    draw.text((WIDTH - 92, top + 22), "08.12.2026", font=_font(12), fill=(230, 230, 230))


def _paste_corner(scene: Image.Image, name: str) -> None:
    popup = Image.open(IMAGES / name)
    scene.paste(popup, (WIDTH - popup.width - MARGIN, HEIGHT - TASKBAR - popup.height - MARGIN))


def _paste_centre(scene: Image.Image, name: str) -> None:
    popup = Image.open(IMAGES / name)
    scene.paste(popup, ((WIDTH - popup.width) // 2, (HEIGHT - popup.height) // 3))


def main() -> None:
    scenes = {
        "desktop-timer.png": (["timer-orange.png"], []),
        "desktop-warning.png": (["timer-red.png"], ["warning.png"]),
        "desktop-countdown.png": (["timer-red-countdown.png"], ["hangup-countdown.png"]),
    }
    for target, (corner, centre) in scenes.items():
        scene = _desktop()
        for name in corner:
            _paste_corner(scene, name)
        for name in centre:
            _paste_centre(scene, name)
        scene.save(IMAGES / target)
        print("saved", target)


if __name__ == "__main__":
    main()
