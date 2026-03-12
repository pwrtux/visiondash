# DDPAI Dashcam Web Dashboard & Tools

![Python Status](https://img.shields.io/badge/Python-3.8+-blue.svg)
![React Status](https://img.shields.io/badge/React-18-blue.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> *This is a vibe coded project with a human in the loop.* 🤖🤝🧑💻

An unofficial, modern web interface and CLI utility to interact directly with DDPAI Dashcams. Ive only tested it with the N5 Dual Model. This project allows you to list, preview, and download recorded videos directly over the dashcam's local Wi-Fi network, bypassing the need for the official mobile app.

---

## 🛠 Features

- **Dashboard:** Real-time connection status monitoring.
- **Video List:** View all recordings stored on the dashcam SD card.
- **Video Preview:** Built-in player to watch clips before downloading.
- **Direct Download:** One-click download to your local machine.
- **CLI Tool:** Standalone `ddpai_tool.py` available for headless or automated script downloads.

---

## 🚀 Getting Started

### Prerequisites
- **Python 3.8+** for the backend and CLI tools.
- **Node.js 18+** for the frontend dashboard.

### 1. Backend Setup
Navigate to the backend directory, install any dependencies (if applicable), and start the FastAPI server:
```bash
cd ddpai_web/backend
python main.py
```
*The backend will be available at `http://localhost:8000`.*

### 2. Frontend Setup
Navigate to the frontend directory, install dependencies, and start the development server:
```bash
cd ddpai_web/frontend
npm install
npm run dev
```
*Open `http://localhost:5173` in your browser to access the dashboard.*

---

## 🔌 Connection Verification (Critical Step)

The most common issue is the computer not being correctly routed to the dashcam's internal network. Follow these steps to verify your connection:

### 1. Connect to Wi-Fi
Connect your computer's Wi-Fi to the dashcam's access point (usually named `DDPAI_XXXX`).

### 2. Verify IP Reachability
> **Note:** DDPAI uses the somewhat unusual `193.168.0.x` subnet (NOT `192.168.x.x`). I really don't know why they chose this subnet. Your computer will be assigned an IP like `193.168.0.142`.

Open your terminal and ping the dashcam:
```bash
ping 193.168.0.1
```
*   **Success:** You see reply times (e.g., `64 bytes from 193.168.0.1...`).
*   **Failure:** `Request timeout` or `Destination host unreachable`. Check if your Wi-Fi dropped or if your OS is routing traffic through Ethernet instead.

### 3. Test the API Header
The DDPAI API requires a specific header (`doi-lel: 1`) to respond. You can verify the API is alive using `curl`:
```bash
curl -H "doi-lel: 1" "http://193.168.0.1/vcam/cmd.cgi?cmd=G_DEV_TYPE"
```
*   **Success:** Returns a JSON object with device information.
*   **Failure:** `403 Forbidden` or `Connection Refused`. This means the header is missing or the IP is wrong.

---

## 📂 Project Structure

- `ddpai_web/`: Full-stack web application containing the React frontend and FastAPI backend.
- `ddpai_tool.py`: Standalone Python CLI utility.

---

## ⚠️ Disclaimer

This is an unofficial project and is not affiliated with, maintained, authorized, endorsed, or sponsored by DDPAI. The tools are explicitly provided for educational and personal use. Use at your own risk.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
