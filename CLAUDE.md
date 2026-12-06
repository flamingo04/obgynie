# OBGYNIE — project context for Claude Code

OBGYNIE is a mobile-first web app for 4th-year OBGYN students on the Kasr Al-Ainy (Cairo University) rotation,
unit أ.د أحمد زكريا — 32 يمين. A student scans a class QR code, enters their University ID and sees their own
9-week rotation table. Each activity opens three parts: before (where to go, what to wear, what to bring, what to
expect, information to prepare), during (to-do list, Medical Library with YouTube videos, case report) and after
(quiz with answers shown only after Submit, and anonymous feedback).

- Live site: https://flamingo04.github.io/obgynie/ (GitHub Pages, `main` branch root, ~1 min to publish)
- Repo: https://github.com/flamingo04/obgynie (renamed from toqasaleh/obgynie; the old URL redirects)
- Backend: Supabase project `obgynie`, id `njgdneckqlufejpwnbiw`, eu-central-1, free plan
- Human-readable handover doc (same facts, for non-developers): https://claude.ai/artifact/EhHgBJRoaEsYKwPacA5JoY

## Files

- `index.html` — the ENTIRE app (~500 KB): HTML + CSS + vanilla JS, no libraries, no build step. Edit it directly.
  The logo, the Kasr Al-Ainy seal (`IMG.kasr`, an alpha mask tinted by CSS `.kseal` in the welcome footer), the genie mascot (`IMG.genie`, transparent WebP shown floating beside "Your 9-week rotation" on the schedule page, class `.genhead`/`.genie`) and 6 ultrasound images are inlined as base64 inside `const IMG`, which is why it is large.
  Read it in parts (grep for a name, then read around the line); do not load it whole.
- `tests/smoke_test.py` — headless Playwright test with a FAKE backend (no token or real data needed).
  Run `python tests/smoke_test.py` from the repo root after every change; it must print ALL CHECKS PASSED.
- `.nojekyll` — tells GitHub Pages to serve files as-is.

## Where things live in index.html (grep these)

| Name | Purpose |
| --- | --- |
| `OBGYNIE SPLASH: start` … `end` | Animated welcome splash (inline SVG + script, API `window.ObgynieSplash`). Replace the whole block to update it; keep `class="obg-splash"` (full-screen), not `obg-inline`. |
| `const API` | URL of the Supabase edge function `api` |
| `const SPLASH` | Permanent reference to the splash element (it is moved in/out of `<body>` per view) |
| `const SCHED`, `WEEKS`, `DAYS`, `ORDER` | 9-week schedule; columns `["us","or","ct1","gyn","ct2","er","skill","museum","ct3","obs"]`; `cellFor(week,col,sub)` |
| `const ACTS` | Activity names/icons/colours. Museum is shown but not clickable (`off`). |
| `const TIMES` | Groups أ and ب 12:00–2:00 PM; ج and د 10:00 AM–12:00 PM |
| `const D=` | All activity content keyed `us`, `or`, `ct`, `gyn`, `obs`, `er`, `skill`; library topics `{t, text/cp/inv/tx/tb, vids}` |
| `const Q=` | MCQ banks: obs, gyn, skill, or, er, usMachine, usScan |
| `const SHEET`, `CLIN_NOTES`, `TERMS` | Fillable clinical sheet, clinical-training notes, patient vs medical terms |
| `vWelcome`, `vId`, `vSchedule`, `vActivity`, `vSheet` | The screens; `render()` draws `S.view`; `go()` / `back()` navigate with `S.stack` |
| `avEditor`, `avChosen`, `avatarSVG`, `AV` | Avatar designer (female: Hijab checkbox, then Niqab checkbox when hijab is on — veil + forehead band in the hijab colour, mouth hidden), shown open at the top of the ID page (mandatory: `#go` refuses until Female/Male is picked, i.e. `LS "avatar"` exists) and on the schedule page via "Edit avatar" (`S.editAv`) |
| `FROM_QR`, `boot()`, `forgetStudent` | Startup: a remembered student (`LS "student"`) is restored to the page in `LS "last"` on refresh; opening the QR link (`#t=` in the URL) shows the intro first with a "My schedule" button; the record is re-checked quietly and dropped if the ID or code is no longer valid. "Switch student ID" calls `forgetStudent()` |
| Splash performance | The container has `data-autoplay="false"`; `boot()` starts it once after two animation frames (it used to autoplay and then restart). `stream()` builds the smoke outlines from every 2nd sample with `n1()` rounding (it was the main per-frame cost); `frame()` shifts `t0` after a stalled frame instead of jumping ahead. Light-mode haze/glow colours are pre-mixed with the cream (`#obg-hN stop` rules) instead of a live filter + blend |
| `placeStart` | Lifts the splash on short/wide screens and centres Start in the gap between the artwork's lowest drawing (tagline, `0.40` × art height below centre) and the footer |
| `XP`, `PK`, `sessionsFor`, `progress`, `progHTML`, `attHTML`, `xpCheck` | Progress card on the schedule page (level/XP bar + sessions-attended bar). Sessions = the student's 9 schedule cells (museum excluded), self-marked "I attended" on the activity page header (`data-att`, ticked cells get `.act.att`). XP: session 20, distinct correct answer 5 (dating questions max 5 per activity), case report ≥40 chars 15 and clinical sheet ≥5 fields 15 — BANKED per case/sheet id in the ledger `PK("earned")` by `bank()` (max 5 cases per activity, 10 sheets), never taken back; "Save & start new" keeps copies in `PK("cases")` / `PK("sheets")` with PDF/Print/Delete, feedback 10, to-do tick 2; 100 XP per level. Attendance/quiz/feedback/level keys are per student (`PK`, `obgynie:p:<id>:…`) |
| `libHTML`, `vidsHTML` | Medical Library topics and video cards; click handler swaps a thumbnail for a `youtube-nocookie.com` iframe |
| `caseBlocks`, `sheetBlocks`, `printBlocks`, `savePDF`, `pdfFromJpegs` | Case report and clinical sheet export. Print writes the document into `#printzone` (only that prints, `body.pz`). Save as PDF draws A4 pages on canvas (Arabic works), turns each into a JPEG and assembles the PDF by hand, then downloads it; nothing leaves the device |
| `naegele`, `calcHTML`, `genCalc` | EDD / gestational-age calculators used in quizzes |

Video entry format: `{"id":"zBBal0ldA-Q","t":"Title","by":"Channel"}`; add `"s":1` for a Short (9:16 frame),
`"ne":1` for a video whose owner blocks embedding (rendered as a link card that opens YouTube). Before adding a
video, check embeddability: `https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v=<ID>`
returns JSON if embeddable, `401 Unauthorized` if not.

Per-device data (theme, avatar, to-do ticks, case text, clinical sheet, saved access code, the student's own
looked-up record `student`, last page `last`) lives in localStorage via `LS` (keys prefixed `obgynie:`); nothing typed by a student is sent to the server except anonymous feedback.

## Backend (Supabase)

Tables (RLS on, no policies, so only the service role inside the function can touch them):
`students(id, name, unit, grp, subgroup)` (196 rows), `access_tokens(token_hash, label, expires_at, revoked,
created_at)`, `feedback(id, activity, enjoyed, improve, created_at)`, `lookup_attempts(id, ip_hash, at)`.

Edge function `api` (Deno, `verify_jwt: false`): POST `{token, action}` with actions `check`, `lookup` (`id`),
`feedback` (`activity`, `enjoyed`, `improve`). Throttle: 40 requests / 10 min per hashed IP. Tokens are
compared as SHA-256 hex of the raw string. The access code reaches the site as `#t=<code>` in the QR URL; the
site stores it in localStorage and strips it from the address bar.

Access codes: only `semester-qr` is active (expires 2027-01-31 21:59 UTC = 11:59 PM Cairo). Its plaintext is
NOT stored anywhere readable. New code:
```sql
insert into access_tokens (token_hash, label, expires_at, revoked)
values (encode(sha256('LONG-RANDOM-SECRET'::bytea), 'hex'), 'label', '2027-06-30 21:59+00', false);
```
QR target: `https://flamingo04.github.io/obgynie/#t=LONG-RANDOM-SECRET`. For live testing, create a 1-hour code
with its own label and revoke it afterwards (`update access_tokens set revoked = true where label = '…'`).
Free projects pause after 7 days without traffic; restore from the Supabase dashboard.

## Rules for working on this project

- Never commit secrets: no access codes, no QR images (the QR URL contains the code), no service-role key,
  no roster export. The repo is public and GitHub Pages serves every file in it.
- No student data in the front end; it comes only from `lookup`.
- Keep the app a single dependency-free `index.html`.
- After changing layout, check phone (390×800), small phone (360×640) and desktop (1100×900): the smoke test
  does this and also fails on sideways scrolling.
- YouTube refuses automated/headless browsers ("Sign in to confirm you're not a bot"), so real playback can
  only be confirmed on a real device.
- Medical content needs clinician review; do not present quiz answers or wording as verified.

## Decisions already made (do not re-litigate without the owner)

Pregnancy-loss cut-off is 24 weeks (Egypt). IVF EDD = transfer + 263 days (day-3) or + 261 (day-5).
Ultrasound has no library and no case report; its quiz has a machine question and a real-scan question.
Skill-lab dress = same as clinical training. The clinical sheet is fillable. No "Today" tab. Welcome page has
the full-screen animated splash (tap splash = replay, Start overlaid), sun/moon theme toggle top-left,
male/female avatar choice, Back button. Feedback is anonymous with no email anywhere. Poster colours:
light `--primary:#a35168; --navy:#2e4f70; --bg:#f6ede4`, dark `--bg:#1a1217; --primary:#d98aa3`.
Library videos fill the screen width (edge to edge on phones); Shorts are as wide as fits the screen height.
Only embeddable videos are used: the owner removed every video that blocks embedding (Dec 2026), so don't add `ne` videos.
The avatar is mandatory and designed before the ID (no "optional" toggle). The example ID is anonymous
(`202XXXXX`); never put a real student ID in code, docs or tests. A student stays signed in on their phone
until "Switch student ID". The intro animation always autoplays on the welcome page, ignoring
prefers-reduced-motion (`boot()` calls `ObgynieSplash.play()`), because many phones enable that setting via
battery saver; tapping the splash replays it. The welcome splash follows the theme: black in dark mode,
cream `--bg` in light mode (CSS under "light-mode welcome": haze and glow use `mix-blend-mode:multiply` so they only tint
the cream, light pinks deepened). The traced genie had no fill below the coat; `#obg-tailfill` (gradients `obg-tailg`,
`obg-tails`) draws the pink lower body and tail behind the outlines, matching the owner's drawing.
The clinical sheet has no patient or husband name fields (privacy): they are type `"x"` in `SHEET` so stored field
numbers stay stable, and any old saved names are deleted when the sheet opens.

## Open items

- Clinician review of quiz questions and medical wording.
- Gynecology topics lack page-referenced textbook notes (obstetric topics have them).
- No videos yet for: obs reduced fetal movement; OR ovarian cystectomy; skill lab speculum, normal labor,
  episiotomy, PV exam (43 videos in total as of Dec 2026).
- Confirm with the department: Sunday OR subgroup equals the Thursday obstetric-clinic subgroup every week
  (as printed); subgroup م1 has 20 students vs 22.
- New QR/access code needed after 31 Jan 2027.
