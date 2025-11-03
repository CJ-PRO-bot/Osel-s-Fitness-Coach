# ScreenTimeCoach

Simple Flask app to track daily screen time with photo proof, weekly chart and insights.
Includes admin bulk backfill for a full week and optional admin weekly note, plus delayed submission tracking.

## Quick start (Windows PowerShell)

```
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# create folders for uploads (already included but safe to run)
mkdir uploads; mkdir uploads\photos; mkdir uploads\videos

python app.py
```

Open http://127.0.0.1:5000, register an account, then (optional) promote to admin:

```
python .\make_admin.py youremail@example.com
```

Tunnel with ngrok in another terminal:
```
ngrok http 5000
```
