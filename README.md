# DDPAI Dashcam Web Dashboard & Reverse Engineering

This project provides a modern web interface and CLI tools to interact with DDPAI Dashcams (tested with v8.2.1 firmware). It allows you to list, preview, and download recorded videos directly over Wi-Fi without using the official mobile app.

## 🔌 Connection Verification (Critical Step)

The most common issue is the computer not being correctly routed to the dashcam's internal network. Follow these steps to verify your connection:

### 1. Connect to Wi-Fi
Connect your computer's Wi-Fi to the dashcam's access point (usually named `DDPAI_XXXX`).

### 2. Verify IP Reachability
> **Note:** DDPAI uses the unusual `193.168.0.x` subnet (NOT `192.168.x.x`) to avoid collisions with typical home networks. Your computer will be assigned an IP like `193.168.0.142`.

Open your terminal and ping the dashcam:
```bash
ping 193.168.0.1
```
*   **Success:** You see reply times (e.g., `64 bytes from 193.168.0.1...`).
*   **Failure:** `Request timeout` or `Destination host unreachable`. Check if your Wi-Fi dropped or if your OS is trying to use Ethernet instead.

### 3. Test the API Header
The DDPAI API requires a specific header (`doi-lel: 1`) to respond. You can verify the API is alive using `curl`:
```bash
curl -H "doi-lel: 1" "http://193.168.0.1/vcam/cmd.cgi?cmd=G_DEV_TYPE"
```
*   **Success:** Returns a JSON object with device information.
*   **Failure:** `403 Forbidden` or `Connection Refused`. This means the header is missing or the IP is wrong.

---

## 🚀 Getting Started

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd ddpai_web/backend
   ```
2. Run the FastAPI server:
   ```bash
   python main.py
   ```
   *The backend will be available at `http://localhost:8000`.*

### Frontend Setup
1. Navigate to the frontend directory:
   ```bash
   cd ddpai_web/frontend
   npm install
   ```
2. Start the development server:
   ```bash
   npm run dev
   ```
3. Open `http://localhost:5173` in your browser.

---

## 🛠 Features

-   **Dashboard:** Real-time connection status monitoring.
-   **Video List:** View all recordings stored on the dashcam SD card.
-   **Video Preview:** Built-in player to watch clips before downloading.
-   **Direct Download:** One-click download to your local machine.
-   **CLI Tool:** `ddpai_tool.py` available for headless/automated downloads.

## 📂 Project Structure

-   `/ddpai_web`: Full-stack web application.
-   `/ddpai_tool.py`: Standalone Python CLI utility.

