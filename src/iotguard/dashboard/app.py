"""IoTGuard dashboard (Streamlit, dark SOC theme).

    python -m streamlit run src/iotguard/dashboard/app.py --server.address 127.0.0.1
(normally started by the launcher: python -m iotguard.testbed.launcher start --mode sim)

Pages: Live Security Monitor · Offline Experiments · Event History. Read-only: the dashboard never
writes to the database; the only action it can take is asking the local simulator service (simulation
mode) to start one bounded scenario.
"""

import streamlit as st

from iotguard.dashboard import history, live, offline

st.set_page_config(page_title="IoTGuard", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
  .block-container {padding-top: 2.2rem; max-width: 1500px}
  [data-testid="stMetricValue"] {font-size: 1.5rem}
  [data-testid="stSidebar"] {border-right: 1px solid #30363d}
</style>""", unsafe_allow_html=True)
with st.sidebar:
    st.markdown("### 🛡️ IoTGuard")
    st.caption("MQTT behavioural monitoring at the subscriber (application layer) — not packet-level intrusion detection.")

pages = [st.Page(live.render, title="Live Security Monitor", icon="📡", url_path="live", default=True),
         st.Page(offline.render, title="Offline Experiments", icon="📊", url_path="offline"),
         st.Page(history.render, title="Event History", icon="🗂️", url_path="history")]
st.navigation(pages).run()
