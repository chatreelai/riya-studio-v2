from google_auth_oauthlib.flow import Flow
import os

SCOPES = [
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

CLIENT_SECRETS_FILE = "client_secret.json"


import os

def get_flow():

    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

    flow = Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES
    )

    flow.redirect_uri = "http://127.0.0.1:5000/oauth2callback"

    return flow