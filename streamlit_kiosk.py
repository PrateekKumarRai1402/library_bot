import io
from datetime import datetime

import streamlit as st
import requests

BACKEND_URL = st.secrets.get('backend_url', 'http://127.0.0.1:8000')

st.set_page_config(
    page_title='Face Recognition Library Kiosk',
    page_icon='📚',
    layout='wide',
)

st.markdown(
    """
    <style>
      body { background-color: #020617; color: #eceef7; }
      .stApp { background: linear-gradient(180deg, #071025 0%, #0f172a 100%); }
      .block-container { padding: 1.5rem 2rem 2rem; }
      .status-card { border: 1px solid rgba(148,163,184,.18); border-radius: 1rem; padding: 1rem; background: rgba(15,23,42,.82); box-shadow: 0 20px 45px rgba(15,23,42,.35); }
      .terminal-card { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, Liberation Mono, monospace; color: #d6deeb; }
      .button-text { text-transform: none; }
      .status-pill { display: inline-flex; align-items: center; gap: .5rem; padding: .45rem .85rem; border-radius: 999px; background: rgba(56,189,248,.16); color: #cfe8ff; font-size: .95rem; }
      .instructions { color: #94a3b8; }
      .highlight { color: #38bdf8; }
    </style>
    """,
    unsafe_allow_html=True,
)

if 'student_id' not in st.session_state:
    st.session_state.student_id = None
if 'greeting' not in st.session_state:
    st.session_state.greeting = ''
if 'scan_result' not in st.session_state:
    st.session_state.scan_result = ''
if 'checkout_confirm' not in st.session_state:
    st.session_state.checkout_confirm = ''
if 'session_message' not in st.session_state:
    st.session_state.session_message = ''

st.title('📚 Face Recognition Digital Librarian Kiosk')
st.markdown('A secure autonomous kiosk interface for face login, barcode checkout, and library session validation.')

left, right = st.columns([2, 1])

with right:
    backend_input = st.text_input('Backend URL', BACKEND_URL)
    if backend_input and backend_input != BACKEND_URL:
        BACKEND_URL = backend_input.strip().rstrip('/')

    st.markdown('## Status Panel')
    st.markdown(f'<div class="status-card"><div class="status-pill">{st.session_state.session_message or "Ready for user authentication"}</div></div>', unsafe_allow_html=True)
    st.markdown('### Current User')
    st.write(st.session_state.greeting or 'Not yet authenticated')
    st.markdown('### Last Checkout')
    st.write(st.session_state.checkout_confirm or 'No active transaction yet')

with left:
    st.markdown('## Step 1: Face Authentication')
    camera_image = st.camera_input('Look into the camera to authenticate', key='camera')
    if st.button('Authenticate Face'):
        if not camera_image:
            st.error('Capture a live photo from the camera before authenticating.')
        else:
            with st.spinner('Verifying face, please hold still...'):
                files = {'image': ('face.jpg', camera_image.getvalue(), 'image/jpeg')}
                response = requests.post(f'{BACKEND_URL}/api/v1/gatekeeper/face-auth/', files=files)
                if response.status_code == 200:
                    data = response.json()
                    st.session_state.student_id = data.get('student_id')
                    st.session_state.greeting = data.get('greeting', '')
                    st.session_state.session_message = data.get('session_status', '')
                    st.success(data.get('greeting', 'Authenticated successfully.'))
                else:
                    error = response.json().get('error', 'Authentication failed.')
                    st.error(error)

    st.markdown('## Step 2: Scan Book ISBN')
    scan_button = st.button('Scan Book Barcode')
    if scan_button:
        if not st.session_state.student_id:
            st.warning('Please authenticate with your face first.')
        elif not camera_image:
            st.error('Capture a live photo from the camera before scanning the barcode.')
        else:
            with st.spinner('Scanning barcode and processing loan...'):
                files = {'image': ('scan.jpg', camera_image.getvalue(), 'image/jpeg')}
                payload = {'student_id': st.session_state.student_id}
                response = requests.post(f'{BACKEND_URL}/api/v1/lending/checkout/', data=payload, files=files)
                if response.status_code == 200:
                    data = response.json()
                    st.session_state.checkout_confirm = (
                        f"{data['message']} Due on {data['due_date']} at {data['shelf_location']}"
                    )
                    st.success(st.session_state.checkout_confirm)
                else:
                    error = response.json().get('error', 'Unable to process checkout.')
                    st.error(error)

    if st.button('Reset Session'):
        st.session_state.student_id = None
        st.session_state.greeting = ''
        st.session_state.checkout_confirm = ''
        st.info('Session cleared. Ready for next patron.')

st.markdown('---')
st.markdown('### Helpful Notes')
st.markdown(
    '<ul class="instructions"><li>Use a clear frontal face view.</li><li>Hold the ISBN barcode steady in the camera field.</li><li>The kiosk enforces a 14-day loan return window.</li><li>Active sessions are validated against school timeframe rules.</li></ul>',
    unsafe_allow_html=True,
)
