# Almanac — history

Every session's log, **newest first**. Read on demand, not at startup. The current
snapshot is the Session Handoff at the bottom of `CLAUDE.md`.

**Adding an entry:** at the end of a session, move the old handoff here as a new entry
at the top, then overwrite the handoff. One entry per session, 5–10 lines:

```
## 2026-11-29 — merge the GitHub dead-link fix into the Mac's crew commits
*Mac · Claude*
- **Changed:** Merged `origin/master` (1 commit). Hand-resolved `ResourceCard.tsx` (crew bookmarks and expand, plus the stored-plan view), `index.css` and `LessonStudioPage.tsx`. Excluded `*.test.tsx` from `tsc`: 32 type errors in test files made `npm run build`, which the deploy runs, fail.
- **Verified:** `npm run build` passed; frontend `npm test` 234/234; backend pytest 339 passed after rebuilding the seed database. Not checked in a browser.
- **Left open:** Not pushed. Public repo; the owner reviews first.

## YYYY-MM-DD — <what, in a few words>
*<machine: Mac | PC> · <agent: Claude | Antigravity> · commits `abc1234`*
- **Changed:** what is different now, for the user and in the code.
- **Why:** the ask or the problem, and any decision made (with its reason).
- **Verified:** what was run and what it said; what was NOT checked.
- **Left open:** anything unfinished or waiting on the owner.
```

This repo is public, so private planning notes stay in the owner's vault, not here.

## 2026-12-23 — harvest PR #28 merged; loop handoff refresh

*Loop · Rin · commits `9ab5610`, `74f3eda`, `fb72738`, `13fa04d`*
- **Changed:** Harvest PR #28 merged into `master` (merge commit `5c10158`): "+1354 (latest batch 2026-12-21)". Dec 23 cleanup commit `9ab5610` (waste removal), then `74f3eda` restored `CLAUDE.md` so the house rules load. A loop round then refreshed the Session Handoff in `AGENTS.md`/`CLAUDE.md` only.
- **Verified:** `master` is pushed — the 2026-12-17 "local commits, not pushed" state and its "push when ready" item are resolved. Tests were not re-run in that connector-only round (last verified 2026-12-17: backend 545 pass, frontend 238 pass, build passes).
- **Left open:** Owner to tag or accept the 14 untagged course rows; fix or remove the 2 dead Twinkl links in issue #26.

---
## 2026-12-17 — UDL score gate, search cache eviction, crash fixes for huge ids and numbers (local commits, not pushed)

*Mac · Claude · commits `ba7db37`, `ed2537e`, `cb1feba`, `2753859`*
- **Changed:** `backend/scripts/udl_score.py` now separates untagged lessons and units (left untagged on purpose, 2026-11-06) from other untagged rows, fails on a missing grade band or subject, and has `--strict`. The search cache drops its oldest entries when sessionStorage is full instead of silently stopping. Resource ids and `age` / `duration_min` / `duration_max` past SQLite's 64-bit range now answer 422 instead of a 500 on `/api/resources`, `/api/resources/{id}` (get, put, delete, visit) and `/api/udl-coverage`.
- **Why:** the owner's task list (UDL scoring, search cache, API tests). All three already existed from earlier crew runs; this session fixed the gaps a probe found. The owner also chose shallow standards tagging: grade band and subject only (recorded under Settled decisions).
- **Verified:** backend pytest 545 passed (438 at the start); frontend `npm test` 238 passed, `npm run build` passed. The new tests were run against the old code first and failed (6 of 7 score tests, 3 of 4 cache tests, 40 API cases). `udl_score.py` on the live seed: PASS, 651 untagged lessons and units by decision, 14 untagged courses listed; `--strict` fails on those 14. Not checked in a browser.
- **Left open:** not pushed. The `backend/` change redeploys Render on push. The 14 untagged course rows need a tag or a decision.

## 2026-11-30 — public read-only build (local commit, not pushed)

*VM · Muse (Rin) · takeover Job 1*

- **Changed:** New `READ_ONLY` mode. `ReadOnlyMiddleware` refuses every non-GET `/api` request with 403 when the flag is set, so the public build is safe even with no `ADMIN_PASSWORD` (the gate alone is dormant then). `/api/auth-status` now also reports `read_only`; the frontend hides the Capture tab when it is true. New inert `render.public.yaml` blueprint for the future public service (READ_ONLY=true, no ADMIN_PASSWORD, ANTHROPIC_API_KEY blank). The live private service is untouched.
- **Verified:** Backend pytest 349 passed (9 new in `tests/test_read_only.py`); frontend `npm run build` clean, `npm test` 234/234. Ran the public build locally (2,192 rows): all 19 GET routes 200 with no login; all 12 write probes (create, batch, capture research, PUT, PATCH, DELETE, visit, login, logout, collection writes) refused 403 and the row count was unchanged. Layout checked at CSS/markup level only — no browser on the VM, so no screenshots.
- **Left open:** Not pushed (a `backend/` push redeploys the live site). Creating the Render service from `render.public.yaml` waits on the owner's second yes.

---

## 2026-11-06 — state recorded in the previous handoff

*PC · Claude*

- **Last Worked On (2026-11-06, PC):**
  - The owner dropped the lesson and unit UDL default. PR #15 clears it from 280 rows and
    puts back the seed's 2-space indent. The vault engine no longer writes the default.
  - PR #16: the weekly link check skips Almanac Originals. PR #13 had marked all 232 of them
    `unreachable`, because no web request can open an `almanac-original://` link.
  - PR #17, stacked on #15: +775 entries. ReadWorks 299, TeachEngineering 315 (lessons,
    activities, units), Math Is Fun 135, portal batch 002 (NASA and National Geographic, 10),
    and a hand-picked gap batch of 17 graded Math and Social Studies rows. One dead
    TeachEngineering row (moved link) goes in the same PR.
  - Local `master` held one unpushed crew commit (accessibility toggles, `ecef7cf`). It now
    sits on branch `crew/a11y-toggles-unpushed`, and `master` matches GitHub.
- **Current State (2026-11-06, night):**
  - On the owner's word, #15 (merge commit `253ff3c`), #17 (squash `8eeb37a`), #16 (squash
    `3714d47`) and #18 (squash `dd68110`) are merged, and #13 is closed. Render shows `dd68110`
    live; the site answers.
  - The library has 2,198 rows (2,196 stored: the 2 known LOC link pairs), with the discovery
    overhaul (#9), the PreK Originals (#12) and 18 kindergarten Originals (#18, Social Studies).
    Lessons and units carry no default UDL tags. No PR is open.
  - Tests: 61 pass on `master`.
- **Next Up:**
  1. Next Monday's link check (2026-11-09) runs on the new seed. #13's real findings were 2
     dead Twinkl links, 5 unreachable links and 1 recovered link.
  2. Portal backlog: 126 to do, 6 assigned and blocked (`portal next --n 8`).
  3. LOC: 111 pages parked. HTML pages get a Cloudflare challenge; the `?fo=json` form
     answered 11 of 14 requests. Retry about 20 a day (`requeue` now keeps their titles).
  4. Thinnest graded cells after #17: Math 3-5 (22) and 9-12 (16); Social Studies K-2 (13),
     3-5 (8) and 6-8 (12); Arts and PE/Health in every band.
  5. 12 local `crew/*` branches on the PC wait for review. None is pushed.
  6. Later: the teacher upload/pull phase (not started), a keep-alive ping, and a persistent
     database before about 20,000 rows.

## 2026-10-29 to 2026-10-30 — PRs #9 to #12 merged (rebuilt from git on 2026-11-06)

*Mac · Claude · `7bc6d34`, `62a19ea`, `e83e7d3`, `e8cb771`*

- **Changed:** the discovery overhaul merged as #9 (`7bc6d34`). Harvest PRs #10 (+14 Social
  Studies: LOC, DocsTeach, Smithsonian) and #11 (+13 Arts: Smithsonian American Art, Cooper
  Hewitt) merged. #12 added 232 PreK Almanac Originals (38 units, 194 day plans) with
  `almanac-original://` links. The seed reached 1,405 rows (1,403 in the database).
- **Left open:** the handoff below was not updated after these merges. #12 wrote the seed with
  a 1-space indent, so its diff rewrote the whole file (fixed in #15).

---

## 2026-10-29 — state recorded in the previous handoff

*Mac · Claude · (handoff moved here 2026-11-06)*

- **Last Worked On (2026-10-29):** discovery overhaul on branch `discovery-overhaul`
  (local only, NOT pushed): the 7-step guided wizard was replaced by a front door with
  (1) a plain-language sentence box whose extracted filters show as removable chips,
  (2) a three-door flow — who / what / how much time — with live counts, and
  (3) curated situation paths; Browse's filters moved behind a collapsed "Refine"
  toggle with active filters as chips; cards gained a glanceable facts strip
  (time · grades/ages · materials). Commits `e28fbf9`..`57c96fc`.
- **Current State (2026-10-29):** branch is frontend-only — no backend/API change.
  The API has no duration parameter, so time filtering is client-side: Filters
  gained a `duration` field (stripped from the API query); BrowsePage fetches the
  full match set and filters by `duration_minutes` (only rows that list a time
  participate — 533 of 1,146). Door 1 maps to the `age` filter (back-filled age
  ranges overlap bands), NOT exact-match `grade_band`, which would hide the ~355
  "All"-band rows. Verified: `npm run build` clean; backend pytest 59 passed;
  door/path mappings exercised against the real API on the built seed DB
  (door 1: 369/502/503/490; every door-3 bucket count matches a seed simulation);
  the parser's worked example yields exactly Science · Grade 4 · ~45 min ·
  Hands-on; the password gate was re-checked end-to-end (401 unauth, login 200).
- **Next Up:**
  1. The owner reviews `discovery-overhaul` and decides on pushing/merging
     (frontend-only push does not redeploy Render per the rootDir rule — the
     Vercel fallback serves the SPA, so confirm where the frontend ships from
     before merging).
  2. The unpushed Social Studies harvest batch (+14) still waits in its own
     clone for the owner's "push" — it goes up as a harvest PR in the style of #7.
  3. Later phase (owner's direction): teacher upload/pull — accounts, an upload
     form over the seed schema, and the moderation queue. Not started.

---

## 2026-10-25 — state recorded in the previous handoff

*Mac · Claude · (handoff moved here 2026-10-29 to make room for the discovery-overhaul handoff)*

*Overwrite this at the end of every session; move the previous handoff into `HISTORY.md` first.*

- **Last Worked On (2026-10-25):** PR #4 (favorites cut) merged on the owner's go-ahead
  (squash, `17e5ec3`), which redeploys Render; the docs restructure landed on top. Before that
  (2026-10-24): PR #7 opened (+48: 35 staged candidates and 13 portal finds), and the vault
  engine gained `import` and `portal` commands plus the `deep_portal` skill. Full detail:
  `HISTORY.md`.
- **Current State (2026-10-25):** live on Render from `master`, 1,098 resources, behind the
  password gate, favorites gone. First load after idle takes about 40 seconds. Live Claude
  capture is off. Open PRs: #5 (Lesson Studio), #6 (lesson facts on 399 rows), #7 (+48) — each
  merges cleanly into the new `master` (checked with `git merge-tree`, 2026-10-25).
- **Next Up:**
  1. The owner decides on PR #7, then merges or closes #5 and #6.
  2. Work the portal backlog (`portal next --n 8`). Facing History & Ourselves blocks
     automated fetches and stays open.
  3. Retry the 112 parked LOC pages: `requeue --app almanac --source <id> --status
     unverifiable`, then `prefilter --limit 20`, a day apart. Three OER Commons candidates need
     a person to open them.
  4. Later, when the owner asks to optimize: remove the cold start with a keep-alive ping.

---

## 2026-10-25 — PR #4 merged; the docs restructure landed

*Mac · Claude · commits `17e5ec3` (PR #4, squash), `47dfede` (docs)*
- **Changed:** favorites are cut on the live site — PR #4 merged on the owner's go-ahead, which
  redeploys Render. The docs restructure below was cherry-picked onto the new `master`.
- **Why:** the owner asked to merge PR #4 and push the docs; they confirmed the repo is public
  on purpose.
- **Verified:** `master`'s tree after the squash matched PR #4's head exactly, so the docs
  commit applied cleanly; PRs #5, #6 and #7 each still merge cleanly (`git merge-tree`).
- **Left open:** PR #7, #5 and #6 wait for the owner.

## 2026-10-24 — docs restructured to the uniform standard

*Mac · Claude · docs only, no code touched; built on top of PR #4 (`feat/cut-favorites`)*
- **Changed:** `CLAUDE.md` went from 310 lines to the standard seven sections, with the big picture at the top. Its "Historical state (2026-08-28 to 2026-09-16)" section, the old "How the library ships" and "Phases" sections, and the old handoff moved here word for word. The product decisions recorded in the owner's vault (audience tracks, credit claims, the SEL line, FTS5, the UDL default) moved into `CLAUDE.md`. Corrected: the repo is `Mbottega16/Almanac` and public; harvesting through the vault engine is allowed since 2026-10-22, so the old "no bulk scraping" line is superseded.
- **Why:** one structure across every repo — a short always-read file, and a log read only when needed.
- **Verified:** every line of the old `CLAUDE.md` checked against the new files. No code changed, so pytest was not re-run.
- **Left open:** this commit sat on top of PR #4 and landed right after #4 was merged (2026-10-25).

## 2026-10-24 — the state recorded in the old handoff

*From the old `CLAUDE.md` (PR #4 version), word for word:*

**Warning:** Render uses `rootDir: backend`. A push that changes files under `backend/` redeploys the live site. Other pushes do not. Ask the owner before you push a `backend/` change.

- **Last Worked On (2026-10-24, later session):**
  - Cut favorites (PR #4, open). Opened PR #7 (+48): 35 of the 176 staged candidates in `projects/almanac/intake/` (vault) and 13 resources found behind portal-only rows. Two Khan courses were dropped as duplicates of existing rows that use Khan's older URL slugs; the URL check cannot see that.
  - Added `import` and `portal` commands to the vault engine, plus the `deep_portal` skill. `portal plan` counts the portal-only rows: 160 after PR #7 (119 to deepen before it, 33 already the right shape).
  - Known limits of the engine, found on the way: loc.gov answers HTTP 429 (a Cloudflare challenge) after about 27 requests, so 112 staged LOC pages wait, parked as `unverifiable`. PBS LearningMedia's bare domain has an expired TLS certificate and the engine stores links without `www.`, so PBS pages are held until that is fixed.
- **Earlier the same day:**
  - Merged PR #2 (`ce6f3aa`) and PR #1 (`a38871a`). PR #1 added 690 entries from TeachEngineering, ReadWorks, and Math Is Fun.
  - Fixed one Math Is Fun description that kept a cut-off image tag (`245f794`).
  - The intake engine (in the vault) gets grade and subject from TeachEngineering pages. It tags articles, activities, lessons, and units. Lessons and units get all three UDL principles as a labeled default.
  - Checked this repo. 47 backend tests pass. The frontend builds. Favorites work on a local server.
  - Earlier: fixed the Vercel `backend` root (`324474d`), fixed the auth-status bug, and turned on the setting that lets the link check open its PR.
- **Current State (2026-10-24):**
  - Live on Render at `https://almanac-0uue.onrender.com`. It runs `master`. Render redeploys only when files under `backend/` change.
  - The live library has 1,098 resources.
  - **Favorites are cut (2026-10-24).** A shared list needs a persistent database, and the owner will not pay for one. Gone: the ★ My Collection panel (and the Lesson plan view inside it), the card star, `POST /api/resources/{id}/favorite`, the `?favorite=` filter, and the `is_favorite` column. `test_favorites_are_gone` keeps them gone. Do not bring them back without a free way to store them. After pulling this change, delete any old local `backend/data/almanac.db`; deploys rebuild the database from the seed.
  - The first load after idle takes about 40 seconds on the free plan.
  - Live Claude capture stays off. `ANTHROPIC_API_KEY` is not set.
  - The Vercel `backend` check can still fail on new PRs. That check is noise. Render is the live site.
- **What Needs To Be Worked On Next:**
  1. The owner merges PR #4 (favorites cut) and PR #7 (+48), then merges or closes PR #5 and PR #6. A session cannot merge: the permission check blocks it. Check `git merge-tree` first. #4 and #5 merge cleanly together, and so do #6 and #7.
  2. Work the portal backlog: `node workflows/library/library.js portal next --n 8` in the vault, then follow `skills/deep_portal/SKILL.md`. Facing History & Ourselves blocks automated fetches and stays open.
  3. Retry the 112 parked LOC pages in small batches: `requeue --app almanac --source <id> --status unverifiable`, then `prefilter --limit 20`, a day apart. Three OER Commons candidates need a person to open them.
  4. Decide whether to keep the lesson and unit default. To drop it, edit `UDL_BY_FORMAT` in the vault engine, not in this repo. Replace it only with a method that beats the default on the 151 hand-tagged lessons and units.
  5. Later, when the owner asks to optimize: remove the cold start with a keep-alive ping.
  6. Keep live capture dormant unless the owner approves API spend.

## 2026-10-22 — how the library ships

*From the old `CLAUDE.md`, word for word:*

- **The library is `backend/seed/almanac-seed.json`** (409 resources). Git
  tracks it. The database is a build artifact.
- **The deploy builds the database.** `render.yaml`'s `buildCommand` runs
  `scripts/build_seed_db.py`, which writes `backend/seed/almanac-seed.db`
  (git-ignored). On start, `app.db.seed.ensure_seed_db_file()` copies that
  file into place. If it is missing, the app loads the JSON (about 6 s at 409
  rows). Build time grows with the library: about 13 ms per row.
- **Link health runs itself.** `.github/workflows/link-check.yml` runs
  `scripts/check_links.py --seed --write-status` every Monday. It writes
  `backend/seed/link-status.json` (consecutive real-4xx failures per link)
  and sets `link_status` on the seed rows. A link is `dead` only after two
  failures in a row. The Action keeps one open "Dead links" issue.
- **Tests:** `cd backend && .venv/Scripts/python -m pytest` (47 pass).

## 2026-08-28 to 2026-09-16 — the historical state

*From the old `CLAUDE.md`, word for word:*

Older notes below. Some counts and deploy details are superseded by the
section above. Everything below about favorites, My Collection, or the Lesson
plan view describes code that was cut on 2026-10-24.

- **Deployed & live: https://almanac-api.vercel.app** — one Vercel Python
  service (project `almanac-api`, CheggaWeb team) serves the built SPA at
  `/` and the API at `/api/*`. `scripts/build_frontend.py` builds the
  frontend into `backend/static/`; `app.main` mounts it via `StaticFiles`.
  On Vercel `DATABASE_URL` is `/tmp` and the DB is wiped on every cold
  start. **Cold-start seeding fix (2026-08-28):** re-inserting the 289 JSON
  seed rows row-by-row took ~8s and was intermittently tripping the
  serverless function timeout (504s / "backend failures"). Now `app.main`
  first calls `db.seed.ensure_seed_db_file()`, which copies a committed
  pre-built `backend/seed/almanac-seed.db` into `/tmp` (milliseconds); cold
  import is ~1.8s. Rebuild that file with `scripts/build_seed_db.py`
  whenever `almanac-seed.json` changes. The JSON path is still the fallback
  (`load_seed_rows`, now one transaction). Favorites/visits still don't
  survive a cold start — a persistent host (Render — `render.yaml` is
  ready — or Vercel Postgres) is the real fix. Only the canonical `almanac-api.vercel.app` is public;
  custom aliases 302 behind the team's Deployment Protection (disable it
  or rename the project for a nicer URL). The old standalone `almanac`
  Vercel project is superseded and can be deleted.
- **Auth gate** (`app/auth.py` + `routes/auth.py`): built, **dormant** —
  set `ADMIN_PASSWORD` (env var) to activate; the frontend then shows a
  login screen. `itsdangerous`-signed cookie, `SameSite=None; Secure`.
- **Live Claude-assisted capture** (`services/capture_service.py` + `POST
  /api/capture/research`): built, **dormant** — 503s until
  `ANTHROPIC_API_KEY` is set. Returns draft, unsaved resources; the
  Capture page grows a paste-box + review UI when `GET
  /api/capture/enabled` is true. Runs on the operator's key — off by
  default on purpose.
- **Backend**: `resources` model (Atlas's `Entry` fields plus
  `subject`, `grade_band`, `resource_type`, `scope`, `publisher`,
  `granularity`, `cost` (free/paid/freemium), `price_note`, `source_site`,
  `license`, `standards`, `evidence`, `udl_rationale`, `link_status`,
  `description_source`), many-to-many `tags`, `standards` (parsed codes),
  **and** a fixed 3-row `udl_principles` join. Full CRUD, search/filter
  (`q`/`subject`/`grade_band`/`resource_type`/`scope`/`publisher`/`granularity`/`cost`/`source_site`/`udl`/`tag`/`standard`/`age`/`favorite`),
  `random`, `visit`, `favorite`, batch-upsert on `link`
  (`POST /api/resources/batch`), faceted-count endpoints
  (`/api/subjects|grade-bands|resource-types|scopes|publishers|sources|tags|standards`),
  `GET /api/udl-coverage`, and `GET /api/stats` (library-wide gap map).
  Links are canonicalized on write (`services/links.py`) so http/https/www
  variants can't dupe. 27 passing pytest tests (in-memory SQLite).
- **Frontend**: Browse page (theme search, Free/Paid toggle, a
  **scope toggle**, subject chips, grade/format/theme/**standard**
  selects, a **"Class-ready only"** toggle, three UDL-principle toggles,
  grid/list/large view modes), a **UDL coverage strip** for any theme
  search, resource cards with cost + scope + **"Browse page"** +
  **"link may be broken"** badges, publisher line, and UDL pills with
  per-principle **why-this-applies tooltips**. A **Stats page**
  (subject×UDL heatmap + thinnest cells). A "My Collection" slide-in with
  a **Lesson plan** view and a `localStorage` mirror. Guided discovery
  asks a scope step and offers "undo last choice" on a dead-end.
  Read-only Capture page. Type-checks and builds clean.
- **Seed**: **274 curated resources** at `backend/seed/almanac-seed.json`
  (was 288 until the 2026-09-15 dead-link cleanup below dropped 14)
  (idempotent load via `scripts/import_seed.py`). One-off lessons grew
  from 91 via four subject-cluster research passes; a 2026-08-29 pass
  added **31 full courses / commercial curricula** (Illustrative
  Mathematics, OpenSciEd, EL Education, Amplify, Great Minds / Eureka /
  Wit & Wisdom, Zearn, Fishtank, Open Up Resources, CommonLit 360,
  Carnegie Learning, Bridges, PLTW, iCivics, Code.org courses, Khan
  Academy courses, MIT OCW, Crash Course, TERC, Bootstrap) with `scope`
  and `publisher` set.
- **Link-validation pass (2026-08-30):** added `scripts/check_links.py`
  (ported from Atlas — reads `Resource.link`, flags 4xx/5xx, off-host
  redirects, and deep-links that bounce to a homepage; 403/405/429/999
  treated as anti-bot noise). First run flagged 132/320: fixed 64 URLs
  (a systemic `phet.colorado.edu/en/simulations/html/<sim>` →
  `/simulations/<sim>` bug across all PhET rows; provider reorgs at PBS
  LearningMedia, NatGeo Education, NASA, OpenSciEd, SPLC/Learning for
  Justice, iCivics, Kendall Hunt IM, SHEG→Inquiry Group) and dropped 29
  dead rows (retired products, sites where only a homepage remained, and
  a few fabricated entries) → 320 → 291. ~40 rows still flag as
  `URLError`/timeout but are **live sites the build environment's DNS
  can't resolve** (achievethecore.org, mindfulschools.org, scijinks,
  crf-usa.org …) — re-run `check_links.py` from a normal network to
  confirm those.
- **Lesson format** (the "categorizer"): each resource also carries
  `age_min`/`age_max`, `duration_minutes`, `materials`, and
  `learning_outcomes` (list of "Students will be able to …"). Age
  back-fills from `grade_band` via `resource_service.GRADE_TO_AGE` so the
  `age` query param works library-wide; `q` also searches outcomes +
  materials; the live-capture prompt extracts all of it.
  `scripts/migrate_add_lesson_fields.py` is ready for a persistent DB.
- **Lesson scope / commercial curriculum** (2026-08-29): every resource
  carries `scope` — `lesson` (a single class period / one-off, the
  default and all 289 original rows), `unit` (a multi-lesson module),
  `course` (a semester or year of one subject), or `curriculum` (a
  publisher's complete multi-grade program) — plus a `publisher` string
  for the program behind a course/curriculum. Both are filterable
  (`?scope=`, `?publisher=`), faceted (`/api/scopes`, `/api/publishers`),
  and `publisher` is covered by `q` search. `course`/`curriculum` rows
  are the commercial (and free-OER) full programs; a card shows a scope
  badge and the publisher name in place of `source_site`.
  `scripts/migrate_add_curriculum_fields.py` is ready for a persistent DB.
- **Deep-critique build (2026-08-30):** ten items off `/deep_critique almanac`.
  New columns (`migrate_add_critique_fields.py`): `granularity`
  (`specific` | `collection` — hides browse/portal pages, `?granularity=`;
  seed backfilled 185/103), `evidence` (one attributed quoted sentence,
  write-only, proof the page is real), `udl_rationale` (one line per
  principle, shown on card hover), `link_status` (`ok`/`dead`/`redirect`/
  `bounced`/`unreachable`, set by `scripts/flag_dead_links.py`; a `dead`
  row gets a warning badge). New: `standards` join table +
  `extract_standard_codes()` (CCSS/NGSS/C3) + `?standard=` +
  `/api/standards`; `GET /api/stats` + a **Stats page** (subject×UDL
  heatmap, thinnest cells); a **Lesson plan** view in My Collection
  (order by duration, union materials, combined UDL coverage) backed by a
  `localStorage` mirror so favorites survive a `/tmp` cold start; Guided
  discovery offers "undo last choice" on a zero-result dead-end;
  `scripts/check_links.py` gained `--json`/`--write`;
  `scripts/find_near_dupes.py` clusters soft duplicates for review. The
  capture prompt now asks for `granularity` / `evidence` / `udl_rationale`.
  27 passing pytest tests.
- **Render deploy + link cleanup (2026-09-15):** `scripts/check_links.py`
  had a real bug — Windows Python's `ssl` module carries no CA bundle by
  default, so any link needing real chain validation (e.g. `nysed.gov`)
  was misclassified `unreachable` instead of actually checked. Fixed by
  pointing `urlopen` at `certifi`'s bundle + a retry for transient DNS
  blips (`certifi` added to `requirements.txt`). Re-ran `flag_dead_links.py`
  and cross-checked the still-flagged rows from a second, independent
  network path: **14 confirmed-dead rows dropped** (domains that don't
  resolve from two networks — `actively.learn`, `learnzillion.com`,
  `scijinks.jpl.nasa.gov`, `estimationology.com`, `teachingchildrensbooks.com`,
  `mathedinsight.com`, `miriammatthes.com`, `ireadlightly.com`,
  `theindigebrief.org`, `culturaclassroom.org`, `pearsoneducation.com`,
  `irasscience.org`, `greatergoodinaction.org`, `sensemaking.mit.edu`) and
  **one seed typo fixed** (`openmidle.com` → `openmiddle.com`, confirmed
  live and a real match for its row's title/description). 288 → 274 rows.
  27 pytest still pass. A further ~30 rows still flag `unreachable` for
  reasons that are real but not "confirmed dead" (broken/misconfigured
  TLS, content that moved to an unrelated domain, or just flaky DNS) —
  left alone pending a real curation pass, not dropped on a guess.
  **`render.yaml` rewired for a real Render deploy** (was scaffolded but
  never wired to build the frontend): `buildCommand` now also runs
  `scripts/build_frontend.py` so the one Render web service serves the
  built SPA + API from the same origin, same shape as the Vercel deploy
  but on Render's disk instead of a serverless `/tmp` that resets every
  cold start (mirrors how Atlas deployed to Render the same week).
  Verified end-to-end locally: built the frontend, booted the app against
  a fresh `sqlite:///./data/almanac.db`-style path, confirmed the seed
  bootstraps once (288→274 rows show up via `/api/stats`), confirmed a
  restart against the same file does not re-seed or duplicate rows, and
  confirmed `/` serves the built SPA.
- **Render deploy went live (2026-09-16):** the user created the Render
  web service from this repo and set `ADMIN_PASSWORD` in its dashboard —
  **live at https://almanac-0uue.onrender.com**. To verify it worked,
  the user generated a Render personal API key (`RENDER_API_KEY` in
  `backend/.env.local`, gitignored, never in chat) so a session could
  call Render's API directly. That verification caught a real
  production bug: **`/api/auth-status` wasn't in `OPEN_PATHS`**, so it
  401'd for any unauthenticated request — but that endpoint's whole job
  is telling an *unauthenticated* frontend whether to show the login
  screen (`App.tsx` calls it before any login attempt). The 401 made
  `fetchAuthStatus()` throw before reading `gate_enabled`, and
  `App.tsx`'s catch-all set `authed = true` without ever rendering
  `LoginGate` — so the moment `ADMIN_PASSWORD` went live, the site was
  broken for anyone without a cookie: no way to log in, every real page
  silently 401ing underneath a UI that looked fine. Fixed (`app/auth.py`
  now includes `/api/auth-status` in `OPEN_PATHS`), covered by a new
  `tests/test_auth.py` (5 tests — gate dormant/active, protected-route
  blocking, login, wrong password), and `tests/conftest.py`'s shared
  `client` fixture now uses `base_url="https://testserver"` (the login
  cookie is `Secure`, which a plain-`http://` test client silently never
  resends — matches how the app is actually always served, behind TLS).
  32 pytest total. Pushed; Render auto-deployed; reconfirmed live
  end-to-end (status check open, protected routes still gated, login
  works, authenticated data returns 274 rows).
- **Still to do**: decide whether to set `ANTHROPIC_API_KEY` on the
  Render deploy to turn on live capture; delete the now-superseded
  standalone `almanac` Vercel project (the live site is Render now;
  `almanac-api.vercel.app` is still up too); deepen the portal-only
  links.

---

## Appendix — the old `CLAUDE.md`'s standing sections, word for word

The rules still hold unless `CLAUDE.md` says otherwise (it supersedes the "no bulk scraping" line and the Render + Vercel split).

### Almanac — house rules

A searchable, aggregated database of teaching resources for teachers,
organized to make **UDL (Universal Design for Learning)** planning
easier. Backed by FastAPI + SQLAlchemy + SQLite, with a Vite + React +
TypeScript frontend. Deliberately the same stack and shape as **Atlas**
(the personal link/tool library) — Almanac is "Atlas for teaching
content." See `README.md` for the quickstart.

#### What it's for

A teacher searches a **theme** and immediately gets content for it:
lessons, readings, videos, simulations, activities — sourced from many
sites, gathered into one collective library. For any theme, the app
shows **UDL coverage**: how many matching resources support each of the
three principles (Engagement / Representation / Action & Expression) and
in which formats, so gaps are obvious and a multi-modal lesson is fast
to assemble.

### Decisions already made

- **Same stack/shape as Atlas on purpose** — mirror its file layout,
  service patterns, and two-phase capture. Divergences: the
  teaching-specific columns above, the `udl_principles` join, and the
  `GET /api/udl-coverage` endpoint + coverage strip.
- **`link` is UNIQUE**; the batch endpoint upserts on it, so
  re-importing updates instead of duplicating.
- **UDL principles are a fixed lookup table + join**, not a CSV column —
  filtering "show me Representation resources for fractions" is
  first-class, same reasoning Atlas used for tags. Unknown principle
  names are dropped, never created.
- **`cost` is `free` | `paid` | `freemium`.** `freemium` is real and
  common for teacher platforms; don't collapse it into paid.
- **`scope` is `lesson` | `unit` | `course` | `curriculum`**, separate
  from `resource_type` (which is the *format* — video, worksheet, sim…).
  Scope answers "how much of a plan is this?" A one-off lesson is
  `lesson` (the default); a publisher's whole program is `curriculum`.
  Commercial curriculum is deliberately in scope for the library — link
  the program's landing page, set `publisher` + `scope`, and set
  `cost` honestly (`free` for OER programs like IM / OpenSciEd,
  `freemium` where core is free, `paid` otherwise). Still a pointer
  index — never mirror the program's materials.
- **Quick-capture is two-phase**, exactly like Atlas:
  - *Now:* a Claude Code session rooted here researches pasted links /
    named sites via `WebFetch`/`WebSearch` and saves via
    `POST /api/resources/batch`. No API key, no spend. `CapturePage.tsx`
    is a read-only "recently added" view.
  - *Later (needs explicit sign-off + a real `ANTHROPIC_API_KEY`):* a
    `POST /api/capture/research` endpoint does live research and returns
    **draft, unsaved** resources; a second explicit action commits them
    via the batch endpoint. Mirrors Chegga's `coaching_service.py`
    guard — the key stays blank in `.env` until you say otherwise.
- **Deployment: Render (backend) + Vercel (frontend), free tiers** —
  the split Atlas ended up shipping. **Needs explicit user sign-off
  before it goes live**, going public is the gate, not the cost.
- **Auth gate before deploy**: single `ADMIN_PASSWORD` +
  `itsdangerous`-signed session cookie gating the whole app, mirroring
  Atlas / LittleSprout-Rewards. Built and live on Render (2026-09-16).

### Content / copyright guardrail (do not cross)

Almanac is a **pointer index**, not a content mirror. For each resource
store only: the `link`, a `title`, a **short** factual description (a
brief attributed excerpt *or* a generated summary — set
`description_source` accordingly), and metadata. Always link back to the
source. **Never** store a resource's full body (worksheet text, full
lesson plan, video transcript). Record `license` when known. For paid
marketplaces (Teachers Pay Teachers, etc.), link the listing/category
page and set `cost=paid`. **No bulk scraping** — hand-curation +
user-supplied sources + session-assisted research only, the lesson Atlas
learned when several scrape sources didn't pan out.

### Phases

1–4. ✅ Scaffold, data model, browse/capture UI, session-assisted
   capture, first seed batch.
5. ✅ Auth gate built (dormant — set `ADMIN_PASSWORD` to turn on).
6. ✅ Deployed — one Vercel service at https://almanac-api.vercel.app
   (user signed off 2026-08-28). Follow-up: persistent DB.
7. ✅ Live Claude-assisted capture built (dormant — set
   `ANTHROPIC_API_KEY` to turn on; spend is the operator's).

### Why this file exists

So a session opened in this repo has the real plan and constraints
without re-deriving them — mirrors `Atlas/CLAUDE.md`. The vault-side
`projects/almanac/context.md` in `my-brain` is a shorter cross-project
summary; this file is authoritative for Almanac's own code.
