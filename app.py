import folium
import streamlit as st
from streamlit_folium import st_folium
from streamlit_js_eval import get_geolocation

from data_loader import load_and_check
from geo import haversine_km, nearest_neighbour_route
from truth_rag import ABSTAIN_MESSAGE, TruthRetriever, is_count_question

st.set_page_config(page_title="Pakistan Heritage Explorer", page_icon="🏛️", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Inter:wght@400;500;600&display=swap');

.stApp {background: #faf8f2; color: #1f2d2d;}
[data-testid="stHeader"] {background: transparent;}
html, body, [class*="css"], p, label, li, span, div {font-family: 'Inter', sans-serif;}
.stApp, .stApp p, .stApp label, .stApp li, .stApp span, .stApp div {color: #1f2d2d;}
.stApp h2, .stApp h3, .stApp h4 {font-family: 'Playfair Display', serif !important; color: #0f3d3e !important;}

section[data-testid="stSidebar"] {background: #f5f1e6; border-right: 1px solid #e7e1cf;}
section[data-testid="stSidebar"] * {color: #1f2d2d !important;}
section[data-testid="stSidebar"] h2 {color: #0f3d3e !important;}

[data-baseweb="input"], [data-baseweb="select"] > div {background: #ffffff !important;}

.stButton button {
  background: #ffffff !important; border: 1px solid #d9d2bd !important;
  color: #1f2d2d !important; border-radius: 12px !important;
}
.stButton button p, .stButton button span, .stButton button div {color: #1f2d2d !important;}
.stButton button:hover {border-color: #1b6b5f !important; color: #0f3d3e !important;}

.block-container {padding-top: 1.2rem; max-width: 1280px;}

.hero {
  background: linear-gradient(120deg, #0f3d3e 0%, #1b6b5f 55%, #c9a227 100%);
  padding: 2.2rem 2.4rem; border-radius: 22px; margin-bottom: 1.6rem;
  box-shadow: 0 10px 30px rgba(15,61,62,.18);
}
.stApp .hero h1 {color: #ffffff !important; margin: 0; font-size: 2.4rem; font-weight: 700;
  font-family: 'Playfair Display', serif !important;}
.stApp .hero p {color: #ffffff !important; margin: .5rem 0 0 0; opacity: .95; font-size: 1.05rem;}

.stat {
  background: #ffffff; border: 1px solid #e7e1cf; border-radius: 16px;
  padding: 1.1rem 1rem; text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,.04);
}
.stat b {display: block; font-size: 1.9rem; color: #0f3d3e !important; font-family: 'Playfair Display', serif;}
.stat small {color: #5d6b6b !important; font-size: .85rem; text-transform: uppercase; letter-spacing: .06em;}

.card {
  background: #ffffff; border: 1px solid #e7e1cf; border-left: 6px solid #1b6b5f;
  border-radius: 16px; padding: 1.05rem 1.25rem; margin-bottom: 1rem;
  box-shadow: 0 2px 10px rgba(0,0,0,.04); transition: transform .15s ease, box-shadow .15s ease;
}
.card:hover {transform: translateY(-2px); box-shadow: 0 8px 22px rgba(0,0,0,.08);}
.card h4 {margin: 0 0 .25rem 0; color: #0f3d3e !important; font-size: 1.2rem;}
.card .meta {color: #5d6b6b !important; font-size: .9rem; margin-bottom: .45rem;}
.card .desc {color: #2b3a3a !important; font-size: .95rem; line-height: 1.5;}
.card .evidence {font-style: italic; color: #2b3a3a !important; line-height: 1.55;
  border-left: 3px solid #c9a227; padding-left: .8rem; margin: .4rem 0;}
.card a {color: #1b6b5f !important; font-weight: 600; text-decoration: none;}
.card a:hover {text-decoration: underline;}
.dist {display: inline-block; background: #e3f1ed; color: #0f3d3e !important; padding: 3px 11px;
      border-radius: 999px; font-size: .8rem; font-weight: 600; margin-left: 6px;}

.tag {display: inline-block; background: #f3ead2; color: #6b4f00 !important; padding: 3px 11px;
      border-radius: 999px; font-size: .78rem; margin-right: 6px; font-weight: 500;}
.tag.score {background: #e3f1ed; color: #0f3d3e !important;}

.answer-head {
  background: #e3f1ed; border-radius: 14px; padding: .85rem 1.2rem;
  margin: 1.2rem 0 .8rem 0; color: #0f3d3e !important; font-weight: 500;
}
.refuse {
  background: #fdf1ee; border-left: 6px solid #c0392b; border-radius: 14px;
  padding: 1.1rem 1.3rem; margin: 1.2rem 0; color: #5a1f16 !important;
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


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


def hero(title, subtitle):
    st.markdown(f"<div class='hero'><h1>{title}</h1><p>{subtitle}</p></div>",
                unsafe_allow_html=True)


def stat(label, value):
    return f"<div class='stat'><b>{value}</b><small>{label}</small></div>"


def source_link(url):
    return f"<a href='{url}' target='_blank'>View source ↗</a>"


def user_location():
    """Ask the browser for the visitor's position. Returns (lat, lon) or None."""
    loc = get_geolocation()
    if loc and loc.get("coords"):
        return loc["coords"]["latitude"], loc["coords"]["longitude"]
    return None


# ---------- Sidebar ----------
st.sidebar.markdown("## 🏛️ Heritage Explorer")
page = st.sidebar.radio("Go to", ["Explore", "Plan a day", "Ask", "About"])
st.sidebar.markdown("---")
st.sidebar.caption(f"{len(df)} verified records · every row has a source link")


# ---------- Explore ----------
def page_explore():
    hero("Explore Pakistan's heritage",
         "Verified sites from UNESCO and the Department of Archaeology and Museums.")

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

    s1, s2, s3 = st.columns(3)
    s1.markdown(stat("Sites shown", len(view)), unsafe_allow_html=True)
    s2.markdown(stat("Provinces", view["province"].nunique()), unsafe_allow_html=True)
    s3.markdown(stat("UNESCO inscribed", int(view["source_url"].str.contains("unesco").sum())),
                unsafe_allow_html=True)

    if here:
        view["km"] = [haversine_km(here[0], here[1], r["latitude"], r["longitude"])
                      for _, r in view.iterrows()]
        view = view.sort_values("km")

    st.markdown("")
    m = folium.Map(location=[30.4, 69.3], zoom_start=5, tiles="OpenStreetMap")
    for _, r in view.iterrows():
        popup = (f"<b>{r['name']}</b><br>{r['era']} · {r['site_type']}<br>"
                 f"<a href='{r['source_url']}' target='_blank'>Source</a>")
        folium.Marker(
            [r["latitude"], r["longitude"]],
            tooltip=r["name"],
            popup=folium.Popup(popup, max_width=260),
            icon=folium.Icon(color="green", icon="university", prefix="fa"),
        ).add_to(m)
    if here:
        folium.Marker(here, tooltip="You are here",
                      icon=folium.Icon(color="red", icon="user", prefix="fa")).add_to(m)
    st_folium(m, height=500, use_container_width=True)

    st.markdown("### Sites")
    cols = st.columns(2)
    for i, (_, r) in enumerate(view.iterrows()):
        dist = (f"<span class='dist'>{r['km']:.0f} km away</span>"
                if here and "km" in r else "")
        with cols[i % 2]:
            st.markdown(
                f"<div class='card'><h4>{r['name']}{dist}</h4>"
                f"<div class='meta'>{r['city']}, {r['province']} · {r['era']} · "
                f"{r['site_type']}</div>"
                f"<div class='desc'>{r['description'].split('. ')[0]}.</div>"
                f"<div style='margin-top:.5rem'>{source_link(r['source_url'])}</div></div>",
                unsafe_allow_html=True,
            )


# ---------- Plan a day ----------
def page_plan():
    hero("Plan a day",
         "Pick the sites you want to visit. We order them into a short route.")

    names = df["name"].tolist()
    chosen = st.multiselect("Sites for your day", names, default=names[:4])
    if len(chosen) < 2:
        st.info("Choose at least two sites to build a route.")
        return

    sites = [df[df["name"] == n].iloc[0].to_dict() for n in chosen]
    route, total_km = nearest_neighbour_route(sites)

    s1, s2, s3 = st.columns(3)
    s1.markdown(stat("Stops", len(route)), unsafe_allow_html=True)
    s2.markdown(stat("Straight-line distance", f"{total_km:.0f} km"), unsafe_allow_html=True)
    s3.markdown(stat("Start", route[0]["city"]), unsafe_allow_html=True)
    st.caption("Distances are straight-line, not road distances.")

    st.markdown("")
    pts = [[s["latitude"], s["longitude"]] for s in route]
    m = folium.Map(location=pts[0], zoom_start=7, tiles="OpenStreetMap")
    folium.PolyLine(pts, color="#c9a227", weight=4, dash_array="8").add_to(m)
    for i, s in enumerate(route, 1):
        folium.Marker(
            [s["latitude"], s["longitude"]],
            tooltip=f"Stop {i}: {s['name']}",
            icon=folium.Icon(color="darkgreen", icon="flag", prefix="fa"),
        ).add_to(m)
    st_folium(m, height=460, use_container_width=True)

    st.markdown("### Your route")
    for i, s in enumerate(route, 1):
        leg = ""
        if i > 1:
            prev = route[i - 2]
            leg_km = haversine_km(prev["latitude"], prev["longitude"],
                                  s["latitude"], s["longitude"])
            leg = f" · {leg_km:.0f} km from previous stop"
        st.markdown(
            f"<div class='card'><h4>{i}. {s['name']}</h4>"
            f"<div class='meta'>{s['city']}, {s['province']}{leg}</div>"
            f"{source_link(s['source_url'])}</div>",
            unsafe_allow_html=True,
        )


# ---------- Ask ----------
def page_ask():
    hero("Ask the heritage record",
         "Every answer comes with its source. If the evidence isn't there, we say so.")

    examples = [
        "Which Mughal forts are in Punjab?",
        "How many forts are there in Punjab?",
        "What is the best pizza in Lahore?",
    ]
    cols = st.columns(len(examples))
    for c, ex in zip(cols, examples):
        if c.button(ex, use_container_width=True):
            st.session_state["q"] = ex

    q = st.text_input("Your question", key="q",
                      placeholder="e.g. How many forts are there in Punjab?")
    if not q.strip():
        st.info("Try an example above, or type your own question.")
        return

    if is_count_question(q):
        matches = retriever.count_matches(q)
        if not matches:
            st.markdown(
                f"<div class='refuse'><b>Refused.</b> No site in the {len(df)}-record "
                f"dataset matches this question, so the app will not guess a number.</div>",
                unsafe_allow_html=True,
            )
            return
        st.markdown(
            f"<div class='answer-head'><b>{len(matches)}</b> site(s) in the {len(df)}-record "
            f"verified dataset match your question. This is a count of the dataset, "
            f"not of every site in Pakistan.</div>",
            unsafe_allow_html=True,
        )
        for s in matches:
            first = s.sentences[0] if s.sentences else ""
            st.markdown(
                f"<div class='card'><h4>{s.name}</h4>"
                f"<div class='meta'><span class='tag'>{s.province}</span>"
                f"<span class='tag'>{s.era}</span>"
                f"<span class='tag'>{s.site_type}</span></div>"
                f"<div class='desc'>{first}</div>"
                f"<div style='margin-top:.4rem'>{source_link(s.source_url)}</div></div>",
                unsafe_allow_html=True,
            )
        return

    results = retriever.retrieve(q)
    cov = retriever.coverage(q, results)

    if not retriever.should_answer(q, results):
        st.markdown(
            f"<div class='refuse'><b>Refused.</b> {ABSTAIN_MESSAGE}<br>"
            f"<small>Only {cov:.0%} of the meaningful words in your question appear in "
            f"the closest record, so the app declines rather than guess.</small></div>",
            unsafe_allow_html=True,
        )
        return

    shown = [r for r in results if r.score > 0]
    st.markdown(
        f"<div class='answer-head'><b>Answered</b> from the verified dataset · "
        f"{cov:.0%} of your question's words matched · {len(shown)} candidate sites</div>",
        unsafe_allow_html=True,
    )
    for r in shown:
        st.markdown(
            f"<div class='card'><h4>{r.site.name}</h4>"
            f"<div class='meta'><span class='tag'>{r.site.province}</span>"
            f"<span class='tag'>{r.site.era}</span>"
            f"<span class='tag score'>score {r.score:.2f}</span></div>"
            f"<div class='evidence'>“{r.evidence_sentence}”</div>"
            f"<div style='margin-top:.4rem'>{source_link(r.site.source_url)}</div></div>",
            unsafe_allow_html=True,
        )


# ---------- About ----------
def page_about():
    hero("About this project",
         "How the answers are produced, and what the system does not do.")
    st.markdown("""
### How an answer is produced
1. **Province check.** If your question names a province, only sites in it are considered.
2. **Counting.** "How many" questions count every matching site in the dataset.
3. **Named sites.** A question naming a site is answered from that record's own fields, or refused if it asks for something the record does not contain.
4. **Retrieval.** Other questions search each site as one record.
5. **Coverage check.** The answer is shown only if the question's meaningful words appear in the closest record.
6. **Evidence.** Each answer shows the sentence that best matches the question, and its source.

### What the data is
- 31 sites, each with an official or departmental source link and the date it was checked.
- Six UNESCO World Heritage Sites are included, and the rest come from the Department of Archaeology and Museums records.

### Known limits
- Counts are of this dataset only, not of every site in Pakistan.
- Ranking for general questions is not perfect.
- Route and distance figures are straight-line, not road distances.
- Your location is requested from the browser only when you choose "Sort by distance", and it is not stored.
- Some dates come from non-UNESCO records. Each is noted in the project README.
""")


if page == "Explore":
    page_explore()
elif page == "Plan a day":
    page_plan()
elif page == "Ask":
    page_ask()
else:
    page_about()