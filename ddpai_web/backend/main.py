from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests
import os

app = FastAPI()

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DASHCAM_IP = "193.168.0.1"
HEADERS = {
    "doi-lel": "1",
    "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 15; Pixel 7 Build/AD1A.230905.020)",
}
TIMEOUT = 5


def _dashcam_get(cmd: str, timeout: int = TIMEOUT) -> dict:
    """Send a command to the dashcam and return the JSON response."""
    url = f"http://{DASHCAM_IP}/vcam/cmd.cgi"
    response = requests.get(url, params={"cmd": cmd}, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


@app.get("/api/status")
def get_status():
    """Check if the dashcam is reachable."""
    try:
        data = _dashcam_get("G_DEV_TYPE", timeout=3)
        return {"status": "online", "details": data}
    except Exception:
        return {"status": "offline"}


@app.get("/api/info")
def get_info():
    """Get device information (model, SN, firmware, MAC, etc.)."""
    try:
        data = _dashcam_get("API_GetBaseInfo")
        return data
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to get device info: {str(e)}")


@app.get("/api/storage")
def get_storage():
    """Get SD card storage information."""
    try:
        data = _dashcam_get("API_GetStorageInfo")
        return data
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to get storage info: {str(e)}")


@app.get("/api/files")
def list_files():
    """Fetch the list of videos from the dashcam."""
    try:
        data = _dashcam_get("APP_PlaybackListReq", timeout=10)
        return data.get("file", [])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch files: {str(e)}")


@app.get("/api/events")
def list_events():
    """Fetch the list of event/collision recordings."""
    try:
        data = _dashcam_get("APP_EventListReq", timeout=10)
        return data.get("file", [])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch events: {str(e)}")


@app.get("/api/download/{filename:path}")
def get_download_url(filename: str):
    """Return a direct download URL for a dashcam file."""
    return {"url": f"http://{DASHCAM_IP}/{filename.lstrip('/')}"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
