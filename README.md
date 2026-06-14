# Odia Conversation Transcriber (ଓଡ଼ିଆ କଥୋପକଥନ)

A premium, interactive web application designed to record, transcribe, and visualize Odia (or-IN) spoken conversations. The application uses a FastAPI backend powered by AWS Transcribe and AWS S3 to identify distinct speakers (diarization) and format the transcription as a beautiful, interactive chat bubble timeline.

---

## 🌟 Features

- **Odia Language Support**: Transcribes speech using the `or-IN` language code with high accuracy.
- **Speaker Diarization**: Automatically distinguishes between multiple speakers (up to 5) and groups their utterances into conversational chat bubbles.
- **Dual Execution Modes**:
  - **AWS Mode**: Runs real AWS Transcribe and S3 integration.
  - **Demo/Mock Mode**: Simulates backend processing with pre-configured Odia conversations, allowing testing and demonstration without active AWS configuration or costs.
- **In-Browser Audio Recording**: Record conversation snippets directly using your microphone, complete with an active recording timer and dynamic audio waveform visualizer.
- **Audio File Upload**: Upload pre-recorded audio files (`.mp3`, `.wav`, `.m4a`, etc.) for transcription.
- **Interactive AWS Settings**: Securely customize AWS credentials, region, and S3 bucket directly through a glassmorphic settings drawer in the frontend. Configured keys are stored safely in `localStorage`.
- **Premium Aesthetics**: Features a modern, responsive user interface utilizing sleek dark modes, blur backdrops, soft neon gradients, and elegant hover animations.

---

## 🏗️ Technology Stack

### Frontend
- **HTML5**: Structured document semantics with SEO-friendly elements.
- **Vanilla CSS**: A custom design system with fluid CSS custom properties, grid layouts, glassmorphic elements, and micro-animations.
- **Vanilla JavaScript**: Handles MediaRecorder audio capture, browser storage, state synchronization, backend API communication, and dynamic DOM rendering.

### Backend
- **FastAPI**: Modern, high-performance web framework for Python.
- **Boto3**: The AWS SDK for Python, used to interface with S3 and Transcribe.
- **Uvicorn**: ASGI server implementation for running the FastAPI backend.
- **Python-dotenv**: Manages environment variables for configuration.

---

## 📁 Project Structure

```text
transcribe/
├── backend/
│   ├── .env.example       # Example template for AWS/FastAPI settings
│   ├── main.py            # FastAPI main server entry point & AWS transcription pipeline
│   ├── requirements.txt   # Backend dependencies (fastapi, boto3, uvicorn, etc.)
│   └── test_transcribe.py # Unit test verifying the AWS Transcribe parser logic
└── frontend/
    ├── index.html         # Web application interface
    ├── style.css          # Premium stylesheet and design system
    └── app.js             # Client-side audio recording, state management, and API calls
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.8 or higher
- An AWS Account (only required if running in AWS Mode) with permissions for S3 and Transcribe.

---

### Backend Setup

1. **Navigate to the Backend Directory**:
   ```bash
   cd backend
   ```

2. **Create a Python Virtual Environment**:
   ```bash
   python3 -m venv .venv
   ```

3. **Activate the Virtual Environment**:
   - On macOS/Linux:
     ```bash
     source .venv/bin/activate
     ```
   - On Windows (PowerShell):
     ```powershell
     .venv\Scripts\Activate.ps1
     ```

4. **Install Dependencies**:
   ```bash
   pip install --upgrade pip
   ```
   ```bash
   pip install -r requirements.txt
   ```

5. **Configure Environment Variables**:
   Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
   Open `.env` in a text editor. By default, `MOCK_MODE=True` is enabled so you can run the app immediately without AWS credentials. To connect to your AWS account:
   - Change `MOCK_MODE=False`
   - Fill in your `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` (e.g., `ap-south-1`), and your target `AWS_S3_BUCKET` name.

6. **Start the Backend Server**:
   ```bash
   python main.py
   ```
   The server will start at `http://127.0.0.1:8000`.

---

### Frontend Setup

The frontend runs entirely on vanilla client-side files. You can serve them using any lightweight HTTP server.

1. **Serve Frontend Files**:
   Using Python's built-in HTTP server from the root of the project:
   ```bash
   python3 -m http.server 3000 --directory frontend
   ```

2. **Access the App**:
   Open your browser and navigate to `http://localhost:3000`.

---

## 🧪 Running Unit Tests

The backend includes a unit test suite to verify the AWS Transcribe JSON parser, ensuring speaker segments and dialogue turns map correctly.

To run the test:
```bash
python backend/test_transcribe.py
```

---

## ⚙️ How It Works (Transcription Pipeline)

```mermaid
sequenceDiagram
    participant User as User (Browser)
    participant API as FastAPI Backend
    participant S3 as Amazon S3
    participant Transcribe as AWS Transcribe

    User->>API: POST /api/transcribe (Audio File/Recording)
    Note over API: Check if MOCK_MODE is active
    alt MOCK_MODE = True
        API-->>User: Return mock Odia conversation dialogue
    else AWS Mode
        API->>S3: Upload Audio (temp file)
        API->>Transcribe: Start Transcription Job (Language: or-IN, Diarization: True)
        loop Poll Status (every 5 seconds)
            API->>Transcribe: Check job status
        end
        Transcribe-->>API: Job Status: COMPLETED
        API->>Transcribe: Fetch Transcription JSON Results
        API->>API: Parse speaker turns & timestamps into dialogue bubble format
        API->>S3: Delete temp audio file
        API-->>User: Return JSON dialogue array
    end
    Note over User: Render dialogue bubbles dynamically in Chat Board
```

---

## 📝 License

This project is open-source and available under the MIT License.
