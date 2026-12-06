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
EXPECTED_VIDEOS = {"or": 10, "er": 7, "gyn": 13, "obs": 12, "skill": 1}  # total 43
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
    # reduced_motion="reduce" mimics phones with Reduce motion / battery saver: the intro must still play by itself
    ctx = await browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce")
    pg = await ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    await pg.route("**/functions/v1/api", fake_api)
    await pg.route("https://i.ytimg.com/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml",
        body='<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360"><rect width="480" height="360" fill="#556"/></svg>'))
    await pg.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<body></body>"))

    # Welcome: the intro animation starts by itself (no tap), even with reduced motion
    await pg.goto(URL)
    # the stars only switch on at the end of the animation, so: none at 0.6 s = still playing, all at 8 s = finished
    await pg.wait_for_timeout(600)
    check(await pg.evaluate("document.querySelectorAll('#obgynie-splash .obg-star.obg-on').length") == 0, "intro animation plays automatically on load (reduce-motion phone)")
    await pg.wait_for_timeout(7500)
    check(await pg.evaluate("document.querySelectorAll('#obgynie-splash .obg-star.obg-on').length") == 18, "intro animation finishes by itself")
    # The welcome page follows the theme: cream splash in light mode, black in dark mode; Kasr Al-Ainy seal in the footer
    bg = "getComputedStyle(document.getElementById('obgynie-splash')).backgroundColor"
    light_bg = await pg.evaluate(bg)
    await pg.click("#themeBtn"); dark_bg = await pg.evaluate(bg); await pg.click("#themeBtn")
    check(light_bg == "rgb(246, 237, 228)" and dark_bg == "rgb(0, 0, 0)", f"welcome splash: light {light_bg}, dark {dark_bg}")
    check(await pg.evaluate("(()=>{const k=document.querySelector('.welcome .kseal');return !!k&&k.getBoundingClientRect().width>=40})()"),
          "Kasr Al-Ainy seal is shown in the welcome footer")
    # Start is centred in the gap under the artwork
    await pg.evaluate("ObgynieSplash.finish()")
    await pg.wait_for_timeout(150)
    await pg.screenshot(path=str(OUT / f"{name}-welcome.png"))
    gap = await pg.evaluate("""(() => { const b = document.querySelector('#start').getBoundingClientRect(),
        f = document.querySelector('.welcome .foot').getBoundingClientRect(), sp = document.getElementById('obgynie-splash'),
        hr = sp.clientHeight, low = hr / 2 + 0.40 * Math.min(innerWidth * 1024 / 1536, hr);
        return [Math.round(b.top - low), Math.round(f.top - b.bottom)]; })()""")
    check(abs(gap[0] - gap[1]) <= 3, f"Start centred under artwork (gap above {gap[0]}px, below {gap[1]}px)")

    # ID page: avatar designer first and mandatory; anonymous example ID
    await pg.click("#start")
    check(await pg.get_attribute("#uid", "placeholder") == "e.g. 202XXXXX", "example ID is anonymous (202XXXXX)")
    check(await pg.locator(".idbox .aved").count() == 1 and await pg.locator(".avq").count() == 1,
          "avatar designer is open straight away, no avatar chosen yet")
    h_avatar = await pg.evaluate("document.querySelector('.idbox .aved').getBoundingClientRect().top")
    h_uid = await pg.evaluate("document.querySelector('#uid').getBoundingClientRect().top")
    check(h_avatar < h_uid, "avatar designer sits above the ID box")
    await pg.fill("#uid", STU["id"]); await pg.click("#go"); await pg.wait_for_selector(".err")
    check("avatar" in (await pg.inner_text(".err")), "cannot continue without designing an avatar")
    await pg.click('[data-g="f"]')
    check(await pg.locator(".avprev svg").count() == 1 and await pg.input_value("#uid") == STU["id"],
          "choosing Female draws the avatar and keeps the typed ID")
    mouth = "document.querySelectorAll('.avprev svg path[stroke=\"#a24b55\"]').length"
    smile = await pg.evaluate(mouth)
    await pg.check("#niqab"); niq = await pg.evaluate(mouth)
    await pg.uncheck("#niqab")
    check(smile == 1 and niq == 0 and await pg.locator("#niqab").count() == 1, "niqab option covers the lower face (shown with hijab)")
    await pg.click('.sw[data-k="skin"] >> nth=3')
    await pg.screenshot(path=str(OUT / f"{name}-id-page.png"), full_page=True)
    # Wrong ID, then a real one
    await pg.fill("#uid", "123"); await pg.click("#go"); await pg.wait_for_selector(".err")
    check("couldn't find" in (await pg.inner_text(".err")), "wrong ID shows the not-found message")
    await pg.fill("#uid", STU["id"]); await pg.click("#go"); await pg.wait_for_selector("table.sched")
    check(await pg.locator(".act").count() > 0, "schedule table shows activities")
    check(await pg.evaluate("(()=>{const g=document.querySelector('.genhead img.genie');return !!g&&g.complete&&g.naturalWidth>0&&g.getBoundingClientRect().width>=80})()"),
          "genie mascot is shown on the schedule page")
    prog = await pg.inner_text(".prog")
    check("Level 1" in prog and "0 / 9" in prog, "progress card: level 1, 0 of 9 sessions attended")
    await pg.screenshot(path=str(OUT / f"{name}-schedule.png"), full_page=True)

    # Refresh keeps the student on their schedule (no splash, no ID page)
    await pg.reload(); await pg.wait_for_selector("table.sched", timeout=5000)
    check(await pg.evaluate("getComputedStyle(document.getElementById('obgynie-splash')).display") == "none",
          "refresh stays on the schedule")
    # Edit the avatar from the schedule page
    before = await pg.inner_html("#top .who")
    await pg.click("#editav2"); await pg.click('[data-g="m"]'); await pg.click("#avdone")
    after = await pg.inner_html("#top .who")
    check(before != after and await pg.locator(".aved").count() == 0, "avatar can be edited on the schedule page")
    # Refresh inside an activity returns to that activity
    await pg.locator('[data-act="obs"]').first.click()
    await pg.reload(); await pg.wait_for_selector('[data-sec="s1-obs"]', timeout=5000)
    check(True, "refresh inside an activity stays on that activity")
    # Mark the session as attended: tick on the schedule, progress bar and XP update
    await pg.locator("[data-att]").first.click()
    check("Attended" in await pg.locator("[data-att]").first.inner_text(), "activity page: session marked as attended")
    await pg.click("#backBtn"); await pg.wait_for_selector("table.sched")
    prog = await pg.inner_text(".prog")
    check("1 / 9" in prog and "20 XP" in prog and await pg.locator(".act.att").count() == 1,
          "schedule: attended session ticked, 1 / 9 sessions, 20 XP")

    # Case report: XP once it has 40+ characters, and Save as PDF downloads a real PDF made on the device
    if name == "phone":
        await pg.locator('[data-act="obs"]').first.click()
        await pg.click('[data-sec="s2-obs"] .hd'); await pg.locator(".sh", has_text="Case report").first.click()
        await pg.click('[data-case="obs"]')
        await pg.fill("#casetxt", "A 30-year-old G3P2 at 36 weeks with reduced fetal movements since yesterday.")
        await pg.dispatch_event("#casetxt", "input")
        check("earned" in await pg.inner_text("#casehint"), "case report of 40+ characters earns XP")
        async with pg.expect_download() as dl:
            await pg.click("#casepdf")
        pdf = await (await dl.value).path()
        head = open(pdf, "rb").read(5)
        check(head == b"%PDF-", f"Save as PDF downloads a PDF file ({(await dl.value).suggested_filename})")
        xp1 = await pg.evaluate("progress().xp")
        await pg.click("#casesave")
        saved = await pg.locator(".saved").count(); empty = await pg.input_value("#casetxt") == ""
        xp2 = await pg.evaluate("progress().xp")
        check(saved == 1 and empty and xp2 == xp1, f"Save & start new case: 1 saved case, empty box, XP kept ({xp1} → {xp2})")
        await pg.fill("#casetxt", "A 24-year-old primigravida at 39 weeks in early labour, cervix 3 cm, intact membranes.")
        await pg.dispatch_event("#casetxt", "input")
        xp3 = await pg.evaluate("progress().xp")
        check(xp3 == xp2 + 15, f"a second case in the same activity earns XP too ({xp2} → {xp3})")
        async with pg.expect_download() as dl:
            await pg.locator("[data-cpdf]").first.click()
        check(open(await (await dl.value).path(), "rb").read(5) == b"%PDF-", "a saved case can be downloaded as PDF")
        await pg.click("#viewsheet"); await pg.wait_for_selector("#sheetpdf")
        labels = [t.strip().lower() for t in await pg.locator(".sheet label").all_inner_texts()]
        check(not any(l == "name" or l.endswith("– name") for l in labels), "clinical sheet has no patient or husband name field")
        check(await pg.locator("#sheetprint").count() == 1 and await pg.locator("#sheetpdf").count() == 1, "clinical sheet has separate Print and Save as PDF buttons")
        x0 = await pg.evaluate("progress().xp")
        for k, v in [("0.1", "31"), ("0.2", "Nurse"), ("1.0", "Bleeding after menopause"), ("0.3", "Married"), ("0.5", "Giza")]:
            await pg.fill(f'[data-sk="{k}"]', v)
        x1 = await pg.evaluate("progress().xp")
        await pg.click("#sheetsave"); await pg.wait_for_selector("#sheetsave")
        x2 = await pg.evaluate("progress().xp")
        blank = await pg.input_value('[data-sk="0.1"]') == ""
        check(x1 == x0 + 15 and x2 == x1 and blank and await pg.locator(".saved").count() == 1,
              f"Save & start new sheet: +15 XP kept ({x0} → {x1} → {x2}), blank sheet, 1 saved sheet")
        await pg.click("#backBtn"); await pg.click("#backBtn"); await pg.wait_for_selector("table.sched")
        await pg.evaluate("S.open={}")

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

    # Opening the QR link again: intro plays, then one tap returns to the saved schedule
    await pg.goto("about:blank"); await pg.goto(URL); await pg.wait_for_timeout(400)
    playing = await pg.evaluate("document.querySelectorAll('#obgynie-splash .obg-star.obg-on').length") == 0
    label = await pg.inner_text("#start")
    check(playing and "schedule" in label, f"QR reopen plays the intro with a '{label}' button")
    await pg.click("#start"); await pg.wait_for_selector("table.sched")
    # Switch ID forgets the student; a refresh then starts from the beginning
    await pg.click("#switch"); await pg.wait_for_selector("#uid")
    check(await pg.input_value("#uid") == "", "Switch student ID clears the saved ID")
    await pg.reload(); await pg.wait_for_selector("#start")
    check(await pg.inner_text("#start") == "Start ✨", "after Switch ID, a refresh starts from the welcome page")
    await pg.click("#start"); await pg.fill("#uid", STU["id"]); await pg.click("#go"); await pg.wait_for_selector("table.sched")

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

if __name__ == "__main__":
    asyncio.run(main())
