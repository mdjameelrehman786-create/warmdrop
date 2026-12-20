"""WarmDrop Streamlit app: donate warm clothing and coordinate pickups."""
from datetime import datetime
import streamlit as st
from dotenv import load_dotenv
from aws_services import WarmDropServices

load_dotenv()

st.set_page_config(page_title="WarmDrop | Share the warmth", page_icon="🧣", layout="wide")
st.markdown("""<style>.stApp{background:linear-gradient(145deg,#f5f8fc,#fffaf5)}.block-container{max-width:1180px;padding-top:2rem}.hero{padding:1.5rem 1.8rem;border-radius:18px;background:linear-gradient(115deg,#143b57,#287a82);color:white;margin-bottom:1rem}.hero h1{color:white;margin:0}.hero p{font-size:1.05rem;margin:.4rem 0 0;color:#e3f2f4}</style>""", unsafe_allow_html=True)

@st.cache_resource
def get_services() -> WarmDropServices:
    return WarmDropServices()

services = get_services()
with st.sidebar:
    st.markdown("## 🧣 WarmDrop")
    st.caption("Share the warmth, one pickup at a time.")
    st.success("● Live AWS Mode") if not services.demo else st.info("● Demo Mock Mode")
    st.markdown("Donations stay local. Pickups are coordinated by community volunteers and NGOs.")

st.markdown('<div class="hero"><h1>WarmDrop</h1><p>Give winter essentials a second life. Help warmth reach someone nearby.</p></div>', unsafe_allow_html=True)
donate_tab, pickup_tab = st.tabs(["🧥 Donate Clothes", "🤝 NGO / Volunteer Pickup"])

with donate_tab:
    st.subheader("Post a winter donation")
    st.write("Add a clear photo and pickup location so a local partner can find your items.")
    with st.form("donation_form", clear_on_submit=True):
        photo = st.file_uploader("Clothing photo (optional)", type=["png", "jpg", "jpeg", "webp"])
        detect = st.form_submit_button("✨ Auto-Detect Clothing with AWS Rekognition")
        if detect and photo:
            st.session_state["detected_category"] = services.detect_category(photo.getvalue())
            st.success(f"Suggested category: {st.session_state['detected_category']}")
        elif detect:
            st.warning("Upload a photo first, then select auto-detect.")
        categories = ["Jacket", "Coat", "Sweater", "Blanket", "Scarf", "Other clothing"]
        suggested = st.session_state.get("detected_category", "Jacket")
        c1, c2 = st.columns(2)
        with c1:
            category = st.selectbox("Item category", categories, index=categories.index(suggested) if suggested in categories else 0)
            size = st.selectbox("Size", ["One size", "XS", "S", "M", "L", "XL", "XXL", "Not sure"])
        with c2:
            condition = st.selectbox("Condition", ["Like new", "Good", "Gently used"])
            location = st.text_input("Drop-off / pickup location", placeholder="e.g. Cedar Hall lobby, front desk")
        notes = st.text_area("Notes for the pickup partner", placeholder="Quantity, access instructions, or best pickup times")
        submitted = st.form_submit_button("Post donation", type="primary", use_container_width=True)
        if submitted:
            if not location.strip():
                st.error("Please add a drop-off or pickup location.")
            else:
                try:
                    services.add_donation(category=category, size=size, condition=condition, location=location, notes=notes, image_bytes=photo.getvalue() if photo else None, image_name=photo.name if photo else "", content_type=photo.type if photo else "image/jpeg")
                    st.session_state.pop("detected_category", None)
                    st.success("Your donation is listed. Thank you for sharing the warmth!")
                except Exception as exc:
                    st.error(f"Could not save donation: {exc}")

with pickup_tab:
    st.subheader("Find a donation to pick up")
    donations = services.list_donations()
    total = len(donations)
    available = sum(row.get("status") == "Available" for row in donations)
    claimed = sum(row.get("status") == "Claimed" for row in donations)
    for col, label, value in zip(st.columns(3), ["Total Donations", "Available", "Claimed"], [total, available, claimed]):
        col.metric(label, value)
    st.divider()
    categories = sorted({row.get("category", "Other clothing") for row in donations})
    f1, f2, f3 = st.columns([1, 1, 1.4])
    with f1: category_filter = st.selectbox("Category", ["All categories"] + categories)
    with f2: status_filter = st.selectbox("Status", ["All statuses", "Available", "Claimed"])
    with f3: location_filter = st.text_input("Filter by location", placeholder="Campus, building, or neighborhood")
    results = [row for row in donations if (category_filter == "All categories" or row.get("category") == category_filter) and (status_filter == "All statuses" or row.get("status") == status_filter) and location_filter.strip().lower() in row.get("location", "").lower()]
    if not results: st.info("No donations match these filters. Try another location or category.")
    for row in results:
        with st.container(border=True):
            left, right = st.columns([4, 1])
            with left:
                st.markdown(f"### {row.get('category', 'Winter item')} · {row.get('size', 'Size not listed')}")
                st.markdown(f"**{row.get('condition', 'Condition not listed')}** · {row.get('status', 'Available')}  \n📍 {row.get('location', 'Location not listed')}")
                if row.get("notes"): st.caption(row["notes"])
                try: st.caption("Posted " + datetime.fromisoformat(row.get("created_at", "")).strftime("%b %d, %H:%M UTC"))
                except (ValueError, TypeError): pass
                if row.get("image_url"): st.caption(f"Photo stored at {row['image_url']}")
            with right:
                if row.get("status") == "Available":
                    if st.button("Claim Pickup", key=f"claim-{row['donation_id']}", type="primary", use_container_width=True):
                        try:
                            if services.claim_donation(row["donation_id"]):
                                st.success("Pickup claimed. Coordinate the handoff through your local program.")
                                st.rerun()
                            else: st.warning("This donation was just claimed. Refresh to see updates.")
                        except Exception as exc: st.error(f"Could not claim pickup: {exc}")
                else: st.button("Claimed", key=f"claimed-{row['donation_id']}", disabled=True, use_container_width=True)
    st.caption("Claims update listing status. Handoff details are coordinated through your local program.")
