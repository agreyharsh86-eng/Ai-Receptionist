# 🏢 HR Enterprises — Corporate AI Voice Receptionist

An enterprise-grade, real-time Voice AI Receptionist and Front Desk Concierge system powered by **Google Gemini 3.1 Flash Live** (bidirectional low-latency audio streaming) and **FastAPI**.

Designed for HR Enterprises front desks to greet callers and visitors, query corporate policies and office directions, inspect doctor and staff availability, book and cancel calendar appointments, take detailed caller messages, and route calls.

---

## ✨ Features

- **🎙️ Real-Time Voice Conversations**: Low-latency bidirectional audio streaming using Google Gemini 3.1 Flash Live (`gemini-3.1-flash-live-preview`).
- **🌊 Dynamic Audio Visualizer**: Real-time waveform canvas reacting to user speech and receptionist voice playback.
- **⚡ Synchronous Tool Execution**: The receptionist natively calls functions in real time:
  - `check_availability`: Checks open calendar slots for staff members or departments.
  - `book_appointment`: Schedules appointments with instant SQLite database sync.
  - `cancel_appointment`: Cancels scheduled appointments.
  - `leave_message`: Takes caller voicemails and messages when staff are busy or out of office.
  - `lookup_directory`: Searches employee extensions, job titles, and live office presence status.
  - `get_company_info`: Answers questions regarding office hours, parking, Wi-Fi, visitor security badges, and dining amenities.
  - `transfer_call`: Simulates routing callers to extensions or departments.
- **📅 Interactive Front-Desk Management Console**:
  - **Appointments Hub**: Real-time list of booked visitors with authentic Indian profiles, status badges, and instant live sync when the AI schedules a consultation.
  - **Doctors Directory & Medical Consultations**: Specialist doctor cards with specialization filters, consultation fees, patient review ratings, availability schedules, and direct appointment booking.
  - **Caller Messages Inbox**: Centralized message log with urgency tags (Urgent/Normal) and read tracking.
  - **Corporate Staff Directory**: Searchable directory with live availability badges.
  - **Company FAQs & Facility Guidelines**: Pre-loaded corporate knowledge base.
  - **Call History**: Recorded sessions, duration, and transcripts.
- **🎙️ Voice Command Integration**: Ask for doctors by name or symptom (e.g. *"I need a cardiologist"* or *"Book an appointment with Dr. Arun Prakash Sharma tomorrow at 10 AM for Rahul Verma"*), and the AI automatically looks up availability, books the slot, and syncs the dashboard in real time.
- **💬 Text & Speech Fallback Mode**: Type directly in the console or use browser speech synthesis if a microphone is not connected.
- **⚙️ Settings Drawer**: Configure your Gemini API key, select voice persona (`Aoede`, `Puck`, `Charon`, `Fenrir`, `Kore`), and manage connections.

---

## 🛠️ Architecture

```
Ai Receptionist/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI initialization & static mount
│   ├── config.py                # Environment & business configurations
│   ├── database.py              # SQLite schema, tables & seed data
│   ├── tools/
│   │   └── receptionist_tools.py # Executable Gemini tools & DB queries
│   ├── services/
│   │   └── gemini_live.py       # Live WebSocket bridge with Google GenAI
│   └── api/
│       ├── routes.py            # REST API endpoints (company, appts, msgs)
│       └── websocket.py         # WebSocket /ws/live endpoint
├── static/
│   ├── index.html               # Luxury executive console UI
│   ├── css/
│   │   └── styles.css           # Glassmorphic dark executive design system
│   └── js/
│       ├── audio-player.js      # 24kHz PCM gapless audio streamer
│       ├── audio-processor.js   # 16kHz PCM microphone capturer
│       └── app.js               # Frontend controller & visualizer
├── tests/
│   └── test_backend.py          # Unit & integration test suite
├── run.py                       # One-command server launcher
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment template
└── README.md
```

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.11)
- Google Gemini API Key ([Get one at Google AI Studio](https://aistudio.google.com/))

### 2. Setup & Installation

Clone or open the directory in terminal:
```powershell
# Create virtual environment
python -m venv .venv

# Activate virtual environment
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure API Key
Create a `.env` file in the root directory:
```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
```
*(Alternatively, you can launch the app and enter your API key directly in the web UI Settings drawer.)*

### 4. Run the Application
Launch the server with:
```powershell
.venv\Scripts\python run.py
```

Open your browser and navigate to:
```
http://127.0.0.1:8000
```

---

## 🧪 Running Tests

To verify the database, tools, and REST API endpoints:
```powershell
.venv\Scripts\python -m unittest tests/test_backend.py
```
All tests execute against SQLite and verify availability checks, bookings, cancellations, directory lookups, and message logging.

---

## 🎙️ How to Interact with Jack (Receptionist)

Click **"Start Voice Call"** and speak naturally with Jack:
1. **Corporate Information**:
   - *"What are your office hours and where are you located?"*
   - *"Where can visitors park, and what is the Wi-Fi password?"*
2. **Scheduling a Meeting**:
   - *"I need to book a meeting with Marcus Sterling in Enterprise Sales tomorrow at 2 PM."*
   - The AI checks calendar availability, prompts for your details, confirms the booking, and the appointment instantly appears in your **Appointments** tab!
3. **Staff Lookup & Messages**:
   - *"Is Sarah Jenkins available to speak?"*
   - Receptionist checks directory, notices Sarah is *"In Client Call"*, and offers to take a message.
   - *"Please tell her David called about the cloud security audit report."*
   - The message is logged and immediately visible in the **Caller Messages** tab!


---

## 🌐 Cost-Effective Production Deployment (Render Free Tier + MongoDB Atlas + Resend)

### 1. Deploy on Render (Free `.onrender.com` Subdomain)
1. Push your repository to GitHub (`agreyharsh86-eng/Ai-Receptionist`, branch `main`).
2. In **Render Dashboard**, click **New +** → **Web Service** (or **Blueprint** using `render.yaml`).
3. Confirm:
   - **Runtime**: Python (`3.11.9`)
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
   - **Health Check Path**: `/health`
4. Set these **Environment Variables** in Render:
   - `APP_ENV=production`
   - `GEMINI_API_KEY` *(your Google Gemini API key)*
   - `GEMINI_LIVE_MODEL=gemini-3.1-flash-live-preview`
   - `GEMINI_FALLBACK_MODEL=gemini-3.8-flash`
   - `MONGODB_URI` *(your MongoDB Atlas `mongodb+srv://...` connection string)*
   - `MONGODB_DB_NAME=jack_receptionist`
   - `JWT_SECRET` *(strong random 32+ character secret)*
   - `ADMIN_EMAILS` *(your personal admin email address — never exposed to frontend)*
   - `RESEND_API_KEY` *(your Resend API key)*
   - `EMAIL_FROM=JACK <onboarding@resend.dev>` *(for testing; see Resend section below for production)*
5. Once deployed, Render gives you a permanent HTTPS URL (`https://<your-service>.onrender.com`). Frontend API calls use relative `/api/...` paths and WebSockets (`/ws/live`) automatically use `wss://`.

### 2. MongoDB Atlas Network Access (Restrict to Render Outbound IPs)
Avoid permanently leaving `0.0.0.0/0` open in production:
1. In **Render Dashboard → Your Service → Connect → Outbound**, copy the **Static Outbound IP addresses** listed for your Render service's region.
2. In **MongoDB Atlas → Security → Network Access**, click **Add IP Address** and add **only** those Render outbound IP ranges (plus your own development IP if needed).
3. Ensure your Atlas Database User has `readWrite` privileges on `jack_receptionist`.

### 3. Resend Email OTP (Testing vs. Production)
- **Testing (`EMAIL_FROM=JACK <onboarding@resend.dev>`)**: Resend's sandbox sender only delivers OTP emails to the **email address registered to your Resend account**.
- **Production (Arbitrary User Emails)**: To send OTPs to any user's email address, you must verify a domain you own in **Resend → Domains** (add the SPF/DKIM DNS records provided by Resend) and update `EMAIL_FROM` to an address on that verified domain (e.g., `JACK <noreply@yourdomain.com>`).

### 4. Optional Custom Domain Later
When you are ready to attach a custom domain later, add `CUSTOM_DOMAIN=yourdomain.com` (and optionally `PUBLIC_BASE_URL` / `ALLOWED_ORIGINS`) in Render Environment Variables and configure the domain under **Render → Settings → Custom Domains**.
