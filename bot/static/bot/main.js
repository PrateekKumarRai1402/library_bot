const video = document.getElementById('video_preview');
const status = document.getElementById('status');
const chat = document.getElementById('chat');
const input = document.getElementById('chat_input');
const sendBtn = document.getElementById('send_btn');
const btnFace = document.getElementById('btn_face');
const btnScan = document.getElementById('btn_scan');
const btnVoice = document.getElementById('btn_voice');
const lastIsbn = document.getElementById('last_isbn');

let currentUser = null;

async function initCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    video.srcObject = stream;
    status.innerText = 'Camera ready';
  } catch (e) {
    status.innerText = 'Camera not accessible';
  }
}

function appendMsg(who, text) {
  const el = document.createElement('div');
  el.className = who === 'user' ? 'msg-user' : 'msg-bot';
  el.innerText = (who === 'user' ? 'You: ' : 'Bot: ') + text;
  chat.appendChild(el);
  chat.scrollTop = chat.scrollHeight;
}

async function captureImageBlob() {
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  return await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9));
}

btnFace.addEventListener('click', async () => {
  status.innerText = 'Capturing for face auth...';
  const blob = await captureImageBlob();
  const form = new FormData();
  form.append('image', blob, 'face.jpg');
  const res = await fetch('/api/face_auth/', { method: 'POST', body: form });
  const data = await res.json();
  if (data.name) {
    currentUser = data.name;
    appendMsg('bot', `Welcome, ${data.name}`);
    status.innerText = `Logged in as ${data.name}`;
    speak(`Welcome, ${data.name}`);
  } else {
    appendMsg('bot', 'Face not recognised');
    status.innerText = 'Face not recognised';
    speak('Sorry, I could not recognise your face.');
  }
});

btnScan.addEventListener('click', async () => {
  status.innerText = 'Scanning barcode...';
  const blob = await captureImageBlob();
  const form = new FormData();
  form.append('image', blob, 'scan.jpg');
  const res = await fetch('/api/barcode_scan/', { method: 'POST', body: form });
  const data = await res.json();
  if (data.isbn) {
    lastIsbn.innerText = data.isbn;
    appendMsg('bot', `Scanned ISBN: ${data.isbn}`);
    status.innerText = `ISBN ${data.isbn}`;
    speak(`Scanned ISBN ${data.isbn}`);
  } else {
    appendMsg('bot', 'No barcode found');
    status.innerText = 'No barcode found';
    speak('No barcode found. Try again.');
  }
});

sendBtn.addEventListener('click', async () => {
  const text = input.value.trim();
  if (!text) return;
  appendMsg('user', text);
  input.value = '';
  const payload = { message: text, user: currentUser };
  const res = await fetch('/api/chat/', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload) });
  const data = await res.json();
  appendMsg('bot', data.reply || 'No reply');
  speak(data.reply || 'No reply');
});

btnVoice.addEventListener('click', async () => {
  if (!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
    alert('SpeechRecognition not supported in this browser.');
    return;
  }
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const rec = new SpeechRecognition();
  rec.lang = 'en-US';
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.start();
  status.innerText = 'Listening...';
  rec.onresult = (ev) => {
    const t = ev.results[0][0].transcript;
    appendMsg('user', t);
    input.value = t;
    sendBtn.click();
  };
  rec.onend = () => { status.innerText = 'Idle'; };
});

function speak(text) {
  if (!text) return;
  if ('speechSynthesis' in window) {
    const u = new SpeechSynthesisUtterance(text);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }
}

initCamera();
