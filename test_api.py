import sys
sys.path.insert(0, r'c:\Users\lingb\Desktop\电商客服AI助手（新）')

import json
import urllib.request

url = 'http://localhost:5000/api/chat'
data = json.dumps({'session_id': None, 'message': '你好'}).encode()
req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        print(f"Status: {resp.status}")
        print(f"Headers: {resp.headers}")
        content = resp.read().decode('utf-8')
        print(f"Content: {content}")
except Exception as e:
    print(f"Error: {e}")
    if hasattr(e, 'code'):
        print(f"Code: {e.code}")
    if hasattr(e, 'read'):
        try:
            print(f"Response: {e.read().decode('utf-8')}")
        except:
            pass