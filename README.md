# FitTwin — Python MVP (Streamlit)

A real, runnable Digital Twin engine + demo interface, in pure Python.
No internet connection needed once installed — safe to run offline during the competition.

## Files

- `digital_twin.py` — the science: session load (Foster's session-RPE), ACWR (Gabbett),
  Karvonen-style heart rate projection, fatigue/recovery/hydration modeling,
  and the recommendation engine. Zero UI code — reusable, testable.
- `app.py` — the Streamlit interface (onboarding, dashboard, simulation, recommendation, evolution).
- `requirements.txt` — the 3 packages you need.

## Setup (do this TODAY, not on competition morning)

```bash
python3 -m venv fittwin_env
source fittwin_env/bin/activate        # Windows: fittwin_env\Scripts\activate
pip install -r requirements.txt
```

## Run the demo

```bash
streamlit run app.py
```

Your browser opens automatically at `http://localhost:8501`. If it doesn't,
open that address manually. This runs entirely on your machine — **works
with no wifi**, which is one less thing to worry about on stage.

## Suggested live-demo path (~90 seconds)

1. Sidebar: fill in a profile (or keep the defaults) and click **Create My Twin**.
2. **Dashboard** tab: point at the ACWR value and the load chart — explain
   the 3-stable-weeks-then-spike story built into the demo data.
3. **What if...** tab: pick "Running" + "45 min", click **Simulate** — show
   the projected fatigue/recovery/hydration.
4. **Recommendation** tab: show what the Twin actually recommends given the
   current risk state, click **Start Workout**.
5. **Evolution** tab: show the Fitness Score / Energy / Recovery numbers
   updating, and the training-load chart with your new session added.

## Sanity-testing the engine before you present

```bash
python3 -c "
from digital_twin import *
profile = Profile(name='Test', age=24, height_cm=168, weight_kg=60, sport='Running', goal='Get fitter')
twin = build_twin_from_profile(profile)
history = build_demo_history()
m = acute_chronic_workload(history)
print('ACWR:', round(m['acwr'], 2), '->', m['zone']['label'])
"
```

If that prints an ACWR around `1.87 -> High risk` without errors, you're good to go.

## Notes for Q&A

- All data is **in-memory only** (no database, no file writes) — resets each
  time you restart the app. That's intentional for a demo; a production
  version would persist this in PostgreSQL as described in the pitch deck's
  architecture slide.
- The demo history (28 days) is synthetic but built on a realistic pattern
  (stable load, then a spike) specifically to make the ACWR risk detection
  visible in a short demo.
- Every number you see is genuinely computed from the formulas in
  `digital_twin.py` — nothing is hardcoded or randomly generated on the fly.
