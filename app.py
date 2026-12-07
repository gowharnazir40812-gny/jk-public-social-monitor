import streamlit as st
import requests
import pandas as pd
import xml.etree.ElementTree as ET
from urllib.parse import quote
from datetime import datetime, timedelta, timezone
import re

st.set_page_config(page_title="J&K Public Social Monitor", page_icon="🔎", layout="wide")
st.title("🔎 J&K Public Social Media & News Monitor")
st.caption("Publicly indexed sources only • Analyst review required • Prototype")

DEFAULT_TERMS = "Jammu and Kashmir, Kashmir, Srinagar, Jammu, Pulwama, Anantnag, Baramulla, Rajouri, Poonch"

with st.sidebar:
    st.header("Search controls")
    terms = st.text_area("Keywords (comma-separated)", DEFAULT_TERMS, height=110)
    days = st.selectbox("Look-back period", [1, 3, 7, 14], index=2)
    category = st.selectbox("Topic filter", ["All topics", "Politics", "Security", "Public order", "Media", "Religion", "Other"])
    max_items = st.slider("Maximum results", 10, 100, 40, 10)
    refresh = st.button("🔄 Search / Refresh", type="primary", use_container_width=True)

st.info(
    "Coverage is limited to publicly indexed news items. This is not a complete feed of X, "
    "Facebook, Instagram or YouTube. Do not treat criticism, political affiliation, religious "
    "identity or peaceful dissent as a security indicator."
)

def clean_html(value):
    return re.sub(r"<[^>]+>", " ", value or "").replace("&amp;", "&").strip()

@st.cache_data(ttl=600, show_spinner=False)
def fetch_google_news(query, days_back, limit):
    url = (
        "https://news.google.com/rss/search?q="
        + quote(query + f" when:{days_back}d")
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )
    response = requests.get(url, timeout=25, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    root = ET.fromstring(response.content)
    items = []
    for item in root.findall(".//item")[:limit]:
        items.append({
            "Published": item.findtext("pubDate", default=""),
            "Source": "Google News RSS",
            "Title": clean_html(item.findtext("title", default="")),
            "Summary": clean_html(item.findtext("description", default="")),
            "URL": item.findtext("link", default=""),
            "Platform": "Public news index",
        })
    return items

def classify_sentiment(text):
    t = (text or "").lower()
    positive = ["welcomed", "appreciated", "congratulated", "support", "development", "peaceful", "successful"]
    negative = ["condemned", "criticised", "criticized", "protest", "violence", "attack", "allegation", "opposed"]
    p = sum(word in t for word in positive)
    n = sum(word in t for word in negative)
    if p > n:
        return "Provisional positive"
    if n > p:
        return "Provisional negative"
    return "Neutral / unclear"

def classify_topic(text):
    t = (text or "").lower()
    if any(x in t for x in ["election", "assembly", "political party", "minister", "mla", "parliament", "government"]):
        return "Politics"
    if any(x in t for x in ["terror", "militant", "security", "army", "police", "attack", "encounter"]):
        return "Security"
    if any(x in t for x in ["protest", "strike", "shutdown", "law and order", "public order"]):
        return "Public order"
    if any(x in t for x in ["journalist", "media", "newspaper", "reporter"]):
        return "Media"
    if any(x in t for x in ["mosque", "cleric", "religious", "waqf", "imam"]):
        return "Religion"
    return "Other"

if refresh or "results" not in st.session_state:
    selected_terms = [term.strip() for term in terms.split(",") if term.strip()]
    if not selected_terms:
        st.warning("Enter at least one keyword.")
        st.session_state["results"] = pd.DataFrame()
    else:
        # One combined RSS request instead of many per-keyword requests.
        combined_query = " OR ".join(f'"{term}"' for term in selected_terms[:10])
        try:
            with st.spinner("Searching publicly indexed news…"):
                rows = fetch_google_news(combined_query, days, max_items)
            df = pd.DataFrame(rows)
            if not df.empty:
                df = df.drop_duplicates(subset=["URL"]).head(max_items)
                df["Topic"] = df["Title"].fillna("").apply(classify_topic)
                df["Provisional sentiment"] = df["Title"].fillna("").apply(classify_sentiment)
                df["Security relevance (analyst review)"] = "Not assessed"
                df["Verification status"] = "Unverified – check original source"
            st.session_state["results"] = df
            st.session_state["last_search"] = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        except requests.RequestException as exc:
            st.error(f"Google News RSS could not be reached: {exc}")
            st.session_state["results"] = pd.DataFrame()

df = st.session_state.get("results", pd.DataFrame())

if not df.empty:
    if category != "All topics":
        df = df[df["Topic"] == category]
    c1, c2, c3 = st.columns(3)
    c1.metric("Items displayed", len(df))
    c2.metric("Sources", df["Source"].nunique())
    c3.metric("Topics", df["Topic"].nunique())
    st.caption("Last successful search: " + st.session_state.get("last_search", "Not available"))
    st.dataframe(
        df[["Published", "Source", "Platform", "Title", "Topic", "Provisional sentiment",
            "Security relevance (analyst review)", "Verification status", "URL"]],
        use_container_width=True, hide_index=True
    )
    st.download_button(
        "⬇️ Export CSV", df.to_csv(index=False).encode("utf-8-sig"),
        file_name="jk_public_monitor_results.csv", mime="text/csv"
    )
else:
    st.warning("No results available yet. Tap Search / Refresh or try broader keywords.")

st.subheader("Analyst review")
st.write("- Open and verify the original source and publication time.")
st.write("- Separate direct quotations, reported claims and independently verified facts.")
st.write("- Record national-security/public-order relevance only where specific evidence supports it.")
st.write("- Do not infer intent or risk from political criticism, religion, identity or peaceful dissent.")

st.caption(
    "GDELT requests are temporarily disabled in this version to avoid repeated rate-limit errors. "
    "This prototype searches Google News RSS only; coverage is incomplete and may be delayed. "
    "Sentiment is a crude keyword indicator, not a reliable analytical conclusion."
)
