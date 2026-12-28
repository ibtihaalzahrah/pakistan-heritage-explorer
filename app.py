import base64
import csv
import datetime
import json
import os
import re
from pathlib import Path

import folium
import pika
import streamlit as st
from streamlit_folium import st_folium
from streamlit_js_eval import get_geolocation

from data_loader import load_and_check
from geo import haversine_km, nearest_neighbour_route
from route_road import road_distance
from truth_rag import ABSTAIN_MESSAGE, TruthRetriever, is_count_question

st.set_page_config(page_title="Pakistan Heritage Explorer", page_icon="🏛️", layout="wide")

BASE = Path(__file__).parent
ASSETS = BASE / "assets"
LOG_FILE = BASE / "data" / "question_log.csv"
RABBIT_HOST = os.environ.get("RABBITMQ_HOST", "localhost")
DISTANCE_PATTERN = re.compile(
    r"\b(distance|how far|far|away|km|kilomet\w*|minutes?|travel|drive|reach|nearest|near me|from me)\b",
    re.IGNORECASE,
)
PAGES = ["Home", "Explore", "Plan a day", "Ask", "About"]
GRADIENT = "linear-gradient(135deg, #0f3d3e, #1b6b5f 60%, #c9a227)"


def log_question(question, outcome, site_name=""):
    """Append one row per question: time, question, outcome, matched site."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    is_new = not LOG_FILE.exists()
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["time", "question", "outcome", "site"])
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds"),
                    question, outcome, site_name])


def publish_question(question, outcome, site_name=""):
    """Send the question to RabbitMQ. If the queue is unreachable, log directly."""
    event = {
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "question": question,
        "outcome": outcome,
        "site": site_name,
    }
    try:
        conn = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST, socket_timeout=2))
        ch = conn.channel()
        ch.queue_declare(queue="questions", durable=True)
        ch.basic_publish(
            exchange="",
            routing_key="questions",
            body=json.dumps(event),
            properties=pika.BasicProperties(delivery_mode=2),
        )
        conn.close()
    except Exception:
        log_question(question, outcome, site_name)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Inter:wght@400;500;600&display=swap');
html, body, [class*="css"], p, label, li, span, div {font-family: 'Inter', sans-serif;}
.stApp {background: #faf8f2; color: #1f2d2d;}
[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 1rem; max-width: 1280px;}
h1, h2, h3, h4 {font-family: 'Playfair Display', serif !important; color: #0f3d3e !important;}

section[data-testid="stSidebar"] {background: #f5f1e6;}
section[data-testid="stSidebar"] * {color: #1f2d2d !important;}

.topbar {display: flex; align-items: center; gap: .7rem; padding: .4rem 0 1rem 0;}
.logo {width: 46px; height: 46px; border-radius: 50%; background: #e0b354; display: flex;
  align-items: center; justify-content: center; font-size: 1.3rem;}
.brand {font-family: 'Playfair Display', serif; font-size: 1.5rem; color: #1f2d2d; font-weight: 600;}
.brand span {color: #c9a227;}

.hero {border-radius: 22px; min-height: 380px; padding: 3rem; margin-bottom: 1.4rem;
  display: flex; flex-direction: column; justify-content: center;
  background: GRADIENT_HERE; box-shadow: 0 12px 30px rgba(0,0,0,.14);}
.hero-band {background: #0f3d3e; border-radius: 0 0 22px 22px; padding: 1.8rem 2.2rem;
  margin: 0 0 1.4rem 0; box-shadow: 0 12px 30px rgba(0,0,0,.14);}
.kicker {color: #e0b354 !important; font-size: .85rem; font-weight: 700; letter-spacing: .12em;
  text-transform: uppercase; margin-bottom: .6rem;}
.hero h1, .hero-band h1 {color: #ffffff !important; font-size: 2.9rem; line-height: 1.1; margin: 0; max-width: 680px;}
.hero p, .hero-band p {color: #ffffff; font-size: 1.1rem; margin: .9rem 0 0 0; max-width: 640px; opacity: .95;}

.stButton button {border-radius: 12px !important; border: 1px solid #d9d2bd !important;
  background: #ffffff !important; color: #1f2d2d !important; font-weight: 600 !important;}
.stButton button[kind="primary"] {background: #c9a227 !important; border: none !important; color: #ffffff !important;}

.tile {border-radius: 14px; height: 150px; background: GRADIENT_HERE;
  display: flex; align-items: flex-end; padding: .7rem; color: #ffffff; font-weight: 600;}
.banner {border-radius: 18px; min-height: 240px; padding: 2rem; display: flex; flex-direction: column;
  justify-content: flex-end; margin: .6rem 0 1rem 0; background: GRADIENT_HERE;}
.banner h2 {color: #ffffff !important; margin: 0; font-size: 2.3rem;}
.banner p {color: #ffffff; margin: .3rem 0 0 0; opacity: .95;}

.rag-step {background: #ffffff; border: 1px solid #e7e1cf; border-top: 5px solid #c9a227;
  border-radius: 16px; padding: 1.1rem 1.2rem; height: 100%;}
.rag-step .num {color: #c9a227; font-weight: 700; font-size: .85rem; letter-spacing: .08em;}
.rag-step h4 {margin: .3rem 0 .4rem 0; font-size: 1.15rem;}
.rag-step p {margin: 0; font-size: .95rem; line-height: 1.5; color: #2b3a3a;}

.facts {display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin: .8rem 0 1.2rem 0;}
.fact {background: #ffffff; border: 1px solid #e7e1cf; border-radius: 14px; padding: .9rem 1rem;}
.fact small {color: #5d6b6b; text-transform: uppercase; letter-spacing: .05em; font-size: .75rem;}
.fact div {font-weight: 600; color: #0f3d3e; margin-top: .2rem;}

.card {background: #ffffff; border: 1px solid #e7e1cf; border-left: 6px solid #1b6b5f;
  border-radius: 16px; padding: 1rem 1.2rem; margin-bottom: 1rem;}
.card a {color: #1b6b5f !important; font-weight: 600; text-decoration: none;}
.travel {background: #e3f1ed; border-radius: 14px; padding: 1rem 1.2rem; margin: .8rem 0; color: #0f3d3e;}
.answer-head {background: #e3f1ed; border-radius: 14px; padding: .85rem 1.2rem; margin: 1rem 0; color: #0f3d3e;}
.refuse {background: #fdf1ee; border-left: 6px solid #c0392b; border-radius: 14px;
  padding: 1rem 1.3rem; margin: 1rem 0; color: #5a1f16;}
.evidence {font-style: italic; border-left: 3px solid #c9a227; padding-left: .8rem; margin: .4rem 0;}
</style>
""".replace("GRADIENT_HERE", GRADIENT)
st.markdown(CSS, unsafe_allow_html=True)


def local_photo(rel_path):
    """A photo saved in the assets folder, or None if it isn't there."""
    path = ASSETS / rel_path
    return path if path.exists() else None


def site_photo(site_id):
    return local_photo(f"sites/{site_id}.jpg") or local_photo(f"sites/{site_id}.png")


@st.cache_data
def img_tag(path, height_px, radius):
    """Embed a local photo directly in the page, so it always shows, with a fixed height."""
    path = Path(path)
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode()
    return (f"<img src='data:{mime};base64,{data}' style='width:100%;height:{height_px}px;"
            f"object-fit:cover;border-radius:{radius};display:block;margin:0'>")


@st.cache_resource
def load_app():
    df, problems = load_and_check()
    if problems:
        return df, None, problems
    return df, TruthRetriever(df), []


df, retriever, problems = load_app()
if problems:
    st.error(f"Dataset check failed: {problems}")
    st.stop()


def user_location():
    loc = get_geolocation()
    if loc and loc.get("coords"):
        return loc["coords"]["latitude"], loc["coords"]["longitude"]
    return None


def source_link(url):
    return f"<a href='{url}' target='_blank'>View source ↗</a>"


def go(page, site_name=None, question=None):
    st.session_state["page"] = page
    if site_name is not None:
        st.session_state["site_pick"] = site_name
    if question is not None:
        st.session_state["q"] = question


# ---------- Sidebar ----------
st.sidebar.markdown("## 🏛️ Heritage Explorer")
page = st.sidebar.radio("Go to", PAGES, key="page")
st.sidebar.markdown("---")
st.sidebar.caption(f"{len(df)} verified records · answers from Truth-RAG, with a source for every answer")


def topbar():
    st.markdown("<div class='topbar'><div class='logo'>🧭</div>"
                "<div class='brand'>Heritage Explorer <span>· Truth-RAG</span></div></div>",
                unsafe_allow_html=True)


def site_detail(row):
    photo = site_photo(row["site_id"])
    if photo:
        st.markdown(img_tag(photo, 260, "18px"), unsafe_allow_html=True)
        st.markdown(f"## {row['name']}")
    else:
        st.markdown(f"<div class='banner'><h2>{row['name']}</h2>"
                    f"<p>{row['city']}, {row['province']}</p></div>", unsafe_allow_html=True)
    st.caption(f"{row['city']}, {row['province']}")
    st.markdown(
        "<div class='facts'>"
        f"<div class='fact'><small>Period</small><div>{row['era']}</div></div>"
        f"<div class='fact'><small>Type</small><div>{row['site_type']}</div></div>"
        f"<div class='fact'><small>Province</small><div>{row['province']}</div></div>"
        f"<div class='fact'><small>Coordinates</small><div>{row['latitude']:.4f}, {row['longitude']:.4f}</div></div>"
        "</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='card'><h4>About this site</h4><p>{row['description']}</p>"
                f"{source_link(row['source_url'])}</div>", unsafe_allow_html=True)
    st.button(f"Ask about {row['name']}", on_click=go,
              args=("Ask", None, f"Where is {row['name']} and how old is it?"))


# ---------- Home ----------
def page_home():
    topbar()
    hero = local_photo("hero.jpg") or local_photo("hero.png")
    headline = "Discover the heritage that built a nation"
    intro = ("Forts, tombs and gardens from the Indus Valley to the Mughal era. "
             "Powered by <b>Truth-RAG</b>: every answer comes from a verified record, "
             "with its source, or the app says it cannot answer.")

    if hero:
        st.markdown(img_tag(hero, 380, "22px 22px 0 0"), unsafe_allow_html=True)
        st.markdown(
            "<div class='hero-band'><div class='kicker'>Truth-RAG · verified answers only</div>"
            f"<h1>{headline}</h1><p>{intro}</p></div>", unsafe_allow_html=True)
    else:
        st.markdown(
            "<div class='hero'><div class='kicker'>Truth-RAG · verified answers only</div>"
            f"<h1>{headline}</h1><p>{intro}</p></div>", unsafe_allow_html=True)

    b1, b2, _ = st.columns([1, 1, 3])
    b1.button("Begin your journey", type="primary", use_container_width=True,
              on_click=go, args=("Explore",))
    b2.button("Ask with Truth-RAG", use_container_width=True, on_click=go, args=("Ask",))

    st.markdown("### How Truth-RAG works")
    st.caption("A normal chatbot can invent facts. Truth-RAG only answers from the records we checked.")
    steps = [
        ("1", "Retrieve", "Your question is matched against every verified record, with spelling and wording tolerance."),
        ("2", "Ground", "The answer is built only from the matching record's own text and dates. Nothing else is added."),
        ("3", "Verify", "Each answer shows the exact sentence it came from, and the official source link."),
        ("4", "Refuse", "If the records cannot answer, the app says so instead of guessing. For example, ticket prices."),
    ]
    cols = st.columns(4)
    for col, (num, title, body) in zip(cols, steps):
        with col:
            st.markdown(f"<div class='rag-step'><div class='num'>STEP {num}</div>"
                        f"<h4>{title}</h4><p>{body}</p></div>", unsafe_allow_html=True)

    st.markdown("### Featured sites")
    cols = st.columns(5)
    for col, (_, r) in zip(cols, df.head(5).iterrows()):
        with col:
            photo = site_photo(r["site_id"])
            if photo:
                st.markdown(img_tag(photo, 150, "14px"), unsafe_allow_html=True)
                st.markdown(f"**{r['name']}**")
            else:
                st.markdown(f"<div class='tile'>{r['name']}</div>", unsafe_allow_html=True)
            st.button("Read more", key=f"read_{r['site_id']}", use_container_width=True,
                      on_click=go, args=("Explore", r["name"]))

    st.markdown("### What you can do here")
    c1, c2, c3 = st.columns(3)
    c1.markdown("<div class='card'><h4>Explore</h4><p>Read about each site, see it on a map, "
                "and sort by distance from you.</p></div>", unsafe_allow_html=True)
    c2.markdown("<div class='card'><h4>Plan a day</h4><p>Choose the sites you want to visit "
                "and get a route ordered to save travel.</p></div>", unsafe_allow_html=True)
    c3.markdown("<div class='card'><h4>Ask</h4><p>Ask where a site is, how old it is, or how "
                "far it is from you. Questions the records cannot answer are refused.</p></div>",
                unsafe_allow_html=True)


# ---------- Explore ----------
def page_explore():
    topbar()
    names = sorted(df["name"].tolist())
    st.markdown("### Read about a site")
    chosen = st.selectbox("Choose a site", ["Choose a site"] + names, key="site_pick")
    if chosen != "Choose a site":
        site_detail(df[df["name"] == chosen].iloc[0])
        st.markdown("---")

    st.markdown("### Map and all sites")
    here = None
    if st.toggle("Sort by distance from me"):
        here = user_location()
        if here is None:
            st.info("Allow location access in your browser to sort by distance.")

    c1, c2 = st.columns(2)
    provinces = sorted(df["province"].unique())
    types = sorted(df["site_type"].unique())
    chosen_p = c1.multiselect("Province", provinces, default=provinces)
    chosen_t = c2.multiselect("Type", types, default=types)
    view = df[df["province"].isin(chosen_p) & df["site_type"].isin(chosen_t)].copy()

    if here:
        view["km"] = [haversine_km(here[0], here[1], r["latitude"], r["longitude"])
                      for _, r in view.iterrows()]
        view = view.sort_values("km")
        st.caption("Distances on this page are straight-line. Ask a question for road distance.")

    m = folium.Map(location=[30.4, 69.3], zoom_start=5, tiles="OpenStreetMap")
    for _, r in view.iterrows():
        popup = f"<b>{r['name']}</b><br>{r['era']} · {r['site_type']}"
        folium.Marker([r["latitude"], r["longitude"]], tooltip=r["name"],
                      popup=folium.Popup(popup, max_width=260),
                      icon=folium.Icon(color="green", icon="university", prefix="fa")).add_to(m)
    if here:
        folium.Marker(here, tooltip="You are here",
                      icon=folium.Icon(color="red", icon="user", prefix="fa")).add_to(m)
    st_folium(m, height=460, use_container_width=True)

    cols = st.columns(2)
    for i, (_, r) in enumerate(view.iterrows()):
        dist = f" · {r['km']:.0f} km away" if here and "km" in r else ""
        with cols[i % 2]:
            st.markdown(f"<div class='card'><h4>{r['name']}</h4>"
                        f"<div>{r['city']}, {r['province']} · {r['era']} · {r['site_type']}{dist}</div>"
                        f"<div style='margin-top:.4rem'>{source_link(r['source_url'])}</div></div>",
                        unsafe_allow_html=True)


# ---------- Plan a day ----------
def page_plan():
    topbar()
    st.markdown("### Plan a day")
    names = df["name"].tolist()
    chosen = st.multiselect("Sites for your day", names, default=names[:4])
    if len(chosen) < 2:
        st.info("Choose at least two sites to build a route.")
        return
    sites = [df[df["name"] == n].iloc[0].to_dict() for n in chosen]
    route, total_km = nearest_neighbour_route(sites)
    st.caption(f"{len(route)} stops · about {total_km:.0f} km straight-line in total. "
               "Distances here are straight-line, not road distances.")

    pts = [[s["latitude"], s["longitude"]] for s in route]
    m = folium.Map(location=pts[0], zoom_start=7, tiles="OpenStreetMap")
    folium.PolyLine(pts, color="#c9a227", weight=4, dash_array="8").add_to(m)
    for i, s in enumerate(route, 1):
        folium.Marker([s["latitude"], s["longitude"]], tooltip=f"Stop {i}: {s['name']}",
                      icon=folium.Icon(color="darkgreen", icon="flag", prefix="fa")).add_to(m)
    st_folium(m, height=440, use_container_width=True)

    for i, s in enumerate(route, 1):
        leg = ""
        if i > 1:
            prev = route[i - 2]
            leg_km = haversine_km(prev["latitude"], prev["longitude"], s["latitude"], s["longitude"])
            leg = f" · {leg_km:.0f} km from previous stop"
        st.markdown(f"<div class='card'><h4>{i}. {s['name']}</h4>"
                    f"<div>{s['city']}, {s['province']}{leg}</div>"
                    f"{source_link(s['source_url'])}</div>", unsafe_allow_html=True)


# ---------- Ask ----------
def answer_distance(q):
    named, _ = retriever._named_match(q)
    if not named:
        st.markdown("<div class='refuse'><b>Which site?</b> Name the site, for example "
                    "'How far is Taxila from me?'</div>", unsafe_allow_html=True)
        return
    site = named[0]
    loc = user_location()
    if loc is None:
        st.info("Allow location access in your browser to measure from where you are. "
                "Your location is used for this answer only and is not stored.")
        return
    straight = haversine_km(loc[0], loc[1], site.latitude, site.longitude)
    road = road_distance(loc[0], loc[1], site.latitude, site.longitude)
    if road:
        body = (f"<b>By road:</b> about {road['km']:.1f} km, roughly {road['minutes']:.0f} "
                "minutes by car <small>(approximate, from OpenStreetMap routing)</small><br>")
    else:
        body = "<b>By road:</b> not available right now.<br>"
    body += f"<b>Straight line:</b> {straight:.1f} km."
    st.markdown(f"<div class='answer-head'><b>Answered</b> from the verified record for {site.name}</div>",
                unsafe_allow_html=True)
    st.markdown(f"<div class='card'><h4>{site.name}</h4><div>{site.city}, {site.province}</div>"
                f"<div class='travel'>{body}</div>{source_link(site.source_url)}</div>",
                unsafe_allow_html=True)


def page_ask():
    topbar()
    st.markdown("### Ask with Truth-RAG")
    st.caption("Every answer comes with its source. If the evidence isn't there, we say so.")
    examples = [
        "Where is Lahore Fort and how old is it?",
        "How far is Shalimar Gardens from me?",
        "How many forts are there in Punjab?",
        "What is the best pizza in Lahore?",
    ]
    cols = st.columns(len(examples))
    for c, ex in zip(cols, examples):
        c.button(ex, use_container_width=True, on_click=go, args=("Ask", None, ex))

    q = st.text_input("Your question", key="q", placeholder="e.g. How far is Taxila from me?")
    if not q.strip():
        st.info("Try an example above, or type your own question.")
        return

    if DISTANCE_PATTERN.search(q):
        publish_question(q, "distance")
        answer_distance(q)
        return

    if is_count_question(q):
        matches = retriever.count_matches(q)
        if not matches:
            publish_question(q, "refused")
            st.markdown(f"<div class='refuse'><b>Refused.</b> No site in the {len(df)}-record dataset "
                        "matches this question, so the app will not guess a number.</div>",
                        unsafe_allow_html=True)
            return
        publish_question(q, "count")
        st.markdown(f"<div class='answer-head'><b>{len(matches)}</b> site(s) in the {len(df)}-record "
                    "verified dataset match. This counts the dataset, not every site in Pakistan.</div>",
                    unsafe_allow_html=True)
        for s in matches:
            first = s.sentences[0] if s.sentences else ""
            st.markdown(f"<div class='card'><h4>{s.name}</h4><div>{s.province} · {s.era} · "
                        f"{s.site_type}</div><p>{first}</p>{source_link(s.source_url)}</div>",
                        unsafe_allow_html=True)
        return

    results = retriever.retrieve(q)
    cov = retriever.coverage(q, results)
    if not retriever.should_answer(q, results):
        publish_question(q, "refused")
        st.markdown(f"<div class='refuse'><b>Refused.</b> {ABSTAIN_MESSAGE}<br>"
                    f"<small>Only {cov:.0%} of the meaningful words in your question appear in the "
                    "closest record, so the app declines rather than guess.</small></div>",
                    unsafe_allow_html=True)
        return

    publish_question(q, "answered", results[0].site.name if results else "")
    st.markdown(f"<div class='answer-head'><b>Answered</b> from the verified dataset · "
                f"{cov:.0%} of your question's words matched</div>", unsafe_allow_html=True)
    for r in [x for x in results if x.score > 0]:
        st.markdown(f"<div class='card'><h4>{r.site.name}</h4><div>{r.site.province} · {r.site.era}</div>"
                    f"<div class='evidence'>“{r.evidence_sentence}”</div>"
                    f"{source_link(r.site.source_url)}</div>", unsafe_allow_html=True)


# ---------- About ----------
def page_about():
    topbar()
    st.markdown("### About this project")
    st.markdown("""
**What Truth-RAG is**
Retrieval-Augmented Generation finds relevant text, then writes an answer from it. Truth-RAG adds checks so every answer can be traced, verified, or refused.

**How an answer is produced**
1. **Province check.** If a question names a province, only sites in it are considered.
2. **Counting.** "How many" questions count every matching site in the dataset.
3. **Named sites.** A question naming a site is answered from that record, or refused if it asks for something the record does not contain.
4. **Distance.** Distance questions are measured from the visitor's own location, only when they allow it. Road figures are approximate, from OpenStreetMap routing.
5. **Evidence.** Each answer shows the matching sentence and its source.

**Known limits**
- Counts describe this dataset only, not every site in Pakistan.
- Road distances are approximate and can differ from Google Maps.
- Your location is used only for the answer you asked for, and it is not stored.
- Some dates come from Department of Archaeology records and Wikipedia, not UNESCO. Each source is recorded.

**Photo credits**
- Photos are to be credited with photographer and licence before public use. Until then, they are used for local demonstration only.
""")


if page == "Home":
    page_home()
elif page == "Explore":
    page_explore()
elif page == "Plan a day":
    page_plan()
elif page == "Ask":
    page_ask()
else:
    page_about()