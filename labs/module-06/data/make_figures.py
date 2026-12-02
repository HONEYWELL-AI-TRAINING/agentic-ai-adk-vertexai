"""Draw the Lab 05 figures: two overnight dashboards, a start-up timeline and a dependency map.

Usage, from labs/module-03 with the course venv active:

    python data/make_figures.py          # writes data/figures/*.png (git-ignored)

The figures are synthetic and generated, not committed, so you can read exactly what they
show here. Each PNG carries a ``lab-figure`` text chunk with its ID. The offline stand-in
uses that tag to look up what a vision model would read from the image (``figures.json``);
Gemini reads the pixels.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
W, H = 1200, 680
INK, GRID, MUTED = (26, 26, 26), (225, 228, 232), (110, 116, 122)
BLUE, RED, ORANGE, GREEN, GREY = (66, 133, 244), (234, 67, 53), (255, 152, 0), (52, 168, 83), (154, 160, 166)


def font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def minutes(hhmm: str) -> int:
    """Minutes since 21:00 on 27 Nov, the left edge of the overnight charts."""
    h, m = map(int, hhmm.split(":"))
    return (h - 21) * 60 + m if h >= 21 else (h + 3) * 60 + m


SPAN = minutes("07:40")


class Chart:
    """A minimal time-series panel: x from 21:00 to 07:40 UTC."""

    def __init__(self, draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], y_max: float, label: str):
        self.d, self.box, self.y_max = draw, box, y_max
        x0, y0, x1, y1 = box
        draw.rectangle(box, outline=GRID)
        for i in range(5):
            y = y1 - (y1 - y0) * i / 4
            draw.line([(x0, y), (x1, y)], fill=GRID)
            draw.text((x0 - 8, y), f"{y_max * i / 4:g}", font=font(14), fill=MUTED, anchor="rm")
        for hhmm in ("21:00", "23:00", "01:00", "03:00", "05:00", "07:00"):
            x = self.x(hhmm)
            draw.line([(x, y1), (x, y1 + 6)], fill=MUTED)
            draw.text((x, y1 + 10), hhmm, font=font(14), fill=MUTED, anchor="mt")
        draw.text((x0, y0 - 10), label, font=font(16), fill=INK, anchor="lb")

    def x(self, hhmm: str) -> float:
        x0, _, x1, _ = self.box
        return x0 + (x1 - x0) * minutes(hhmm) / SPAN

    def y(self, value: float) -> float:
        _, y0, _, y1 = self.box
        return y1 - (y1 - y0) * value / self.y_max

    def series(self, points: list[tuple[str, float]], colour: tuple[int, int, int], width: int = 3) -> None:
        self.d.line([(self.x(t), self.y(v)) for t, v in points], fill=colour, width=width, joint="curve")

    def band(self, start: str, end: str, text: str) -> None:
        _, y0, _, y1 = self.box
        self.d.rectangle([(self.x(start), y0), (self.x(end), y1)], fill=(255, 243, 205))
        self.d.text((self.x(start) + 4, y0 + 6), text, font=font(13), fill=ORANGE)

    def marker(self, at: str, text: str, colour=RED) -> None:
        _, y0, _, y1 = self.box
        self.d.line([(self.x(at), y0), (self.x(at), y1)], fill=colour, width=2)
        self.d.text((self.x(at) + 6, y0 + 24), text, font=font(13), fill=colour)


def canvas(title: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 28), title, font=font(24), fill=INK)
    return image, draw


def fig_payments_overnight() -> Image.Image:
    image, d = canvas("payments-api: serving pods and 5xx error rate, 27-28 Nov (UTC)")
    pods = Chart(d, (90, 110, 1150, 330), 4, "Serving pods")
    pods.band("22:10", "22:35", "CR-3309")
    pods.marker("00:40", "DEP-8812 starts 00:40")
    pods.series([("21:00", 3), ("00:55", 3), ("00:55", 2), ("07:40", 2)], BLUE)
    errors = Chart(d, (90, 400, 1150, 620), 8, "5xx error rate (%)")
    errors.band("22:10", "22:35", "CR-3309")
    errors.marker("00:40", "DEP-8812")
    errors.series([("21:00", 0.2), ("22:20", 0.25), ("00:58", 0.2), ("01:20", 6.1), ("02:00", 4.6),
                   ("04:00", 4.4), ("06:00", 4.6), ("07:40", 4.5)], RED)
    d.text((pods.x("01:20") + 6, errors.y(6.1) - 8), "peak 6.1% at 01:20", font=font(13), fill=RED)
    return image


def fig_postgres_overnight() -> Image.Image:
    image, d = canvas("postgres-payments: replica lag and active connections, 27-28 Nov (UTC)")
    lag = Chart(d, (90, 110, 1150, 330), 16, "Replica lag (s)")
    lag.band("22:10", "22:35", "CR-3309 replica patch")
    lag.marker("00:40", "DEP-8812 starts 00:40", colour=GREY)
    lag.series([("21:00", 0), ("22:12", 0), ("22:18", 14), ("22:26", 6), ("22:33", 0), ("07:40", 0)], ORANGE)
    d.text((lag.x("22:18") + 8, lag.y(14)), "14 s at 22:18", font=font(13), fill=ORANGE)
    conns = Chart(d, (90, 400, 1150, 620), 200, "Active connections")
    conns.marker("00:40", "DEP-8812", colour=GREY)
    conns.series([("21:00", 118), ("22:00", 124), ("23:00", 112), ("00:00", 120), ("00:40", 121), ("01:00", 126),
                  ("03:00", 114), ("05:00", 119), ("07:40", 128)], BLUE)
    return image


def fig_startup() -> Image.Image:
    image, d = canvas("payments-api pod start-up timeline under DEP-8812")
    x0, x1, scale = 90, 1150, (1150 - 90) / 50          # 0-50 s
    phases = [("JVM start", 0, 4, GREY), ("cache warm-up (35 s)", 4, 39, ORANGE), ("ledger schema check", 39, 41, BLUE)]
    for i, (name, start, end, colour) in enumerate(phases):
        top = 200 + i * 90
        d.rectangle([(x0 + start * scale, top), (x0 + end * scale, top + 50)], fill=colour)
        d.text((x0 + start * scale, top - 8), f"{name}: {start}-{end} s", font=font(16), fill=INK, anchor="lb")
    for s in range(0, 51, 10):
        d.line([(x0 + s * scale, 500), (x0 + s * scale, 508)], fill=MUTED)
        d.text((x0 + s * scale, 514), f"{s} s", font=font(14), fill=MUTED, anchor="mt")
    d.line([(x0, 500), (x1, 500)], fill=MUTED)
    d.line([(x0 + 30 * scale, 150), (x0 + 30 * scale, 500)], fill=RED, width=3)
    d.text((x0 + 30 * scale + 6, 150), "readiness probe timeout: 30 s", font=font(15), fill=RED)
    d.line([(x0 + 41 * scale, 150), (x0 + 41 * scale, 500)], fill=GREEN, width=3)
    d.text((x0 + 41 * scale + 6, 120), "ready: 41 s", font=font(15), fill=GREEN)
    return image


def fig_dependencies() -> Image.Image:
    image, d = canvas("payments-api dependency map")

    def box(xy: tuple[int, int], text: str, colour=BLUE) -> tuple[int, int, int, int]:
        x, y = xy
        rect = (x, y, x + 270, y + 70)
        d.rounded_rectangle(rect, radius=12, outline=colour, width=3, fill=(248, 250, 255))
        d.text((x + 135, y + 35), text, font=font(17), fill=INK, anchor="mm")
        return rect

    def arrow(a: tuple[int, int, int, int], b: tuple[int, int, int, int], label: str = "", colour=MUTED) -> None:
        start, end = (a[2], (a[1] + a[3]) // 2), (b[0], (b[1] + b[3]) // 2)
        d.line([start, end], fill=colour, width=3)
        d.polygon([end, (end[0] - 12, end[1] - 7), (end[0] - 12, end[1] + 7)], fill=colour)
        if label:
            d.text(((start[0] + end[0]) // 2, (start[1] + end[1]) // 2 - 14), label, font=font(13), fill=colour, anchor="mb")

    orders = box((40, 150), "orders-api")
    batch = box((40, 330), "settlement scheduler")
    api = box((420, 240), "payments-api", ORANGE)
    primary = box((880, 90), "postgres-payments (primary)")
    replica = box((880, 210), "postgres-payments (replica)")
    ledger = box((880, 330), "ledger-api")
    identity = box((880, 450), "identity-svc")
    arrow(orders, api)
    arrow(batch, api)
    arrow(api, primary)
    arrow(api, replica, "cache warm-up at start-up", colour=ORANGE)
    arrow(api, ledger)
    arrow(api, identity)
    return image


DRAW = {"FIG-01": fig_payments_overnight, "FIG-02": fig_postgres_overnight,
        "FIG-03": fig_startup, "FIG-04": fig_dependencies}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for figure in json.loads((HERE / "figures.json").read_text(encoding="utf-8")):
        info = PngInfo()
        info.add_text("lab-figure", figure["id"])
        DRAW[figure["id"]]().save(OUT / figure["file"], pnginfo=info)
        print(f"wrote data/figures/{figure['file']}")


if __name__ == "__main__":
    main()
