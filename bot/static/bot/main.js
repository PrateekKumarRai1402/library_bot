const video = document.getElementById('video_preview');
const currentUserElement = document.getElementById('current_user');
const sessionInfoElement = document.getElementById('session_info');
const animeLog = document.getElementById('event_log');
const lastIsbn = document.getElementById('last_isbn');
const loanSummary = document.getElementById('loan_summary');
const securityAlert = document.getElementById('security_alert');
const btnFace = document.getElementById('btn_face');
const btnScan = document.getElementById('btn_scan');
const btnSignOut = document.getElementById('btn_signout');

const API_BASE = '/api/v1';
let currentStudentId = null;
let isProcessing = false;

async function initCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    video.srcObject = stream;
    appendLog('System', 'Camera stream initialized successfully.');
  } catch (error) {
    appendLog('System', 'Unable to start camera. Check permissions.');
    securityAlert.textContent = 'Camera not accessible. Please allow video permissions.';
  }
}

function appendLog(role, message) {
  const entry = document.createElement('div');
  entry.className = 'mb-3';
  entry.innerHTML = `<span class="text-slate-400">[${role}]</span> <span class="text-white">${message}</span>`;
  animeLog.prepend(entry);
}

async function captureImageBlob() {
  await waitForVideoReady();
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(2, video.videoWidth || 640);
  canvas.height = Math.max(2, video.videoHeight || 480);
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  // Some browsers may not support toBlob reliably; fallback to dataURL
  return await new Promise((resolve) => {
    if (canvas.toBlob) {
      canvas.toBlob((b) => {
        if (b) return resolve(b);
        try {
          const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
          const blob = dataURLtoBlob(dataUrl);
          resolve(blob);
        } catch (e) {
          resolve(null);
        }
      }, 'image/jpeg', 0.9);
    } else {
      try {
        const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
        const blob = dataURLtoBlob(dataUrl);
        resolve(blob);
      } catch (e) {
        resolve(null);
      }
    }
  });
}

function dataURLtoBlob(dataurl) {
  const arr = dataurl.split(',');
  const mime = arr[0].match(/:(.*?);/)[1];
  const bstr = atob(arr[1]);
  let n = bstr.length;
  const u8arr = new Uint8Array(n);
  while (n--) {
    u8arr[n] = bstr.charCodeAt(n);
  }
  return new Blob([u8arr], { type: mime });
}

async function waitForVideoReady(timeout = 1500) {
  const start = Date.now();
  while ((video.readyState < 2 || video.videoWidth === 0) && (Date.now() - start) < timeout) {
    await new Promise(r => setTimeout(r, 50));
  }
}

async function authenticateFace() {
  appendLog('Action', 'Capturing face image.');
  const blob = await captureImageBlob();
  const form = new FormData();
  form.append('image', blob, 'face.jpg');
  // Add request timeout to avoid indefinite hanging
  const controller = new AbortController();
  const timeoutMs = 10000; // 10 seconds
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetch(`${API_BASE}/gatekeeper/face-auth/`, {
      method: 'POST',
      body: form,
      signal: controller.signal,
    });
    clearTimeout(timeoutId);
  } catch (err) {
    clearTimeout(timeoutId);
    appendLog('Error', 'Face auth request failed or timed out.');
    securityAlert.textContent = 'Authentication timed out or failed.';
    speak('Authentication timed out or failed.');
    return;
  }

  let data;
  try {
    data = await response.json();
  } catch (err) {
    appendLog('Error', 'Invalid JSON response from server.');
    securityAlert.textContent = 'Server error during authentication.';
    speak('Server error during authentication.');
    return;
  }

  if (response.ok) {
    currentStudentId = data.student_id;
    currentUserElement.textContent = data.greeting;
    sessionInfoElement.textContent = data.session_status || 'Active session validated.';
    securityAlert.textContent = 'Authentication successful.';
    appendLog('Success', data.greeting);
    speak(data.greeting);
  } else {
    currentUserElement.textContent = 'Authentication failed';
    sessionInfoElement.textContent = '';
    securityAlert.textContent = data.error || 'Face authentication failed.';
    appendLog('Warning', data.error || 'Face authentication error.');
    speak(data.error || 'Face authentication failed.');
  }
}

async function scanIsbn() {
  if (!currentStudentId) {
    securityAlert.textContent = 'Please authenticate before scanning a book.';
    appendLog('Warning', 'Scan attempted without authentication.');
    return;
  }

  if (isProcessing) return;
  isProcessing = true;
  disableButtons(true);

  const blob = await captureImageBlob();
  if (!blob) {
    appendLog('Error', 'Failed to capture image for scan.');
    securityAlert.textContent = 'Camera capture failed.';
    speak('Camera capture failed.');
    isProcessing = false;
    disableButtons(false);
    return;
  }

  const form = new FormData();
  form.append('image', blob, 'scan.jpg');
  form.append('student_id', currentStudentId);
  // Add timeout to scanning request
  const controller = new AbortController();
  const timeoutMs = 10000;
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetch(`${API_BASE}/lending/checkout/`, {
      method: 'POST',
      body: form,
      signal: controller.signal,
    });
    clearTimeout(timeoutId);
  } catch (err) {
    clearTimeout(timeoutId);
    appendLog('Error', 'Barcode scan request failed or timed out.');
    securityAlert.textContent = 'Scan timed out or failed.';
    speak('Scan timed out or failed.');
    isProcessing = false;
    disableButtons(false);
    return;
  }

  let data;
  try {
    data = await response.json();
  } catch (err) {
    appendLog('Error', 'Invalid JSON in scan response.');
    securityAlert.textContent = 'Server error processing scan.';
    speak('Server error processing scan.');
    isProcessing = false;
    disableButtons(false);
    return;
  }

  if (response.ok) {
    lastIsbn.textContent = data.isbn;
    loanSummary.textContent = `${data.title} — ${data.shelf_location}. Return by ${data.due_date}.`;
    securityAlert.textContent = 'Checkout complete.';
    appendLog('Success', `Checked out ${data.title} (ISBN ${data.isbn}).`);
    speak(`Checked out ${data.title}. Due ${data.due_date}.`);
    isProcessing = false;
    disableButtons(false);
  } else {
    securityAlert.textContent = data.error || 'Unable to process checkout.';
    appendLog('Error', data.error || 'Checkout failed.');
    speak(data.error || 'Unable to process checkout.');
    isProcessing = false;
    disableButtons(false);
  }
}

function disableButtons(state) {
  btnFace.disabled = state;
  btnScan.disabled = state;
  btnSignOut.disabled = state;
}

function signOut() {
  currentStudentId = null;
  currentUserElement.textContent = 'Not signed in';
  sessionInfoElement.textContent = 'Session status will appear after face verification.';
  lastIsbn.textContent = '—';
  loanSummary.textContent = 'Book shelf location and due date display here.';
  securityAlert.textContent = 'Signed out successfully.';
  appendLog('System', 'User session reset.');
}

function speak(text) {
  if (!text || !('speechSynthesis' in window)) return;
  const utterance = new SpeechSynthesisUtterance(text);
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
}

btnFace.addEventListener('click', authenticateFace);
btnScan.addEventListener('click', scanIsbn);
btnSignOut.addEventListener('click', signOut);

initCamera();
