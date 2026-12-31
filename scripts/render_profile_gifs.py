#!/usr/bin/env python3
"""Render animated profile SVGs to README-compatible GIFs.

The header loops continuously. The text-heavy sections play once and hold
their final frame so readers have time to read the content.
"""
from pathlib import Path
from io import BytesIO
import base64
import re

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
NAMES = ("header", "about", "stack", "project")
WIDTH = 960
FRAMES = 24
FRAME_DELAY_MS = 250


def dimensions(svg: str) -> tuple[int, int]:
    match = re.search(r'<svg[^>]*viewBox=["\\']\\s*[-\\d.]+\\s+[-\\d.]+\\s+([\\d.]+)\\s+([\\d.]+)', svg)
    if not match:
        raise ValueError("Could not read SVG viewBox dimensions")
    w, h = float(match.group(1)), float(match.group(2))
    return WIDTH, round(WIDTH * h / w)


def render(name: str, browser) -> None:
    source = ASSETS / f"{name}.svg"
    target = ASSETS / f"{name}.gif"
    svg = source.read_text(encoding="utf-8")
    width, height = dimensions(svg)
    data_uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
    page.set_content(
        f'<html><body style="margin:0;background:#0d1117">'
        f'<img id="art" style="display:block;width:{width}px;height:{height}px" src="{data_uri}">'
        f'</body></html>'
    )
    page.locator("#art").evaluate("(img) => img.decode()")
    frames = []
    for _ in range(FRAMES):
        page.wait_for_timeout(FRAME_DELAY_MS)
        png = page.locator("#art").screenshot(animations="allow")
        frames.append(Image.open(BytesIO(png)).convert("RGB").convert("P", palette=Image.Palette.ADAPTIVE, colors=192))

    save_options = {
        "save_all": True,
        "append_images": frames[1:],
        "duration": FRAME_DELAY_MS,
        "optimize": True,
        "disposal": 2,
    }
    if name == "header":
        # A zero loop count means infinite playback.
        save_options["loop"] = 0
    # No loop extension for the other GIFs: they play once and hold the last frame.
    frames[0].save(target, **save_options)
    page.close()
    print(f"Rendered {target.relative_to(ROOT)} ({target.stat().st_size:,} bytes)")


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for name in NAMES:
                render(name, browser)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
