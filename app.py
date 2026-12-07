import streamlit as st
import streamlit.components.v1 as components
import requests
import re
from urllib.parse import quote, urlparse, parse_qs
from datetime import datetime

st.set_page_config(page_title="J&K Social Post Monitor", page_icon="📡", layout="wide")
st.title("📡 J&K Social Media Post Monitor")
st.caption("Facebook • X • Instagram | Public content only | Free prototype")

st.warning(
    "Important limitation: this free prototype does not automatically discover every new post "
    "from Facebook, X or Instagram. It displays public posts that you add by URL, using platform "
    "embeds where available. Automatic account/keyword discovery requires authorised platform "
    "APIs and permissions; X API access may incur charges."
)

if "posts" not in st.session_state:
    st.session_state.posts = []

def platform_for(url):
    host = urlparse(url).netloc.lower()
    if "facebook.com" in host or "fb.watch" in host:
        return "Facebook"
    if "instagram.com" in host:
        return "Instagram"
    if host.endswith("x.com") or "twitter.com" in host:
        return "X"
    return None

def valid_public_url(url):
    try:
        p = urlparse(url.strip())
        return p.scheme in ("http", "https") and platform_for(url) is not None
    except Exception:
        return False

def render_post(url, platform):
    if platform == "Instagram":
        clean = url.split("?")[0].rstrip("/")
        if not clean.endswith("/"):
            clean += "/"
        components.iframe(clean + "embed/", height=620, scrolling=True)
    elif platform == "Facebook":
        embed = "https://www.facebook.com/plugins/post.php?href=" + quote(url, safe="")
        components.iframe(embed, height=620, scrolling=True)
    elif platform == "X":
        # Official public X syndication endpoint; only renders when the post is publicly embeddable.
        try:
            response = requests.get(
                "https://publish.twitter.com/oembed",
                params={"url": url, "theme": "dark", "dnt": "true"},
                timeout=15,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            response.raise_for_status()
            html = response.json().get("html", "")
            if html:
                components.html(
                    html + '<script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>',
                    height=650, scrolling=True
                )
            else:
                st.info("X did not return an embeddable preview. Use the original post link.")
        except Exception:
            st.info("X preview is unavailable. The original post link remains available below.")

with st.sidebar:
    st.header("Add a public post")
    post_url = st.text_input("Paste Facebook, X or Instagram post URL", placeholder="https://...")
    note = st.text_input("Analyst note (optional)")
    if st.button("Add post to feed", type="primary", use_container_width=True):
        if not valid_public_url(post_url):
            st.error("Enter a valid public Facebook, X or Instagram post URL.")
        elif any(p["url"] == post_url.strip() for p in st.session_state.posts):
            st.info("This post is already in your feed.")
        else:
            st.session_state.posts.insert(0, {
                "url": post_url.strip(),
                "platform": platform_for(post_url),
                "note": note.strip(),
                "added": datetime.now().strftime("%d-%m-%Y %H:%M:%S")
            })
            st.success("Post added to this session's feed.")
    st.divider()
    st.subheader("Search / watchlist")
    st.text_area("Keywords and hashtags", placeholder="Enter terms to track, one per line")
    st.text_area("Public profile URLs", placeholder="Paste public profile URLs, one per line")
    st.caption("These fields are watchlist notes only in this free prototype; they do not trigger platform-wide searches.")

st.subheader("Live feed")
st.caption("Newest manually added post URLs appear first. Embeds may be blocked by the platform, account privacy settings, age/location restrictions or browser settings.")

if not st.session_state.posts:
    st.info("Your feed is empty. Add a public post URL from the sidebar to display its actual platform post.")
else:
    f1, f2 = st.columns([1, 2])
    with f1:
        platform_filter = st.selectbox("Platform", ["All", "Facebook", "X", "Instagram"])
    with f2:
        st.caption(f"{len(st.session_state.posts)} post(s) added in this session")
    visible = [p for p in st.session_state.posts if platform_filter == "All" or p["platform"] == platform_filter]
    for idx, post in enumerate(visible):
        with st.container(border=True):
            top1, top2 = st.columns([3, 1])
            with top1:
                st.markdown(f"**{post['platform']}** · Added {post['added']}")
            with top2:
                if st.button("Remove", key=f"remove_{idx}_{post['url']}"):
                    st.session_state.posts = [p for p in st.session_state.posts if p["url"] != post["url"]]
                    st.rerun()
            render_post(post["url"], post["platform"])
            st.markdown(f"[Open original post]({post['url']})")
            if post["note"]:
                st.caption("Analyst note: " + post["note"])

st.divider()
st.subheader("What this prototype can and cannot do")
c1, c2 = st.columns(2)
with c1:
    st.markdown("**Available now**")
    st.write("- Add public post URLs manually")
    st.write("- Display actual post embeds where platforms permit")
    st.write("- Filter the feed by platform")
    st.write("- Add analyst notes")
with c2:
    st.markdown("**Not available without authorised API access**")
    st.write("- Automatically discover all posts by profiles")
    st.write("- Platform-wide keyword/hashtag searches")
    st.write("- Guaranteed continuous polling of new posts")
    st.write("- Guaranteed access to every image, video or comment")

st.caption(
    "Use only publicly accessible content and authorised platform features. Do not enter passwords, "
    "session cookies, access tokens or confidential departmental information. Political criticism, "
    "religious identity, affiliation or peaceful dissent must not be treated as a security indicator."
)
