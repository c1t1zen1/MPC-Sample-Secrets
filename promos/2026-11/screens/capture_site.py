"""Capture the live MPC Sample Secrets site for the phone screen and the Underground holo cards."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "https://c1t1zen1.github.io/MPC-Sample-Secrets/"
OUT = Path(__file__).resolve().parent / "site"
OUT.mkdir(exist_ok=True)


async def settle(page):
    await page.wait_for_load_state("networkidle")
    # reveal scroll-triggered content and finish "decrypt" heading animations
    h = await page.evaluate("document.body.scrollHeight")
    for y in range(0, h, 600):
        await page.evaluate(f"window.scrollTo(0,{y})")
        await page.wait_for_timeout(60)
    await page.evaluate("window.scrollTo(0,0)")
    await page.add_style_tag(content=".rv{opacity:1!important;transform:none!important} body::after{display:none!important}")
    await page.wait_for_timeout(1500)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        # phone: index full page (the phone in the deep-house shot scrolls this)
        ph = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        await ph.goto(BASE + "index.html")
        await settle(ph)
        await ph.screenshot(path=str(OUT / "phone_index_full.png"), full_page=True)
        for sel, name in [("#featured", "phone_featured"), ("#whatsnew", "phone_whatsnew")]:
            el = await ph.query_selector(sel)
            if el:
                await el.screenshot(path=str(OUT / f"{name}.png"))
        # desktop-ish cards for the holo montage (Underground page)
        d = await b.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=2)
        await d.goto(BASE + "hacks.html")
        await settle(d)
        await d.screenshot(path=str(OUT / "hacks_top.png"))
        for sel, name in [("#official-dev", "hacks_official"), ("#scene", "hacks_scene")]:
            el = await d.query_selector(sel)
            if el:
                await el.screenshot(path=str(OUT / f"{name}.png"))
        # individual cards inside the mod-wave section
        cards = await d.query_selector_all("#scene .card, #scene article, #scene li, #official-dev .card")
        n = 0
        for c in cards:
            txt = (await c.inner_text())[:200]
            bb = await c.bounding_box()
            if not bb or bb["height"] < 80:
                continue
            n += 1
            slug = "".join(ch for ch in txt.split("\n")[0][:24] if ch.isalnum() or ch in "-_ ").strip().replace(" ", "_")
            await c.screenshot(path=str(OUT / f"card_{n:02d}_{slug}.png"))
        await d.goto(BASE + "index.html")
        await settle(d)
        await d.screenshot(path=str(OUT / "index_top_desktop.png"))
        await b.close()
    for f in sorted(OUT.glob("*.png")):
        print(f.name)


asyncio.run(main())
