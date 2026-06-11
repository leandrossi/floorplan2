# Premortem Transcript — floorplan2 pilot

**Date:** 2026-05-26  
**Subject:** Complete project premortem (Streamlit legacy + Next.js/FastAPI self-serve pilot)

---

## Context gathered

### What is it?

**floorplan2** — automatic floorplan detection and alarm device placement, sold as a self-serve protection kit with priced checkout. Two stacks in one repo:

- **Legacy:** Streamlit wizard (`src/app.py`), Roboflow pipeline, `render.yaml` deploy
- **Pilot product:** Next.js (`apps/web`) + FastAPI (`apps/api`) + Postgres, signed artifacts, Stripe, SMTP, admin

Customer journey: qualification → upload → analysis → matrix review → risk → proposals → final price → checkout → confirmation.

### Who is it for?

- **Primary:** Homeowners / property owners (self-serve, no account)
- **Secondary:** Sales/admin via `/admin` for orders, fulfillment, assisted checkout

### What does success look like?

- Customer uploads a **suitable** architectural floorplan
- Completes review (or accepts corrected matrix) and selects a protection level
- Backend produces **final kit price**; customer pays via Stripe
- Order confirmed, email sent, fulfillment can proceed
- Pilot passes `docs/PILOT_LAUNCH_CHECKLIST.md` (S3, webhooks, admin token, tests)

---

## Raw premortem — failure reasons (6 months from now, pilot failed)

1. **Sync planner blocking** — Roboflow + planner run on one API worker; concurrent uploads time out; customers abandon before checkout.
2. **Dual-stack confusion** — Team fixes Streamlit while paying users hit Next.js; regressions ship unnoticed.
3. **Deploy / env gap** — Only Streamlit on Render; API/web env chain (API URL, S3, Stripe webhook) broken on first prod payments.
4. **Bad floorplan uploads** — Customers ignore guide images; garbage matrices; blame product, not their file.
5. **Review-step churn** — Non-technical users can't use matrix editor; never see kit price.
6. **Stripe webhook misconfiguration** — Payment succeeds; orders stay pending; no confirmation email.
7. **No E2E coverage** — `PlanJourney.tsx` UI regressions (preview, matrix, pricing image) ship silently.

---

## Agent deep-dives

### 1. Sync planner blocking

**Failure story:** Afternoon referral spike — 12 uploads. Worker stuck 2–4 min per planner run. Polling hangs, 504s on other routes, refresh re-queues uploads. Upload→checkout conversion 40% → 8%.

**Underlying assumption:** Traffic stays sparse enough for one synchronous worker.

**Early warning signs:** p95 `POST .../planner-runs` > 60s; 502/504 on non-planner routes during bursts.

---

### 2. Dual-stack confusion

**Failure story:** Mobile upload bug fixed in Streamlit; production Next.js matrix spins forever after API contract drift. Checkout 12% → 4%. Conversion blamed on ads until DNS/traffic traced to wrong app.

**Underlying assumption:** README/Streamlit entrypoint = what paying customers use.

**Early warning signs:** Streamlit deploys without matching `apps/web` deploys; funnel conversion drops while Streamlit sessions flat.

---

### 3. Deploy / env gap

**Failure story:** Vercel web still on staging API. Live Stripe payments; webhooks hit staging or wrong secret. Artifacts 403. Refunds not in admin. First paid customers manual-reconciled.

**Underlying assumption:** Staging stack + one env flip = production without co-deploy manifest.

**Early warning signs:** Prod web Network tab shows staging API host; Stripe webhook 4xx on live endpoint.

---

### 4. Bad floorplan uploads

**Failure story:** Passive guide ignored. Photos, sketches, Zillow screenshots uploaded. Analysis green; review matrix unusable. "AI misread my house." Manual rejections return.

**Underlying assumption:** Passive visuals change upload behavior without gating.

**Early warning signs:** >60% uploads resemble bad examples or low parse confidence; review >15 min median, >40% abandon, >50 patches.

---

### 5. Review-step churn

**Failure story:** Upload→quote ~8%. Support: "What is this grid?" Users never reach proposals. 4–7 min on review, zero patches, exit "too complicated."

**Underlying assumption:** Homeowners treat matrix edit as quick sanity check.

**Early warning signs:** >40% exit review without `approval_allowed` in <3 min; support tags "matrix"/"just want quote" >15%.

---

### 6. Stripe webhook misconfiguration

**Failure story:** Staging test checkout passed. Prod charges succeed; webhooks 4xx/wrong URL. Orders `checkout_started`. "I paid, why pending?" Hours manual reconciliation.

**Underlying assumption:** Success page = backend processed payment.

**Early warning signs:** Stripe webhook failures while payments succeed; N Stripe sessions, 0 DB `paid` orders with matching session IDs.

---

### 7. No E2E coverage

**Failure story:** CSS refactor breaks upload preview, matrix overlay, pricing thumbnail. CI green. NPS 42→19. Enterprise demos show empty grid. Month to find visual bug in 1500-line file.

**Underlying assumption:** Unit tests on flow/API suffice for visual journey.

**Early warning signs:** `PlanJourney.tsx` PRs without visual diff; upload events up, "can't see plan" tickets up, completion flat.

---

## Synthesis

### Most likely failure

**Review-step churn + bad uploads** — Self-serve homeowners hit an expert matrix editor and/or unusable plans before pricing. Funnel dies at Review regardless of backend quality.

### Most dangerous failure

**Stripe webhook / prod env chain** — Money captured, no paid order, no email, no admin fulfillment. Legal/support/reputation damage on day one.

### Hidden assumption

**The repo’s “main entry” (Streamlit + `render.yaml`) is the product customers use** — while the business bet is on `apps/web` + `apps/api`, which lacks the same deploy story and README prominence.

### Revised plan

1. **Declare production surface** — Mark `apps/web` + `apps/api` as customer prod in README; Streamlit = internal only. Add `docker-compose` or Render/Railway manifest for API+web+Postgres with env matrix doc.
2. **Run full prod chain test** — One live-mode checkout: web → API → S3 artifact URL → Stripe webhook → paid order → SMTP. Script checklist in `PILOT_LAUNCH_CHECKLIST.md`.
3. **Gate bad uploads** — After file select, call lightweight validation (dimensions, contrast, or Roboflow pre-check); block analyze with clear reject + link to good example. Don’t rely on passive cards alone.
4. **Reduce review friction for pilot** — Assisted path: admin can approve on behalf; or “I’m not sure” escalates to human review queue. Track `review_draft_saved` vs `review_approved` funnel.
5. **Queue planner runs** — Even a DB-backed job table + single worker process beats blocking FastAPI request thread; set 120s client timeout + email if analysis exceeds SLA.
6. **Playwright smoke** — 1 E2E: create project → upload fixture plan → wait analysis → snapshot review matrix visible → mock or test-mode checkout. Run in CI on `apps/web` PRs touching `PlanJourney.tsx`.

### Pre-launch checklist

- [ ] Prod `NEXT_PUBLIC_API_BASE_URL` + CORS + Stripe webhook URL on same environment
- [ ] One real payment → exactly one `paid` order + confirmation email
- [ ] Upload rejection path tested with 3 files (good PNG, photo, sketch)
- [ ] Funnel analytics: step drop-off at review, analysis duration p95
- [ ] README points new engineers to `apps/web` first, Streamlit second

---

*Generated per premortem skill — 7 parallel failure deep-dives.*
