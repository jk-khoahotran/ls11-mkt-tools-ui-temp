"""
Social Content Dashboard - Streamlit Frontend
"""

import streamlit as st
import requests
import pandas as pd
from io import BytesIO
import os

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

st.set_page_config(
    page_title="Social Content Dashboard",
    page_icon="🎬",
    layout="wide",
)

# ============================================
# Helper Functions
# ============================================


def fetch_all_content(limit: int = 50):
    """Fetch all social content from API"""
    try:
        response = requests.get(
            f"{API_BASE_URL}/social", params={"limit": limit}, timeout=10
        )
        response.raise_for_status()
        return response.json().get("items", [])
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch content: {e}")
        return []


def fetch_content_by_id(job_id: str):
    """Fetch single content details"""
    try:
        response = requests.get(f"{API_BASE_URL}/social/{job_id}", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch content: {e}")
        return None


def ingest_url(url: str):
    """Call ingest API"""
    try:
        response = requests.post(
            f"{API_BASE_URL}/social/ingest",
            json={"url": url},
            timeout=300,  # Long timeout for yt-dlp
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to ingest: {e}")
        return None


def transcribe_content(job_id: str):
    """Call transcribe API"""
    try:
        response = requests.post(
            f"{API_BASE_URL}/social/{job_id}/transcribe", timeout=60
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to transcribe: {e}")
        return None


def generate_script_stream(job_id: str):
    """Call generate-script API with streaming"""
    try:
        response = requests.post(
            f"{API_BASE_URL}/social/{job_id}/generate-script",
            stream=True,
            timeout=300,
        )
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
            if chunk:
                yield chunk
    except requests.exceptions.RequestException as e:
        yield f"Error: {e}"


# ============================================
# Main App & State Management
# ============================================

st.title("🎬 Social Content Dashboard")

# Initialize Session State
if "page" not in st.session_state:
    st.session_state["page"] = "📋 All Content"
if "selected_job_id" not in st.session_state:
    st.session_state["selected_job_id"] = ""
if "generating" not in st.session_state:
    st.session_state["generating"] = False

# Sidebar Navigation (Use state to control selection)
page_options = ["📋 All Content", "➕ Ingest New", "🔍 View Details"]
page = st.sidebar.radio(
    "Navigation",
    page_options,
    index=(
        page_options.index(st.session_state["page"])
        if st.session_state["page"] in page_options
        else 0
    ),
)

# Update page state if changed via sidebar
if page != st.session_state["page"]:
    st.session_state["page"] = page
    st.rerun()

# ============================================
# Page: All Content
# ============================================
if st.session_state["page"] == "📋 All Content":
    st.header("All Social Content")

    col_refresh, col_empty = st.columns([1, 5])
    with col_refresh:
        if st.button("🔄 Refresh"):
            st.rerun()

    contents = fetch_all_content()

    if not contents:
        st.info("No content found. Use 'Ingest New' to add content.")
    else:
        # Create DataFrame
        df_data = []
        for c in contents:
            df_data.append(
                {
                    "ID": c["id"][:8] + "...",
                    "Full ID": c["id"],
                    "Platform": c["platform"],
                    "Title": c.get("metadata", {}).get("title", "N/A")[:50],
                    "Status": c["conversion_status"],
                    "Has Transcript": "✅" if c.get("content_text") else "❌",
                    "Has Script": (
                        "✅"
                        if (c.get("enrichment") or {}).get("generated_script")
                        else "❌"
                    ),
                    "Created": c["created_at"],
                }
            )

        df = pd.DataFrame(df_data)

        # Show table
        st.dataframe(
            df[
                [
                    "Full ID",
                    "Platform",
                    "Title",
                    "Status",
                    "Has Transcript",
                    "Has Script",
                    "Created",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )

        # Select content
        st.subheader("Quick Actions")
        selected_id = st.selectbox(
            "Select a job to view details:",
            options=[c["Full ID"] for c in df_data],
            format_func=lambda x: f"{x[:8]}... - {next((c['Title'] for c in df_data if c['Full ID'] == x), 'N/A')}",
            key="list_selectbox",
        )

        if selected_id:
            col_det, col_copy = st.columns([1, 4])
            with col_det:
                if st.button("🔍 Open Details", key="btn_open_details"):
                    st.session_state["selected_job_id"] = selected_id
                    st.session_state["page"] = "🔍 View Details"
                    st.rerun()
            with col_copy:
                st.code(selected_id, language="text")

# ============================================
# Page: Ingest New
# ============================================
elif st.session_state["page"] == "➕ Ingest New":
    st.header("Ingest New Content")

    with st.form("ingest_form"):
        url = st.text_input("Enter YouTube/TikTok/Facebook URL:")
        submitted = st.form_submit_button("🚀 Ingest")

        if submitted and url:
            with st.spinner("Ingesting content (this may take a while)..."):
                result = ingest_url(url)
                if result:
                    st.success(f"✅ Ingested! Job ID: {result.get('job_id')}")
                    st.code(result.get("job_id"), language="text")
                    st.session_state["selected_job_id"] = result.get("job_id")

# ============================================
# Page: View Details
# ============================================
elif st.session_state["page"] == "🔍 View Details":
    st.header("Content Details")

    col_id_input, col_load_btn = st.columns([3, 1])
    with col_id_input:
        job_id = st.text_input(
            "Enter Job ID:", value=st.session_state.get("selected_job_id", "")
        )
    with col_load_btn:
        if st.button("🚀 Load Job"):
            st.session_state["selected_job_id"] = job_id
            st.rerun()

    if job_id:
        content = fetch_content_by_id(job_id)

        if content:
            # ID and Action Bar
            st.subheader(f"Job: {job_id[:8]}...")
            st.code(job_id, language="text")

            # Status Metrics
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Platform", content["platform"])
            col2.metric("Status", content["conversion_status"])
            col3.metric("Media Type", content["media_type"])

            enrichment = content.get("enrichment")
            if enrichment and enrichment.get("total_tokens"):
                col4.metric("AI Tokens", f"{enrichment.get('total_tokens'):,}")
            else:
                col4.metric("AI Tokens", "N/A")

            # Metadata
            st.subheader("📊 Metadata")
            metadata = content.get("metadata", {})
            st.write(f"**Title:** {metadata.get('title', 'N/A')}")
            st.write(f"**Author:** {metadata.get('author', 'N/A')}")
            duration = metadata.get("duration_seconds", 0)
            st.write(f"**Duration:** {duration//60}m {duration%60}s")

            if metadata.get("thumbnail_url"):
                st.image(metadata["thumbnail_url"], width=400)

            # Transcript Section
            st.subheader("📝 Transcript")
            transcript = content.get("content_text")

            if transcript:
                with st.expander("View Full Transcript", expanded=False):
                    st.text_area("Transcript Content", transcript, height=300)
            else:
                st.warning("No transcript available.")
                if st.button("📥 Start Transcription"):
                    with st.spinner("Extracting transcript..."):
                        result = transcribe_content(job_id)
                        if result:
                            st.success("Transcription complete!")
                            st.rerun()

            # AI Script Generation
            st.markdown("---")
            st.subheader("🤖 AI Marketing Script")

            saved_script = enrichment.get("generated_script") if enrichment else None

            if saved_script:
                # Show Token Information
                if enrichment:
                    cols = st.columns(3)
                    cols[0].caption(
                        f"Prompt Tokens: {enrichment.get('prompt_tokens', 0)}"
                    )
                    cols[1].caption(
                        f"Candidate Tokens: {enrichment.get('candidate_tokens', 0)}"
                    )
                    cols[2].caption(f"Total: {enrichment.get('total_tokens', 0)}")

                st.success("✅ Script available")
                st.markdown(saved_script)

                # Export & Re-generate
                col_exp, col_regen = st.columns([1, 1])
                with col_exp:
                    st.download_button(
                        label="📄 Download Script (.md)",
                        data=saved_script,
                        file_name=f"script_{job_id[:8]}.md",
                        mime="text/markdown",
                    )
                with col_regen:
                    if st.button("🔄 Re-generate (Overwrite)"):
                        st.session_state["generating"] = True
                        st.rerun()
            else:
                st.info("No script generated yet for this content.")
                if st.button("✨ Generate Marketing Script"):
                    st.session_state["generating"] = True
                    st.rerun()

            # Streaming Generation Logic
            if st.session_state.get("generating"):
                st.markdown("---")
                st.markdown("### ⚡ AI is writing...")
                script_placeholder = st.empty()
                full_script = ""

                for result in generate_script_stream(job_id):
                    # In streaming mode, chunks might be plain strings or objects depending on backend
                    if "Error" in result:
                        st.error(result)
                        break
                    full_script += result
                    script_placeholder.markdown(full_script)

                if full_script and "Error" not in full_script:
                    st.success("🎉 Script completed and saved to Firestore!")
                    st.session_state["generating"] = False
                    st.rerun()

# Footer
st.sidebar.markdown("---")
st.sidebar.caption("Social Content Tool v1.1")
if st.sidebar.button("🗑️ Clear Cache"):
    st.session_state.clear()
    st.rerun()
