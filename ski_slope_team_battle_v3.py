
import streamlit as st
import pandas as pd
import random
from datetime import datetime

st.set_page_config(page_title="CRC Ski Slope • Team Battle", layout="wide")

REQUIRED_COLS = ["이름", "값", "사진URL", "팀"]
THEME = {
    "gold": "#E7C873",
    "bg": "#FFFFFF",
    "ink": "#0F1B2B",
    "slope_edge": "#D7DEE8",
    "tick": "#A0AEC0",
    "red": "#FF4D4D",
    "blue": "#4D79FF",
}

# -------- Demo Data --------
demo_df = pd.DataFrame({
    "이름": ["김민지","이준호","박서연","최지훈","정수진","오하늘","강민서","이예린","한서현","문지우","박지민","서민규","유하린"],
    "값":   [12.5, 11.8, 11.2, 10.9, 10.6, 10.3, 9.9, 9.8, 13.1, 12.0, 10.1, 11.1, 10.7],
    "사진URL": [
        "https://images.unsplash.com/photo-1524504388940-b1c1722653e1",
        "https://images.unsplash.com/photo-1519340241574-2cec6aef0c01",
        "https://images.unsplash.com/photo-1527980965255-d3b416303d12",
        "https://images.unsplash.com/photo-1544005313-94ddf0286df2",
        "https://images.unsplash.com/photo-1547425260-76bcadfb4f2c",
        "https://images.unsplash.com/photo-1527980965255-d3b416303d12",
        "https://images.unsplash.com/photo-1544005313-94ddf0286df2",
        "https://images.unsplash.com/photo-1524504388940-b1c1722653e1",
        "https://images.unsplash.com/photo-1508214751196-bcfd4ca60f91",
        "https://images.unsplash.com/photo-1547425260-76bcadfb4f2c",
        "https://images.unsplash.com/photo-1544005313-94ddf0286df2",
        "https://images.unsplash.com/photo-1519340241574-2cec6aef0c01",
        "https://images.unsplash.com/photo-1524504388940-b1c1722653e1",
    ],
    "팀": ["A","B","A","B","A","B","A","B","A","B","A","B","A"]
})

st.markdown("<h1 style='color:#0F1B2B; margin-bottom:0'>CRC TEAM BATTLE</h1>", unsafe_allow_html=True)
st.markdown("<div style='color:#5A6B83; margin-top:-6px'>First-person Ski Slope • Start bottom → Finish top • A팀=Red / B팀=Blue</div>", unsafe_allow_html=True)

# -------- Upload / Options --------
left, right = st.columns([1,1])
with left:
    uploaded = st.file_uploader("데이터 업로드 (CSV/XLSX) — 열: 이름, 값, 사진URL, 팀(A/B)", type=["csv","xlsx"])
with right:
    use_demo = st.toggle("데모 데이터 사용", value=True)

if uploaded is not None:
    try:
        if uploaded.name.lower().endswith(".xlsx"):
            df = pd.read_excel(uploaded)
        else:
            df = pd.read_csv(uploaded)
        use_demo = False
    except Exception as e:
        st.error(f"파일을 읽을 수 없어요: {e}")
        st.stop()
else:
    df = demo_df.copy() if use_demo else demo_df.copy()

missing = [c for c in REQUIRED_COLS if c not in df.columns]
if missing:
    st.error("누락된 열: " + ", ".join(missing))
    st.stop()

metric_name = st.text_input("지표 이름 (표기)", value="평균 콜 시간 (분)")
lower_is_better = st.radio("순위 기준", ["값이 낮을수록 상위", "값이 높을수록 상위"], horizontal=True) == "값이 낮을수록 상위"
avatar_size = st.slider("아바타 크기(px)", 28, 80, 50, 2)
max_people   = st.slider("표시 인원", 5, 40, min(20, len(df)), 1)

# Ground threshold ticks (user can toggle)
show_thresholds = st.checkbox("임계값 눈금 표시 (2/4/6분)", value=True)
thr_yellow, thr_green, thr_red = 2.0, 4.0, 6.0

# -------- Prepare data --------
df["값"] = pd.to_numeric(df["값"], errors="coerce")
df = df.dropna(subset=["이름","값","팀"]).copy()
df["팀"] = df["팀"].astype(str).str.strip().str.upper().replace({"A":"A", "B":"B"})
df = df[df["팀"].isin(["A","B"])]
df = df.sort_values("값", ascending=lower_is_better).reset_index(drop=True).head(max_people)
df["순위"] = range(1, len(df)+1)

# Bezier control points (viewport 1100x620), start bottom, finish top
W, H = 1100, 620
P0 = (120, H-100)       # START near bottom-left
P1 = (W*0.5, H*0.55)    # mid curve
P2 = (W-120, 90)        # FINISH near top-right

def bezier(t, P0, P1, P2):
    x = (1-t)**2 * P0[0] + 2*(1-t)*t*P1[0] + t**2 * P2[0]
    y = (1-t)**2 * P0[1] + 2*(1-t)*t*P1[1] + t**2 * P2[1]
    return x, y

vmin, vmax = float(df["값"].min()), float(df["값"].max())
if vmax == vmin:
    df["t"] = 0.5
else:
    if lower_is_better:
        df["t"] = (vmax - df["값"]) / (vmax - vmin)
    else:
        df["t"] = (df["값"] - vmin) / (vmax - vmin)

# slight jitter to reduce overlap
import math
rnd = random.Random(11)
df["t"] = (df["t"]*0.9 + 0.05 + pd.Series([(rnd.random()-0.5)*0.02 for _ in range(len(df))])).clip(0.02, 0.98)

coords = [bezier(float(t), P0, P1, P2) for t in df["t"]]
df["x"] = [c[0] for c in coords]
df["y"] = [c[1] for c in coords]

# Thresholds -> project to slope bottom line (x-position based on t along curve)
def value_to_t(value):
    if vmax == vmin: return 0.5
    if lower_is_better:
        t = (vmax - value) / (vmax - vmin)
    else:
        t = (value - vmin) / (vmax - vmin)
    return float(max(0.02, min(0.98, t)))

thr_vals  = [(thr_yellow, "#F2D14F", "2분"), (thr_green, "#4FD27F", "4분"), (thr_red, "#FF5C5C", "6분")]
thr_lines = []
for v, color, label in thr_vals:
    t = value_to_t(v)
    x, y = bezier(t, P0, P1, P2)
    thr_lines.append((x, y, color, label, v))

# -------- CSS --------
CSS = '''
<style>
  .stApp {
    background: #FFFFFF;
    color: #0F1B2B;
  }
  .stage {
    position: relative; width: 1100px; height: 620px; margin: 12px auto 18px auto;
    border-radius: 20px; overflow: hidden; box-shadow: 0 8px 22px rgba(0,0,0,0.10);
    background: #FFFFFF;
  }
  .checkpoint { position:absolute; border-radius:999px; background-size:cover; background-position:center;
                box-shadow:0 8px 18px rgba(0,0,0,0.20); }
  .label  { position:absolute; transform: translate(-50%, -120%); color:#0F1B2B; font-weight:800;
            text-shadow: 0 1px 0 rgba(255,255,255,0.7); white-space:nowrap; font-size:13px; }
  .metric { position:absolute; transform: translate(-50%, 120%); color:#576B85; font-size:12px; }
  .ranktag{ position:absolute; transform: translate(-150%, -150%); background:#0F1B2B; color:#FFFFFF;
            font-weight:900; border-radius:999px; padding:2px 8px; font-size:12px;
            box-shadow:0 2px 6px rgba(0,0,0,0.1); }
</style>
'''
st.markdown(CSS, unsafe_allow_html=True)

# -------- SVG: white slope, start bottom / finish top, no snow --------
svg_parts = []
svg_parts.append('<svg width="1100" height="620" viewBox="0 0 1100 620" xmlns="http://www.w3.org/2000/svg">')

# Slope (white) in first-person perspective
slope_top_w, slope_bottom_w = 220, 980
slope_top_y, slope_bottom_y = 60, 600
slope_center_x = 1100/2
left_top_x  = slope_center_x - slope_top_w/2
right_top_x = slope_center_x + slope_top_w/2
left_bottom_x  = slope_center_x - slope_bottom_w/2
right_bottom_x = slope_center_x + slope_bottom_w/2

# White slope with subtle edge
svg_parts.append(f'<path d="M {left_bottom_x} {slope_bottom_y} L {left_top_x} {slope_top_y} L {right_top_x} {slope_top_y} L {right_bottom_x} {slope_bottom_y} Z" fill="#FFFFFF" stroke="#D7DEE8" stroke-width="3"/>')
# center line (light gray)
svg_parts.append(f'<path d="M {slope_center_x} {slope_bottom_y} L {slope_center_x} {slope_top_y}" stroke="#E0E7EF" stroke-width="2" stroke-dasharray="10 12"/>')

# START at bottom
svg_parts.append(f'<circle cx="{int(P0[0])}" cy="{int(P0[1])}" r="6" fill="#0F1B2B"/>')
svg_parts.append(f'<text x="{int(P0[0])}" y="{int(P0[1]+22)}" text-anchor="middle" fill="#0F1B2B" font-size="12" font-weight="bold">START</text>')

# FINISH banner at near top
finish_x, finish_y = slope_center_x, slope_top_y + 8
svg_parts.append(f'<rect x="{finish_x-3}" y="{finish_y-28}" width="6" height="56" fill="#0F1B2B"/>')
svg_parts.append(f'<text x="{finish_x+14}" y="{finish_y+4}" fill="#0F1B2B" font-size="16" font-weight="bold">FINISH</text>')

# Bézier ramp guide (thin, neutral)
svg_parts.append(f'<path d="M {int(P0[0])} {int(P0[1])} Q {int(P1[0])} {int(P1[1])} {int(P2[0])} {int(P2[1])}" stroke="#CBD5E1" stroke-width="2" fill="none" stroke-linecap="round"/>')

# Threshold ticks on the bottom edge (project x from bezier t)
if show_thresholds:
    for x_t, y_t, color, label, v in thr_lines:
        tx, ty = x_t, slope_bottom_y
        svg_parts.append(f'<line x1="{tx}" y1="{ty}" x2="{tx}" y2="{ty-26}" stroke="{color}" stroke-width="3"/>')
        svg_parts.append(f'<text x="{tx}" y="{ty-32}" text-anchor="middle" fill="{color}" font-size="12" font-weight="bold">{label}</text>')

svg_parts.append('</svg>')
svg = "".join(svg_parts)

# -------- Stage (avatars) --------
stage = [f'<div class="stage">{svg}']

# avatars: team-colored outlines
for _, row in df.iterrows():
    x, y = row["x"], row["y"]
    name, val = str(row["이름"]), float(row["값"])
    photo = str(row["사진URL"]) if "사진URL" in df.columns and pd.notna(row["사진URL"]) else ""
    team = (row["팀"] or "").strip().upper()
    border_color = "#FF4D4D" if team == "A" else "#4D79FF"
    size = avatar_size
    offset = size / 2.0
    style = f"left:{x-offset}px; top:{y-offset}px; width:{size}px; height:{size}px; background-image:url('{photo}'); border:3px solid {border_color};"
    stage.append(f'<div class="checkpoint" style="{style}"></div>')
    stage.append(f'<div class="ranktag" style="left:{x}px; top:{y}px;">#{int(row["순위"])}</div>')
    stage.append(f'<div class="label"  style="left:{x}px; top:{y}px;">{name} · {team}</div>')
    stage.append(f'<div class="metric" style="left:{x}px; top:{y}px;">{val:.1f}분</div>')

stage.append('</div>')
st.markdown("".join(stage), unsafe_allow_html=True)
st.caption(f"{metric_name} • 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
