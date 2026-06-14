import requests

base = 'http://localhost:8001/api'

# 注册
r = requests.post(f'{base}/auth/register', json={'username': 'testuser2', 'email': 'test2@test.com', 'password': 'test123456'})
print('REGISTER:', r.status_code, r.text[:200])

# 登录
r = requests.post(f'{base}/auth/login', json={'username': 'testuser2', 'password': 'test123456'})
print('LOGIN:', r.status_code, r.text[:200])
data = r.json()
token = data.get('access_token', '')
print('TOKEN:', token[:50] + '...' if token else 'NO TOKEN')

# 获取会话列表（带 token）
r = requests.get(f'{base}/conversations', headers={'Authorization': f'Bearer {token}'}, params={'include_archived': 'true', 'page_size': 100})
print('GET CONV:', r.status_code, r.text[:500])
