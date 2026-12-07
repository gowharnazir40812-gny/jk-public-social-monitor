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
    run = st.button("🔄 Search / Refresh", type="primary", use_container_width=True)

st.info("Coverage is limited to items indexed by the selected public sources. This is not a complete feed of X, Facebook, Instagram or YouTube. Do not treat criticism, political affiliation, religious identity or peaceful dissent as a security indicator.")

def clean_html(s):
    return re.sub(r"<[^>]+>", " ", s or "").replace("&amp;", "&").strip()

def fetch_google_news(query, days_back, limit=50):
    url = "https://news.google.com/rss/search?q=" + quote(query + f" when:{days_back}d") + "&hl=en-IN&gl=IN&ceid=IN:en"
    out = []
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent":"Mozilla/5.0"})
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:limit]:
            out.append({
                "Published": item.findtext("pubDate", default=""),
                "Source": "Google News RSS",
                "Title": clean_html(item.findtext("title", default="")),
                "Summary": clean_html(item.findtext("description", default="")),
                "URL": item.findtext("link", default=""),
                "Platform": "Public news index"
            })
    except Exception as e:
        st.warning(f"Google News RSS could not be reached: {e}")
    return out

def fetch_gdelt(query, days_back, limit=50):
    start = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime("%Y%m%d%H%M%S")
    url = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {"query": query, "mode":"ArtList", "format":"json", "maxrecords":min(limit,250),
              "sort":"DateDesc", "startdatetime":start}
    out = []
    try:
        r = requests.get(url, params=params, timeout=25, headers={"User-Agent":"Mozilla/5.0"})
        r.raise_for_status()
        data = r.json()
        for a in data.get("articles", []):
            out.append({
                "Published": a.get("seendate",""),
                "Source": a.get("domain","GDELT"),
                "Title": a.get("title",""),
                "Summary": a.get("socialimage","") or a.get("sourcecountry",""),
                "URL": a.get("url",""),
                "Platform": "GDELT public news index"
            })
    except Exception as e:
        st.warning(f"GDELT could not be reached: {e}")
    return out

def classify_sentiment(text):
    t = (text or "").lower()
    pos = ["welcomed", "appreciated", "congratulated", "support", "development", "peaceful", "successful"]
    neg = ["condemned", "criticised", "criticized", "protest", "violence", "attack", "allegation", "opposed"]
    p, n = sum(w in t for w in pos), sum(w in t for w in neg)
    if p > n: return "Provisional positive"
    if n > p: return "Provisional negative"
    return "Neutral / unclear"

def topic(text):
    t=(text or "").lower()
    if any(x in t for x in ["election","assembly","political party","minister","mla","parliament","government"]): return "Politics"
    if any(x in t for x in ["terror","militant","security","army","police","attack","encounter"]): return "Security"
    if any(x in t for x in ["protest","strike","shutdown","law and order","public order"]): return "Public order"
    if any(x in t for x in ["journalist","media","newspaper","reporter"]): return "Media"
    if any(x in t for x in ["mosque","cleric","religious","waqf","imam"]): return "Religion"
    return "Other"

if run or "results" not in st.session_state:
    query_terms = [x.strip() for x in terms.split(",") if x.strip()]
    rows=[]
    if not query_terms:
        st.warning("Enter at least one keyword.")
    else:
        progress=st.progress(0)
        for i, term in enumerate(query_terms[:12]):
            rows += fetch_google_news(term, days, max_items)
            rows += fetch_gdelt(term, days, max_items)
            progress.progress((i+1)/min(len(query_terms),12))
        df=pd.DataFrame(rows)
        if not df.empty:
            df=df.drop_duplicates(subset=["URL"]).head(max_items*2)
            df["Topic"]=df["Title"].fillna("").apply(topic)
            df["Provisional sentiment"]=df["Title"].fillna("").apply(classify_sentiment)
            df["Security relevance (analyst review)"]="Not assessed"
            df["Verification status"]="Unverified – check original source"
        st.session_state["results"]=df

df=st.session_state.get("results", pd.DataFrame())
if df.empty:
    st.warning("No results loaded yet. Check your connection or try broader keywords.")
else:
    if category != "All topics":
        df=df[df["Topic"]==category]
    c1,c2,c3=st.columns(3)
    c1.metric("Items displayed", len(df))
    c2.metric("Sources", df["Source"].nunique())
    c3.metric("Topics", df["Topic"].nunique())
    st.dataframe(df[["Published","Source","Platform","Title","Topic","Provisional sentiment","Security relevance (analyst review)","Verification status","URL"]], use_container_width=True, hide_index=True)
    st.download_button("⬇️ Export CSV", df.to_csv(index=False).encode("utf-8-sig"),
                       file_name="jk_public_monitor_results.csv", mime="text/csv")
    st.subheader("Analyst review checklist")
    st.write("- Open and verify the original source and publication time.")
    st.write("- Separate direct quotations, reported claims and independently verified facts.")
    st.write("- Record national-security/public-order relevance only where specific evidence supports it.")
    st.write("- Do not infer intent or risk from political criticism, religion, identity or peaceful dissent.")

st.caption("Prototype only. Public-source indexing can be incomplete, delayed or inaccurate. No private-account access, credential collection or access-control bypass is performed.")
