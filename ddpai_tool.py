#!/usr/bin/env python3
"""
DDPAI Dashcam CLI Tool
Interact with DDPAI dashcams over Wi-Fi. Tested with firmware v8.2.1.

Usage:
    python ddpai_tool.py info
    python ddpai_tool.py storage
    python ddpai_tool.py list [--rear] [--page N] [--count N]
    python ddpai_tool.py events [--rear]
    python ddpai_tool.py snapshot [-o FILE]
    python ddpai_tool.py live [--rear]
    python ddpai_tool.py download <filename> [-o DIR]
    python ddpai_tool.py download-all [-o DIR] [--rear]
    python ddpai_tool.py reboot
    python ddpai_tool.py raw <cmd> [--params KEY=VAL ...]
"""

import requests
import json
import os
import sys
import argparse
import shutil
import time
import logging
from datetime import datetime

# ─── Logging ─────────────────────────────────────────────────────────────────

logger = logging.getLogger("ddpai")

def setup_logging(debug=False):
    """Configure logging. In debug mode, show timestamped DEBUG lines to stderr."""
    level = logging.DEBUG if debug else logging.WARNING
    handler = logging.StreamHandler(sys.stderr)
    if debug:
        fmt = "%(asctime)s [%(levelname)s] %(funcName)s: %(message)s"
    else:
        fmt = "[%(levelname)s] %(message)s"
    handler.setFormatter(logging.Formatter(fmt, datefmt="%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(level)

# ─── Defaults ────────────────────────────────────────────────────────────────

DEFAULT_IP = "193.168.0.1"

HEADERS = {
    "doi-lel": "1",
    "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 15; Pixel 7 Build/AD1A.230905.020)",
    "Accept-Encoding": "gzip",
}

TIMEOUT = 10

# ─── ANSI Colors ─────────────────────────────────────────────────────────────

class C:
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    CYAN    = "\033[36m"
    RED     = "\033[31m"
    MAGENTA = "\033[35m"
    RESET   = "\033[0m"

    @staticmethod
    def disable():
        for attr in ("BOLD", "DIM", "GREEN", "YELLOW", "CYAN", "RED", "MAGENTA", "RESET"):
            setattr(C, attr, "")

# ─── Helpers ─────────────────────────────────────────────────────────────────

def api_url(ip):
    return f"http://{ip}/vcam/cmd.cgi"

def api_call(ip, cmd, extra_params=None, timeout=TIMEOUT):
    """Send an API command and return the parsed JSON response."""
    params = {"cmd": cmd}
    if extra_params:
        params.update(extra_params)

    url = api_url(ip)
    logger.debug("API request: GET %s  params=%s  timeout=%ds", url, params, timeout)
    t0 = time.monotonic()

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
        elapsed = time.monotonic() - t0
        logger.debug("API response: HTTP %d  size=%d bytes  elapsed=%.3fs",
                     resp.status_code, len(resp.content), elapsed)
        resp.raise_for_status()
        data = resp.json()
        logger.debug("API parsed JSON: %s", json.dumps(data, indent=2))
        return data
    except requests.exceptions.ConnectTimeout:
        logger.debug("Connection timed out after %.3fs to %s", time.monotonic() - t0, ip)
        print(f"{C.RED}✗ Connection timed out.{C.RESET} Is the dashcam Wi-Fi connected?")
        print(f"  Expected IP: {C.BOLD}{ip}{C.RESET}")
        sys.exit(1)
    except requests.exceptions.ConnectionError as e:
        logger.debug("Connection error to %s: %s", ip, e)
        print(f"{C.RED}✗ Connection refused.{C.RESET} Cannot reach {ip}.")
        print(f"  Make sure you're connected to the dashcam's Wi-Fi (DDPAI_XXXX).")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        logger.debug("HTTP error: %s", e)
        print(f"{C.RED}✗ HTTP error:{C.RESET} {e}")
        sys.exit(1)
    except json.JSONDecodeError:
        logger.debug("Invalid JSON response (first 500 chars): %s", resp.text[:500])
        print(f"{C.RED}✗ Invalid JSON response from dashcam.{C.RESET}")
        print(f"  Raw response: {resp.text[:200]}")
        sys.exit(1)

def human_size(nbytes):
    """Convert bytes to human-readable size string."""
    if nbytes is None:
        return "N/A"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(nbytes) < 1024:
            return f"{nbytes:.1f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} PB"

def human_duration(seconds):
    """Convert seconds to mm:ss or hh:mm:ss."""
    if seconds is None or seconds < 0:
        return "N/A"
    seconds = int(seconds)
    if seconds >= 3600:
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
    return f"{seconds // 60}:{seconds % 60:02d}"

def print_header(title):
    print(f"\n{C.BOLD}{C.CYAN}── {title} ──{C.RESET}")

def print_kv(key, value, indent=2):
    print(f"{' ' * indent}{C.DIM}{key}:{C.RESET} {C.BOLD}{value}{C.RESET}")

def progress_bar(current, total, width=40):
    """Render an inline progress bar string."""
    pct = current / total if total else 0
    filled = int(width * pct)
    bar = "█" * filled + "░" * (width - filled)
    return f"\r  {C.CYAN}{bar}{C.RESET} {pct*100:5.1f}% ({human_size(current)}/{human_size(total)})"

# ─── Subcommands ─────────────────────────────────────────────────────────────

def cmd_info(args):
    """Show device information (model, SN, firmware, MAC, etc.)."""
    logger.debug("cmd_info called with ip=%s", args.ip)
    print_header("Device Info")

    data = api_call(args.ip, "API_GetBaseInfo")
    info = data.get("data", data)
    logger.debug("BaseInfo raw data type=%s", type(info).__name__)
    if isinstance(info, str):
        try:
            info = json.loads(info)
        except json.JSONDecodeError:
            logger.debug("Failed to parse info string as JSON, using raw data")
            info = data

    fields = [
        ("Model",       "model"),
        ("Serial No.",   "sn"),
        ("UUID",        "uuid"),
        ("MAC Address", "macaddr"),
        ("Firmware",    "version"),
        ("App Func",    "app_func"),
    ]
    for label, key in fields:
        val = info.get(key, "N/A")
        print_kv(label, val)

    # Also try G_DEV_TYPE for additional info
    logger.debug("Fetching G_DEV_TYPE for additional info")
    data2 = api_call(args.ip, "G_DEV_TYPE")
    if data2:
        print()
        extra = data2.get("data", data2)
        logger.debug("G_DEV_TYPE extra data type=%s", type(extra).__name__)
        if isinstance(extra, str):
            try:
                extra = json.loads(extra)
            except json.JSONDecodeError:
                extra = data2
        if isinstance(extra, dict):
            for key, val in extra.items():
                if key not in ("data",):
                    print_kv(key, val)
        else:
            # Print all top-level keys
            for key, val in data2.items():
                print_kv(key, val)


def _try_config_cgi_storage(ip):
    """Try the Config.cgi endpoint used by NVT/MStar-based firmware.
    Returns a dict of parsed key-value pairs, or None on failure.
    URL: /vcam/Config.cgi?action=get&property=Camera.Menu.SD0.*
    Response format is key=value per line (not JSON).
    """
    url = f"http://{ip}/vcam/Config.cgi"
    params = {"action": "get", "property": "Camera.Menu.SD0.*"}
    logger.debug("Config.cgi request: GET %s  params=%s", url, params)

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        logger.debug("Config.cgi response: HTTP %d  size=%d bytes", resp.status_code, len(resp.content))
        resp.raise_for_status()
        text = resp.text.strip()
        logger.debug("Config.cgi body:\n%s", text)

        if not text:
            return None

        # Parse key=value lines  (e.g. "Camera.Menu.SD0.total=119168")
        result = {}
        for line in text.splitlines():
            line = line.strip()
            if "=" in line:
                key, _, val = line.partition("=")
                # Use the short key after the last dot for display
                short_key = key.rsplit(".", 1)[-1] if "." in key else key
                result[short_key] = val

        return result if result else None

    except Exception as e:
        logger.debug("Config.cgi storage request failed: %s: %s", type(e).__name__, e)
        return None


def cmd_storage(args):
    """Show SD card storage information."""
    logger.debug("cmd_storage called with ip=%s", args.ip)
    print_header("Storage Info")

    # Strategy 1: Dedicated storage endpoints (JSON)
    endpoints = [
        ("API_GetStorageInfo", None),
        ("API_GeneralQuery", None),
    ]

    for cmd, extra in endpoints:
        try:
            logger.debug("Trying storage endpoint: %s", cmd)
            data = api_call(args.ip, cmd, extra)
            err = data.get("errcode", data.get("error", -1))
            logger.debug("Storage endpoint %s returned errcode=%s", cmd, err)
            if err not in (0, -1, None, "0"):
                continue

            info = data.get("data", data)
            if isinstance(info, str):
                try:
                    info = json.loads(info)
                except json.JSONDecodeError:
                    info = data

            if isinstance(info, dict) and len(info) > 1:
                _print_storage_fields(info)
                return
        except SystemExit:
            raise
        except Exception as e:
            logger.debug("Storage endpoint %s raised %s: %s", cmd, type(e).__name__, e)
            continue

    # Strategy 2: Extract storage fields from API_GetBaseInfo (includes sdcapacity/sdspare)
    logger.debug("Dedicated storage endpoints failed, trying API_GetBaseInfo")
    try:
        data = api_call(args.ip, "API_GetBaseInfo")
        info = data.get("data", data)
        if isinstance(info, str):
            try:
                info = json.loads(info)
            except json.JSONDecodeError:
                info = data

        if isinstance(info, dict):
            # Extract only storage-related fields from base info
            storage_keys = [
                ("sdcapacity", "SD Capacity"),
                ("sdspare", "SD Free"),
                ("ext_sdcapacity", "Ext SD Capacity"),
                ("ext_sdspare", "Ext SD Free"),
                ("ext_emmccapacity", "eMMC Capacity"),
                ("ext_emmcspare", "eMMC Free"),
                ("sdbrand", "SD Brand"),
                ("totalweartime", "Total Wear Time"),
                ("degreeofwear", "Wear Degree"),
                ("remainlifetimedegree", "Remaining Lifetime"),
            ]
            found = {}
            for raw_key, label in storage_keys:
                val = info.get(raw_key)
                if val is not None and val != "" and val != 0:
                    found[label] = val

            if found:
                logger.debug("Found storage fields in API_GetBaseInfo: %s", list(found.keys()))
                for label, val in found.items():
                    display = val
                    # These values from API_GetBaseInfo are in KB
                    if any(kw in label.lower() for kw in ("capacity", "free")):
                        try:
                            val_int = int(val)
                            display = f"{val} KB ({human_size(val_int * 1024)})"
                        except (ValueError, TypeError):
                            pass
                    print_kv(label, display)

                # Also show SD card state if available
                sdcap = info.get("sdcapacity", 0)
                try:
                    sdcap = int(sdcap)
                except (ValueError, TypeError):
                    sdcap = 0
                if sdcap == 0:
                    print(f"\n  {C.YELLOW}⚠ SD card not detected or capacity is 0{C.RESET}")
                elif sdcap < 0:
                    print(f"\n  {C.YELLOW}⚠ SD card needs formatting{C.RESET}")
                return
    except SystemExit:
        raise
    except Exception as e:
        logger.debug("API_GetBaseInfo storage extraction failed: %s: %s", type(e).__name__, e)

    # Strategy 3: Config.cgi endpoint (NVT/MStar chipset firmware)
    logger.debug("Trying Config.cgi storage query")
    config_data = _try_config_cgi_storage(args.ip)
    if config_data:
        _print_storage_fields(config_data)
        return

    # Last resort: dump raw JSON from the first endpoint that responds
    print(f"  {C.YELLOW}⚠ Could not retrieve storage info from any endpoint.{C.RESET}")
    print(f"  {C.DIM}Tried: API_GetStorageInfo, API_GeneralQuery, API_GetBaseInfo, Config.cgi{C.RESET}")
    print(f"\n  {C.YELLOW}Raw API_GetStorageInfo response:{C.RESET}")
    data = api_call(args.ip, "API_GetStorageInfo")
    print(json.dumps(data, indent=2))


def _print_storage_fields(info):
    """Pretty-print storage info from a dict of fields."""
    size_keys = {"capacity", "surplus", "spare", "total", "free", "used",
                 "sdCapacity", "sdSpare", "extSdCapacity", "extSdSpare",
                 "emmcCapacity", "emmcSpare"}
    for key, val in info.items():
        if key in ("errcode", "data"):
            continue
        display = val
        # Auto-format capacity fields. BaseInfo gives KB.
        if key.lower() in {k.lower() for k in size_keys}:
            try:
                val_int = int(val)
                # If it's a huge number, it's bytes. If it's normal, KB.
                # Just formatting it generic. Let's assume KB for BaseInfo keys like sdcapacity
                if "sd" in key.lower() or "emmc" in key.lower():
                    display = f"{val} KB ({human_size(val_int * 1024)})"
                else:
                    display = f"{val} raw ({human_size(val_int)})"
            except (ValueError, TypeError):
                pass
        print_kv(key, display)


def _get_file_list(ip, rear=False):
    """Fetch the full file list from the dashcam. Returns a list of dicts."""
    cmd_name = "APP_PlaybackListReq_RearCam" if rear else "APP_PlaybackListReq"
    logger.debug("Fetching file list: cmd=%s rear=%s", cmd_name, rear)
    data = api_call(ip, cmd_name)

    # The response can nest files under "file", "data", or at the top level
    files = data.get("file", data.get("data", data.get("list", [])))

    if isinstance(files, str):
        try:
            files = json.loads(files)
        except json.JSONDecodeError:
            return []

    if isinstance(files, dict):
        # Some firmwares wrap the list inside a dict, e.g. {"list": [...]} or under other keys
        logger.debug("File list is a dict with keys: %s", list(files.keys()))
        files = files.get("list", files.get("file", files.get("data", [])))

    if not isinstance(files, list):
        logger.debug("File list is not a list (type=%s), returning empty", type(files).__name__)
        # If it's still a dict, let's log the full thing so we can see what it actually is
        if isinstance(files, dict):
            logger.debug("Dict content: %s", json.dumps(files)[:500])
        return []

    logger.debug("Got %d files from dashcam", len(files))
    return files


def cmd_list(args):
    """List recorded video files."""
    logger.debug("cmd_list called with ip=%s rear=%s", args.ip, args.rear)
    cam_label = "Rear" if args.rear else "Front"
    print_header(f"Recorded Videos ({cam_label} Camera)")

    files = _get_file_list(args.ip, rear=args.rear)

    if not files:
        print(f"  {C.DIM}No files found.{C.RESET}")
        return

    # Print table header
    print(f"  {C.BOLD}{'#':>4}  {'Filename':<40} {'Started':<20} {'Duration':<10}{C.RESET}")
    print(f"  {'─'*4}  {'─'*40} {'─'*20} {'─'*10}")

    for i, f in enumerate(files, 1):
        name = f.get("name", "N/A")
        start = f.get("starttime", f.get("start", ""))
        end = f.get("endtime", f.get("end", ""))

        # Try to compute duration
        dur = ""
        try:
            s = int(start)
            e = int(end)
            dur = human_duration(e - s)
        except (ValueError, TypeError):
            dur = ""

        # Format start time if it's a timestamp
        start_str = start
        try:
            ts = int(start)
            if ts > 1e9:  # Unix timestamp in seconds
                start_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            pass

        print(f"  {C.DIM}{i:>4}{C.RESET}  {name:<40} {start_str:<20} {dur:<10}")

    print(f"\n  {C.DIM}Total: {len(files)} files{C.RESET}")


def cmd_events(args):
    """List collision/event recordings."""
    logger.debug("cmd_events called with ip=%s rear=%s", args.ip, args.rear)
    cmd_name = "APP_EventListReq_RearCam" if args.rear else "APP_EventListReq"
    cam_label = "Rear" if args.rear else "Front"
    print_header(f"Event Recordings ({cam_label} Camera)")

    data = api_call(args.ip, cmd_name)
    files = data.get("file", data.get("data", []))

    if not files:
        print(f"  {C.DIM}No events found.{C.RESET}")
        return

    if isinstance(files, str):
        try:
            files = json.loads(files)
        except json.JSONDecodeError:
            print(f"  {C.DIM}Unexpected response format.{C.RESET}")
            return

    if not isinstance(files, list):
        print(json.dumps(data, indent=2))
        return

    print(f"  {C.BOLD}{'#':>4}  {'Filename':<45} {'Time':<20}{C.RESET}")
    print(f"  {'─'*4}  {'─'*45} {'─'*20}")

    for i, f in enumerate(files, 1):
        name = f.get("name", "N/A")
        start = f.get("starttime", f.get("start", "N/A"))
        start_str = start
        try:
            ts = int(start)
            if ts > 1e9:
                start_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            pass
        print(f"  {C.DIM}{i:>4}{C.RESET}  {name:<45} {start_str:<20}")

    print(f"\n  {C.DIM}Total: {len(files)} events{C.RESET}")


def cmd_snapshot(args):
    """Capture a snapshot from the live camera feed."""
    logger.debug("cmd_snapshot called with ip=%s output=%s", args.ip, args.output)
    print_header("Capture Snapshot")
    print(f"  Sending capture command...")

    data = api_call(args.ip, "API_CameraCapture")
    print(f"  {C.GREEN}✓ Capture command sent.{C.RESET}")
    print(f"  Response: {json.dumps(data, indent=4)}")

    # If the response contains a file path, try to download it
    file_path = None
    if isinstance(data, dict):
        file_path = data.get("path", data.get("file", data.get("data", {}).get("path") if isinstance(data.get("data"), dict) else None))

    if file_path:
        logger.debug("Snapshot file path in response: %s", file_path)
        output = args.output or f"snapshot_{int(time.time())}.jpg"
        url = f"http://{args.ip}/{file_path.lstrip('/')}"
        logger.debug("Downloading snapshot from %s -> %s", url, output)
        print(f"  Downloading snapshot from {url}...")
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            with open(output, "wb") as f:
                f.write(resp.content)
            logger.debug("Snapshot saved: %s (%d bytes)", output, len(resp.content))
            print(f"  {C.GREEN}✓ Saved to {output}{C.RESET} ({human_size(len(resp.content))})")
        except Exception as e:
            logger.debug("Snapshot download error: %s", e, exc_info=True)
            print(f"  {C.YELLOW}⚠ Could not download snapshot: {e}{C.RESET}")
    else:
        print(f"  {C.DIM}(No file path in response — snapshot may be saved on the SD card){C.RESET}")


def cmd_live(args):
    """Print the RTSP live stream URL."""
    logger.debug("cmd_live called with ip=%s rear=%s", args.ip, args.rear)
    cam = "rear" if args.rear else "front"
    av_path = "/liveRTSP/av5" if args.rear else "/liveRTSP/av4"
    url = f"rtsp://{args.ip}{av_path}"

    print_header(f"Live Stream ({cam} camera)")
    print(f"  {C.BOLD}{C.GREEN}{url}{C.RESET}")
    print()
    print(f"  {C.DIM}Open with:{C.RESET}")
    print(f"    vlc {url}")
    print(f"    ffplay -rtsp_transport tcp {url}")
    print(f"    mpv {url}")
    print()
    print(f"  {C.DIM}Record to file:{C.RESET}")
    print(f"    ffmpeg -rtsp_transport tcp -i {url} -c copy output.mp4")


def cmd_download(args):
    """Download a specific file from the dashcam."""
    logger.debug("cmd_download called with ip=%s filename=%s output=%s", args.ip, args.filename, args.output)
    filename = args.filename
    output_dir = args.output
    _download_file(args.ip, filename, output_dir)


def cmd_download_all(args):
    """Download all available files."""
    logger.debug("cmd_download_all called with ip=%s rear=%s output=%s", args.ip, args.rear, args.output)
    cam_label = "rear" if args.rear else "front"
    output_dir = args.output

    print_header(f"Download All ({cam_label} camera)")
    files = _get_file_list(args.ip, rear=args.rear)

    if not files:
        print(f"  {C.YELLOW}No files found.{C.RESET}")
        return

    print(f"  Found {C.BOLD}{len(files)}{C.RESET} files to download.\n")

    success = 0
    for i, f in enumerate(files, 1):
        name = f.get("name", "")
        if not name:
            continue
        print(f"  {C.DIM}[{i}/{len(files)}]{C.RESET}")
        if _download_file(args.ip, name, output_dir):
            success += 1
        print()

    print(f"  {C.GREEN}Done:{C.RESET} {success}/{len(files)} files downloaded.")


def cmd_download_last(args):
    """Download the N most recent files."""
    logger.debug("cmd_download_last called with ip=%s rear=%s count=%d output=%s",
                 args.ip, args.rear, args.count, args.output)
    cam_label = "rear" if args.rear else "front"
    output_dir = args.output
    count = args.count

    print_header(f"Download Last {count} ({cam_label} camera)")
    files = _get_file_list(args.ip, rear=args.rear)

    if not files:
        print(f"  {C.YELLOW}No files found.{C.RESET}")
        return

    # Sort by start time descending (most recent first)
    def sort_key(f):
        try:
            return int(f.get("starttime", f.get("start", 0)))
        except (ValueError, TypeError):
            return 0

    files.sort(key=sort_key, reverse=True)
    selected = files[:count]

    print(f"  Found {C.BOLD}{len(files)}{C.RESET} total files, downloading the {C.BOLD}{len(selected)}{C.RESET} most recent.\n")

    # Show what will be downloaded
    for i, f in enumerate(selected, 1):
        name = f.get("name", "N/A")
        start = f.get("starttime", f.get("start", ""))
        start_str = start
        try:
            ts = int(start)
            if ts > 1e9:
                start_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            pass
        print(f"  {C.DIM}{i:>3}.{C.RESET} {name}  {C.DIM}{start_str}{C.RESET}")
    print()

    # Download them
    success = 0
    for i, f in enumerate(selected, 1):
        name = f.get("name", "")
        if not name:
            continue
        print(f"  {C.DIM}[{i}/{len(selected)}]{C.RESET}")
        if _download_file(args.ip, name, output_dir):
            success += 1
        print()

    print(f"  {C.GREEN}Done:{C.RESET} {success}/{len(selected)} files downloaded.")


def _download_file(ip, filename, output_dir="downloads"):
    """Download a single file with progress bar."""
    logger.debug("_download_file: filename=%s output_dir=%s", filename, output_dir)
    if not os.path.exists(output_dir):
        logger.debug("Creating output directory: %s", output_dir)
        os.makedirs(output_dir)

    clean = filename.lstrip("/")
    url = f"http://{ip}/{clean}"
    local_path = os.path.join(output_dir, os.path.basename(clean))
    logger.debug("Download URL: %s -> %s", url, local_path)

    # Skip if already downloaded
    if os.path.exists(local_path):
        existing_size = os.path.getsize(local_path)
        logger.debug("Local file exists: %s (%d bytes), checking remote size", local_path, existing_size)
        # Do a HEAD request to check remote size
        try:
            head = requests.head(url, headers=HEADERS, timeout=TIMEOUT)
            remote_size = int(head.headers.get("Content-Length", 0))
            logger.debug("Remote size: %d bytes, local size: %d bytes", remote_size, existing_size)
            if remote_size > 0 and existing_size == remote_size:
                logger.debug("Skipping download — sizes match")
                print(f"  {C.DIM}⊘ Skipping (already downloaded): {os.path.basename(clean)}{C.RESET}")
                return True
        except Exception as e:
            logger.debug("HEAD request failed: %s", e)
            pass

    print(f"  {C.CYAN}↓{C.RESET} {os.path.basename(clean)} from {C.DIM}{url}{C.RESET}")

    t0 = time.monotonic()
    try:
        with requests.get(url, headers=HEADERS, stream=True, timeout=30) as r:
            r.raise_for_status()
            total = int(r.headers.get("Content-Length", 0))
            logger.debug("Download started: Content-Length=%d", total)
            downloaded = 0

            with open(local_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        sys.stdout.write(progress_bar(downloaded, total))
                        sys.stdout.flush()

            if total > 0:
                sys.stdout.write("\n")

        elapsed = time.monotonic() - t0
        speed = downloaded / elapsed if elapsed > 0 else 0
        logger.debug("Download complete: %d bytes in %.1fs (%.1f KB/s)",
                     downloaded, elapsed, speed / 1024)
        print(f"  {C.GREEN}✓ Saved:{C.RESET} {local_path} ({human_size(downloaded)})")
        return True

    except requests.exceptions.HTTPError as e:
        logger.debug("Download HTTP error: %s", e)
        print(f"  {C.RED}✗ HTTP error: {e}{C.RESET}")
        return False
    except Exception as e:
        logger.debug("Download failed: %s", e, exc_info=True)
        print(f"  {C.RED}✗ Download failed: {e}{C.RESET}")
        return False


def cmd_reboot(args):
    """Reboot the dashcam."""
    logger.debug("cmd_reboot called with ip=%s yes=%s", args.ip, args.yes)
    print_header("Reboot")

    if not args.yes:
        confirm = input(f"  {C.YELLOW}⚠ Are you sure you want to reboot the dashcam? [y/N]: {C.RESET}")
        if confirm.lower() not in ("y", "yes"):
            print(f"  {C.DIM}Cancelled.{C.RESET}")
            return

    data = api_call(args.ip, "API_Reboot")
    print(f"  {C.GREEN}✓ Reboot command sent.{C.RESET}")
    print(f"  {C.DIM}The dashcam will restart. Wi-Fi will disconnect briefly.{C.RESET}")


def cmd_raw(args):
    """Send a raw API command for experimentation."""
    logger.debug("cmd_raw called with ip=%s cmd=%s params=%s", args.ip, args.cmd, args.params)
    extra = {}
    if args.params:
        for p in args.params:
            if "=" in p:
                k, v = p.split("=", 1)
                extra[k] = v
        logger.debug("Parsed extra params: %s", extra)

    print_header(f"Raw Command: {args.cmd}")
    data = api_call(args.ip, args.cmd, extra if extra else None)
    print(json.dumps(data, indent=2))


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="DDPAI Dashcam CLI Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  %(prog)s info                       Show device info
  %(prog)s list                       List front camera recordings
  %(prog)s list --rear                List rear camera recordings
  %(prog)s download N_20250310.mp4    Download a specific file
  %(prog)s download-all               Download all front camera files
  %(prog)s download-last 5            Download the 5 most recent files
  %(prog)s live                       Get RTSP URL for live view
  %(prog)s raw API_GetModuleState     Send any raw API command
  %(prog)s raw G_DEV_TYPE             Query device type""",
    )

    parser.add_argument("--ip", default=DEFAULT_IP,
                        help=f"Dashcam IP address (default: {DEFAULT_IP})")
    parser.add_argument("-d", "--debug", action="store_true",
                        help="Enable debug mode with verbose logging")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")

    sub = parser.add_subparsers(dest="command", title="commands")

    # info
    sub.add_parser("info", help="Show device information")

    # storage
    sub.add_parser("storage", help="Show SD card storage information")

    # list
    p_list = sub.add_parser("list", help="List recorded video files")
    p_list.add_argument("--rear", action="store_true", help="List rear camera files")
    p_list.add_argument("--page", type=int, default=None, help="Page number")
    p_list.add_argument("--count", type=int, default=None, help="Files per page")

    # events
    p_events = sub.add_parser("events", help="List collision/event recordings")
    p_events.add_argument("--rear", action="store_true", help="List rear camera events")

    # snapshot
    p_snap = sub.add_parser("snapshot", help="Capture a snapshot from live feed")
    p_snap.add_argument("-o", "--output", default=None, help="Output filename")

    # live
    p_live = sub.add_parser("live", help="Print RTSP live stream URL")
    p_live.add_argument("--rear", action="store_true", help="Rear camera stream")

    # download
    p_dl = sub.add_parser("download", help="Download a specific file")
    p_dl.add_argument("filename", help="Filename to download (as shown in 'list')")
    p_dl.add_argument("-o", "--output", default="downloads", help="Output directory")

    # download-all
    p_dla = sub.add_parser("download-all", help="Download all available files")
    p_dla.add_argument("-o", "--output", default="downloads", help="Output directory")
    p_dla.add_argument("--rear", action="store_true", help="Download rear camera files")

    # download-last
    p_dll = sub.add_parser("download-last", help="Download the N most recent files")
    p_dll.add_argument("count", type=int, help="Number of recent files to download")
    p_dll.add_argument("-o", "--output", default="downloads", help="Output directory")
    p_dll.add_argument("--rear", action="store_true", help="Download rear camera files")

    # reboot
    p_reboot = sub.add_parser("reboot", help="Reboot the dashcam")
    p_reboot.add_argument("-y", "--yes", action="store_true", help="Skip confirmation")

    # raw
    p_raw = sub.add_parser("raw", help="Send a raw API command")
    p_raw.add_argument("cmd", help="API command name (e.g. API_GetBaseInfo, G_DEV_TYPE)")
    p_raw.add_argument("--params", nargs="*", metavar="KEY=VAL",
                        help="Extra query parameters (e.g. par=1)")

    args = parser.parse_args()

    if args.no_color:
        C.disable()

    setup_logging(debug=args.debug)

    if args.debug:
        print(f"{C.YELLOW}{C.BOLD}[DEBUG MODE ACTIVE]{C.RESET}")
        logger.debug("CLI args: %s", vars(args))

    if not args.command:
        parser.print_help()
        sys.exit(0)

    # Dispatch
    commands = {
        "info":          cmd_info,
        "storage":       cmd_storage,
        "list":          cmd_list,
        "events":        cmd_events,
        "snapshot":      cmd_snapshot,
        "live":          cmd_live,
        "download":      cmd_download,
        "download-all":  cmd_download_all,
        "download-last": cmd_download_last,
        "reboot":        cmd_reboot,
        "raw":           cmd_raw,
    }

    handler = commands.get(args.command)
    if handler:
        handler(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
