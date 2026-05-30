import requests
from io import BytesIO

f = BytesIO(b'testimagebytes')
files = {'image': ('test.jpg', f, 'image/jpeg')}
try:
    r = requests.post('http://127.0.0.1:8000/api/v1/gatekeeper/face-auth/', files=files, timeout=10)
    print('STATUS', r.status_code)
    try:
        print('JSON:', r.json())
    except Exception:
        print('BODY:', r.text)
except Exception as e:
    print('ERROR:', e)
    raise
