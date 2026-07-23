"""
app.py — FitTwin MVP (Streamlit)

Run locally with:
    streamlit run app.py

No internet connection required once dependencies are installed —
safe to run offline during the competition.
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from digital_twin import (
    Profile, Session, TwinState, ACTIVITY_MODEL, DURATIONS,
    build_demo_history, acute_chronic_workload, fatigue_score,
    project_session_with_weight, best_recommendation, recommendation_reasons,
    apply_session, build_twin_from_profile, acwr_zone, clamp,
)

# ---------------------------------------------------------------------------
# Page setup & brand colors (from the FitTwin logo)
# ---------------------------------------------------------------------------
st.set_page_config(page_title="FitTwin — Digital Twin", page_icon="🧬", layout="wide")

ORANGE, PINK, PURPLE, GOOD, MUTED = "#F5821F", "#E62E8B", "#7B2FCF", "#2C9B6B", "#7A7188"

st.markdown(f"""
<style>
.stApp {{ background-color: #FFFFFF; }}
h1, h2, h3 {{ color: #1E1533; }}
div.stButton > button {{
    background: linear-gradient(135deg, {ORANGE}, {PINK}, {PURPLE});
    color: white; border: none; border-radius: 10px; font-weight: 600; padding: 0.5em 1.4em;
}}
.metric-box {{ background:#F5F0FA; border-radius:12px; padding:14px; text-align:center; }}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state (in-memory only — resets when you restart the app)
# ---------------------------------------------------------------------------
if "profile" not in st.session_state:
    st.session_state.profile = None
if "twin" not in st.session_state:
    st.session_state.twin = None
if "history" not in st.session_state:
    st.session_state.history = []

# ---------------------------------------------------------------------------
# Sidebar — onboarding
# ---------------------------------------------------------------------------
with st.sidebar:
    st.image(
        "https://upload.wikimedia.org/wikipedia/commons/4/47/Blue_dna_icon.svg",
        width=40,
    ) if False else None  # (placeholder kept out of the way of offline demo)
    st.header("🧬 Build your Twin")

    with st.form("onboarding"):
        name = st.text_input("Name", value=st.session_state.profile.name if st.session_state.profile else "Sarah")
        age = st.number_input("Age", min_value=0, max_value=120, value=24, step=1)
        height = st.number_input("Height (cm)", min_value=0, max_value=250, value=168, step=1)
        weight = st.number_input("Weight (kg)", min_value=0, max_value=300, value=60, step=1)
        sport = st.selectbox("Main sport", list(ACTIVITY_MODEL.keys()))
        goal = st.selectbox("Goal", ["Get fitter", "Avoid injury", "Perform better", "Stay healthy"])
        submitted = st.form_submit_button("Create My Twin")

    if submitted:
        profile = Profile(name=name, age=age, height_cm=height, weight_kg=weight, sport=sport, goal=goal)
        st.session_state.profile = profile
        st.session_state.twin = build_twin_from_profile(profile)
        st.session_state.history = build_demo_history()
        st.success(f"Twin created for {name} — 28 days of demo training data imported.")

    st.caption("Demo data: 3 stable weeks then a load spike in the last 7 days — built to showcase the risk-detection loop.")

# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------
st.title("FitTwin — Meet your Digital Twin")

if st.session_state.twin is None:
    st.info("👈 Fill in your profile in the sidebar and click **Create My Twin** to start the demo.")
    st.stop()

profile: Profile = st.session_state.profile
twin: TwinState = st.session_state.twin
history: list[Session] = st.session_state.history

metrics = acute_chronic_workload(history)
twin.fatigue = fatigue_score(metrics["acute_avg"], metrics["chronic_avg"])

# ---------------------------------------------------------------------------
# DIGITAL TWIN AVATAR — visual centerpiece, shown right after Twin creation
# and kept visible above the tabs at all times.
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div style="display:flex; justify-content:center; margin: 10px 0 30px;">
      <div style="position:relative; width:300px; height:300px;">
        <div style="
            position:absolute; top:75px; left:75px; width:150px; height:150px;
            border-radius:50%;
            background: linear-gradient(135deg, {ORANGE} 0%, {PINK} 55%, {PURPLE} 100%);
            box-shadow: 0 0 0 10px rgba(123,47,207,0.08);
            display:flex; align-items:center; justify-content:center;
            font-size:64px;">
          🧍
        </div>

        <div style="position:absolute; top:0px; left:10px;
            background:#fff; border:1.5px solid #E8E3F1; border-radius:16px;
            padding:6px 12px; font-size:13px; font-weight:600; box-shadow:0 4px 14px rgba(30,21,51,.06);">
          ❤️ <span style="color:{PURPLE}; font-family:monospace;">{twin.heart_rate_rest} bpm</span>
        </div>

        <div style="position:absolute; top:0px; right:10px;
            background:#fff; border:1.5px solid #E8E3F1; border-radius:16px;
            padding:6px 12px; font-size:13px; font-weight:600; box-shadow:0 4px 14px rgba(30,21,51,.06);">
          ⚡ <span style="color:{PURPLE}; font-family:monospace;">{twin.energy:.0f}%</span>
        </div>

        <div style="position:absolute; top:130px; left:-40px;
            background:#fff; border:1.5px solid #E8E3F1; border-radius:16px;
            padding:6px 12px; font-size:13px; font-weight:600; box-shadow:0 4px 14px rgba(30,21,51,.06);">
          💧 <span style="color:{PURPLE}; font-family:monospace;">{twin.hydration:.0f}%</span>
        </div>

        <div style="position:absolute; top:130px; right:-40px;
            background:#fff; border:1.5px solid #E8E3F1; border-radius:16px;
            padding:6px 12px; font-size:13px; font-weight:600; box-shadow:0 4px 14px rgba(30,21,51,.06);">
          😴 <span style="color:{PURPLE}; font-family:monospace;">{twin.recovery:.0f}%</span>
        </div>

        <div style="position:absolute; bottom:0px; left:50%; transform:translateX(-50%);
            background:#fff; border:1.5px solid #E8E3F1; border-radius:16px;
            padding:6px 12px; font-size:13px; font-weight:600; box-shadow:0 4px 14px rgba(30,21,51,.06);
            white-space:nowrap;">
          🔥 <span style="color:{PURPLE}; font-family:monospace;">{twin.fatigue:.0f}%</span>
        </div>
      </div>
    </div>
    <p style="text-align:center; color:{GOOD}; font-weight:600; margin-top:-15px;">
      ● Your Twin is synchronized
    </p>
    """,
    unsafe_allow_html=True,
)

tab_dashboard, tab_simulate, tab_recommend, tab_evolution = st.tabs(
    ["📊 Dashboard", "🔮 What if...", "✅ Recommendation", "📈 Evolution"]
)

# ---------------------------------------------------------------------------
# TAB 1 — DASHBOARD
# ---------------------------------------------------------------------------
with tab_dashboard:
    st.subheader(f"Hello {profile.name} 👋 — here is your Twin today")

    zone = metrics["zone"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("❤️ Resting HR", f"{twin.heart_rate_rest} bpm")
    c2.metric("⚡ Energy", f"{twin.energy:.0f}%")
    c3.metric("💧 Hydration", f"{twin.hydration:.0f}%")
    c4.metric("😴 Recovery", f"{twin.recovery:.0f}%")
    c5.metric("🔥 Fatigue", f"{twin.fatigue:.0f}%")

    st.markdown(
        f"**ACWR (Acute:Chronic Workload Ratio): `{metrics['acwr']:.2f}` — "
        f"<span style='color:{zone['color']}; font-weight:700;'>{zone['label']}</span>**",
        unsafe_allow_html=True,
    )

    # Load chart: last 28 days, acute window highlighted
    fig, ax = plt.subplots(figsize=(9, 3))
    days = list(range(len(history)))
    loads = [s.load for s in history]
    colors = [PURPLE if i >= len(history) - 7 else "#D9D2E8" for i in days]
    ax.bar(days, loads, color=colors)
    ax.axhline(metrics["chronic_avg"], color=ORANGE, linestyle="--", linewidth=1.2, label="28-day average load")
    ax.set_xlabel("Day (last 28 days)")
    ax.set_ylabel("Training load (duration × RPE)")
    ax.legend(loc="upper left", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    st.pyplot(fig)

    st.markdown("##### Log a session today")
    lc1, lc2, lc3 = st.columns([2, 2, 1])
    with lc1:
        log_activity = st.selectbox("Activity", list(ACTIVITY_MODEL.keys()), key="log_activity")
    with lc2:
        log_duration = st.slider("Duration (minutes)", 0, 120, 40, key="log_duration")
    with lc3:
        log_rpe = st.slider("RPE (1-10)", 1, 10, 6, key="log_rpe")
    if st.button("Save session"):
        new_session = Session(day_offset=len(history), duration_min=log_duration, rpe=log_rpe, activity=log_activity)
        st.session_state.history.append(new_session)
        st.session_state.history = st.session_state.history[-28:]
        st.success("Session logged — your Digital Twin has been recalculated.")
        st.rerun()

# ---------------------------------------------------------------------------
# TAB 2 — WHAT IF... (SIMULATION)
# ---------------------------------------------------------------------------
with tab_simulate:
    st.subheader("What do you want to simulate today?")
    sc1, sc2 = st.columns(2)
    with sc1:
        activity = st.radio("Activity", list(ACTIVITY_MODEL.keys()), horizontal=True)
    with sc2:
        duration = st.radio("Duration (minutes)", DURATIONS, horizontal=True)

    if st.button("Simulate"):
        proj = project_session_with_weight(activity, duration, twin, profile.age, profile.weight_kg, history)
        st.session_state.last_projection = proj

    if "last_projection" in st.session_state:
        proj = st.session_state.last_projection
        st.markdown("### Simulation completed ✅")
        r1, r2, r3, r4, r5 = st.columns(5)
        r1.metric("❤️ Heart Rate", f"{proj['predicted_hr']} bpm")
        r2.metric("🔥 Calories", f"{proj['calories']} kcal")
        r3.metric("😴 Recovery", f"{proj['recovery']:.0f}%")
        r4.metric("⚡ Fatigue", f"{proj['fatigue']:.0f}%")
        r5.metric("💧 Hydration", f"{proj['hydration']:.0f}%")

        level = "low" if proj["fatigue"] < 35 else ("moderate" if proj["fatigue"] <= 60 else "high")
        st.info(f"Your Digital Twin predicts a **{level} fatigue level** after this "
                f"{proj['duration']}-min {proj['activity'].lower()} session.")

# ---------------------------------------------------------------------------
# TAB 3 — RECOMMENDATION
# ---------------------------------------------------------------------------
with tab_recommend:
    st.subheader("Today we recommend")
    best = best_recommendation(twin, profile.age, profile.weight_kg, history)
    reasons = recommendation_reasons(twin)

    st.markdown(
        f"""
        <div style="background:#F5F0FA; border-radius:16px; padding:24px; max-width:420px;">
            <div style="font-size:22px; font-weight:700;">🟢 {best['duration']} minutes of {best['activity'].lower()}</div>
            <ul>{"".join(f"<li>✓ <b>{r}</b></li>" for r in reasons)}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.session_state.recommended = best

    if st.button("Start Workout"):
        st.session_state.twin = apply_session(twin, best)
        logged = Session(day_offset=len(history), duration_min=best["duration"], rpe=7, activity=best["activity"])
        st.session_state.history.append(logged)
        st.session_state.history = st.session_state.history[-28:]
        st.success("Workout completed — see the Evolution tab for your updated Twin.")

# ---------------------------------------------------------------------------
# TAB 4 — EVOLUTION
# ---------------------------------------------------------------------------
with tab_evolution:
    st.subheader("Today → Workout → Twin Updated")
    e1, e2, e3, e4 = st.columns(4)
    e1.metric("Fitness Score", f"{twin.fitness_score:.0f}")
    e2.metric("Energy", f"{twin.energy:.0f}%")
    e3.metric("Recovery", f"{twin.recovery:.0f}%")
    e4.metric("Fatigue", f"{twin.fatigue:.0f}%")

    df = pd.DataFrame([{"Day": i, "Load": s.load} for i, s in enumerate(history)])
    st.line_chart(df.set_index("Day"))
    st.caption("Your Digital Twin keeps learning after every session — this chart is your real, evolving training load.")

st.markdown("---")
st.caption("FitTwin — Prototype MVP · Load model: session-RPE (Foster) · Risk model: ACWR (Gabbett)")
