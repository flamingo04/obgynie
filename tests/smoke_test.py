"""OBGYNIE smoke test: runs the site from ../index.html in headless Chromium with a FAKE backend.

No real access code, student data or network is needed: the Supabase API, YouTube thumbnails and the
YouTube player are all mocked. Run from the repo root:

    pip install playwright && python -m playwright install chromium
    python tests/smoke_test.py

Exit code 0 = all checks passed. Screenshots go to tests/out/.
"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri() + "#t=TEST-TOKEN-NOT-REAL-0000000000"
OUT = ROOT / "tests" / "out"
OUT.mkdir(parents=True, exist_ok=True)

# A made-up student. ID 00000001 exists in the fake backend; every other ID returns "not found".
STU = {"id": "00000001", "name": "طالب تجريبي", "unit": "أ.د أحمد زكريا — 32 يمين", "grp": "ج", "subgroup": 3}
EXPECTED_VIDEOS = {"or": 11, "er": 5, "gyn": 7, "obs": 12, "skill": 1}  # total 36
SIZES = [("phone", 390, 800), ("small-phone", 360, 640), ("desktop", 1100, 900)]

fails = []
def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        fails.append(msg)

async def fake_api(route):
    body = json.loads(route.request.post_data or "{}")
    if body.get("action") == "lookup":
        found = str(body.get("id")) == STU["id"]
        await route.fulfill(status=200 if found else 404, content_type="application/json",
                            headers={"access-control-allow-origin": "*"},
                            body=json.dumps({"student": STU} if found else {"error": "not_found"}))
    else:
        await route.fulfill(status=200, content_type="application/json",
                            headers={"access-control-allow-origin": "*"}, body='{"ok":true}')

async def run_size(browser, name, w, h):
    print(f"\n[{name} {w}x{h}]")
    ctx = await browser.new_context(viewport={"width": w, "height": h})
    pg = await ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    await pg.route("**/functions/v1/api", fake_api)
    await pg.route("https://i.ytimg.com/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml",
        body='<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360"><rect width="480" height="360" fill="#556"/></svg>'))
    await pg.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<body></body>"))

    # Welcome: full-screen splash, Start centred in the gap under the artwork
    await pg.goto(URL)
    await pg.evaluate("ObgynieSplash.finish()")
    await pg.wait_for_timeout(150)
    await pg.screenshot(path=str(OUT / f"{name}-welcome.png"))
    gap = await pg.evaluate("""(() => { const b = document.querySelector('#start').getBoundingClientRect(),
        f = document.querySelector('.welcome .foot').getBoundingClientRect(), sp = document.getElementById('obgynie-splash'),
        hr = sp.clientHeight, low = hr / 2 + 0.40 * Math.min(innerWidth * 1024 / 1536, hr);
        return [Math.round(b.top - low), Math.round(f.top - b.bottom)]; })()""")
    check(abs(gap[0] - gap[1]) <= 3, f"Start centred under artwork (gap above {gap[0]}px, below {gap[1]}px)")

    # Wrong ID, then a real one
    await pg.click("#start")
    await pg.fill("#uid", "123"); await pg.click("#go"); await pg.wait_for_selector(".err")
    check("couldn't find" in (await pg.inner_text(".err")), "wrong ID shows the not-found message")
    await pg.fill("#uid", STU["id"]); await pg.click("#go"); await pg.wait_for_selector("table.sched")
    check(await pg.locator(".act").count() > 0, "schedule table shows activities")
    await pg.screenshot(path=str(OUT / f"{name}-schedule.png"), full_page=True)

    # Every clickable activity opens its three parts; libraries show the expected videos
    for act in ["ct", "obs", "gyn", "skill", "us", "or", "er"]:
        await pg.locator(f'[data-act="{act}"]').first.click()
        for s in ("s1", "s2", "s3"):
            await pg.click(f'[data-sec="{s}-{act}"] .hd')
        if act in EXPECTED_VIDEOS:
            await pg.locator(".sh", has_text="Medical Library").first.click()
            topics = pg.locator(".lib .sh:has(.vtag)")
            for i in range(await topics.count()):
                await topics.nth(i).click()
            n = await pg.locator(".vid").count()
            check(n == EXPECTED_VIDEOS[act], f"{act}: {n} library videos (expected {EXPECTED_VIDEOS[act]})")
            if await pg.locator("[data-yt]").count():
                await pg.locator("[data-yt]").first.click()
                check(await pg.locator("iframe.vframe").count() == 1, f"{act}: tapping a video loads the player")
            sw = await pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            check(sw <= 0, f"{act}: no sideways scrolling ({sw}px overflow)")
            if act == "or":
                await pg.locator(".vid").nth(1).scroll_into_view_if_needed()
                await pg.screenshot(path=str(OUT / f"{name}-videos.png"))
        await pg.click("#backBtn")

    # Back to the welcome page: the splash must come back
    for _ in range(5):  # press Back until we reach the welcome page
        if await pg.locator("#backBtn").is_disabled():
            break
        await pg.click("#backBtn")
    shown = await pg.evaluate("getComputedStyle(document.getElementById('obgynie-splash')).display")
    check(shown != "none", "splash shows again after going Back to the welcome page")
    check(not errors, f"no JavaScript errors {errors if errors else ''}")
    await ctx.close()

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for name, w, h in SIZES:
            await run_size(browser, name, w, h)
        await browser.close()
    print(f"\n{'ALL CHECKS PASSED' if not fails else str(len(fails)) + ' CHECK(S) FAILED'} — screenshots in tests/out/")
    sys.exit(1 if fails else 0)

asyncio.run(main())
