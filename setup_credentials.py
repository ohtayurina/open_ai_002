"""
Google Calendar OAuth トークン取得スクリプト。
初回のみローカルで実行し、表示された内容を .streamlit/secrets.toml に貼り付けてください。

使い方:
  1. Google Cloud Console で OAuth 2.0 クライアント ID（デスクトップアプリ）を作成
  2. credentials.json をこのファイルと同じ場所に置く
  3. python setup_credentials.py を実行
  4. ブラウザで認証 → トークンが表示される
"""

import json
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
creds: Credentials = flow.run_local_server(port=0)

print("\n" + "=" * 60)
print("以下を .streamlit/secrets.toml に追記してください")
print("=" * 60)
print("""
[google_credentials]
token         = "{token}"
refresh_token = "{refresh}"
token_uri     = "{uri}"
client_id     = "{cid}"
client_secret = "{secret}"
""".format(
    token=creds.token,
    refresh=creds.refresh_token,
    uri=creds.token_uri,
    cid=creds.client_id,
    secret=creds.client_secret,
))
