# DéjàDeploy 3-Minute Demo Script (7 Scenes)

## Prerequisites
- Backend running on `http://localhost:8000` (`make dev-backend`)
- Frontend running on `http://localhost:3000` (`make dev-frontend`)
- Valid `HINDSIGHT_API_KEY` and `GROQ_API_KEY` (or `OPENROUTER_API_KEY`) in `.env`

## Click-by-Click Run Order

1. **Scene 1 — Empty Memory Baseline**
   - Click **Reset Memory** in the top bar (or verify stats show `0` memories).
   - Toggle the top-right pill to **Memory OFF** (or keep empty).
   - Open **PR #412** (`payments: increase DB_POOL_MAX to 200 for Big Billion Days`).
   - Click **Analyze** → observe `LOW` risk, generic advice ("consider adding tests").

2. **Scene 2 — Replay 6 Months of History**
   - Return to **Dashboard** (`/`).
   - Click **Replay 6 months of history**.
   - Watch the `Jun → Nov` timeline animate, live counters climb (`25` incidents, `180` deploys), and notable incidents (`INC-1987`, `INC-2041`, `INC-2077`) stream in via SSE.

3. **Scene 3 — Same PR #412, With Memory ON**
   - Ensure the global toggle is **Memory ON**.
   - Open **PR #412** and click **Analyze** (or **Compare OFF vs ON**).
   - Observe **HIGH/CRITICAL RISK**, citing **INC-2041** and **INC-1987**, recommending PgBouncer `max_client_conn` fix, suggesting `@ravi.k`, and warning against Friday 18:30 IST deploy.

4. **Scene 4 — "Why?" Memory Panel**
   - Click **Why?** on the PR #412 risk card.
   - Show the causal evidence chain (`INC-2041 → DB_POOL_MAX → PR #412`), recalled memories grouped by query, `world` / `experience` / `observation` badges, and Hindsight Reflect summary.

5. **Scene 5 — Human Feedback Loop (PR #415)**
   - Open **PR #415** (`kyc: raise MAX_UPLOAD_MB from 10 to 20 with presigned S3 multipart enabled`).
   - Click **Analyze** → warning cites `INC-1994`.
   - Click **Not relevant**, enter reason `"Presigned S3 multipart upload is enabled"`, and click **Submit**.
   - Click **Analyze** again → warning is marked **SUPPRESSED BY FEEDBACK** and risk drops to **LOW**.

6. **Scene 6 — Memory OFF Toggle Proof**
   - Toggle **Memory OFF** in the navbar on **PR #412** and click **Analyze** (or use **Compare OFF vs ON**).
   - Toggle back to **Memory ON** to show the instant before/after contrast.

7. **Scene 7 — Real GitHub PR Action**
   - Expose your local backend with `ngrok http 8000`, set `DEJADEPLOY_PUBLIC_URL` and `DEJADEPLOY_WEBHOOK_TOKEN` as GitHub repository secrets, and open a PR touching `config/payments.yaml` (`DB_POOL_MAX`).
   - `.github/workflows/dejadeploy.yml` posts the risk badge, warnings, `INC-2041`/`INC-1987`, and `@ravi.k` directly as a PR comment.
