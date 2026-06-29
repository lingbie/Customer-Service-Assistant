import sys
sys.path.insert(0, r'c:\Users\lingb\Desktop\电商客服AI助手（新）')

import os
os.environ.pop('http_proxy', None)
os.environ.pop('https_proxy', None)
os.environ.pop('ALL_PROXY', None)
os.environ.pop('all_proxy', None)

from core import chat_completion
result = chat_completion([{'role': 'system', 'content': '你是一个友好的助手'}, {'role': 'user', 'content': '你好'}], {}, stream=False)
print(result)