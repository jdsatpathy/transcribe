import os
import time
import json
import uuid
import logging
import asyncio
import requests
import boto3
from botocore.exceptions import ClientError
from fastapi import FastAPI, File, UploadFile, HTTPException, Form, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from amazon_transcribe.client import TranscribeStreamingClient
from amazon_transcribe.handlers import TranscriptResultStreamHandler
from amazon_transcribe.auth import StaticCredentialResolver

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("odia-transcribe-backend")

# Load environment variables
load_dotenv()

app = FastAPI(title="Odia Conversation Transcriber Backend")

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify frontend origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize AWS clients if credentials exist
def get_aws_clients():
    aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    region = os.getenv("AWS_REGION", "ap-south-1")
    s3_bucket = os.getenv("AWS_S3_BUCKET")
    mock_mode = os.getenv("MOCK_MODE", "True").lower() == "true"

    if mock_mode:
        logger.info("Running in MOCK_MODE = True. AWS services will be bypassed.")
        return None, None, None, True

    if not aws_access_key or not aws_secret_key or not s3_bucket:
        logger.warning("AWS Credentials or S3 Bucket missing in environment variables. Falling back to MOCK_MODE.")
        return None, None, None, True

    try:
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=aws_access_key,
            aws_secret_access_key=aws_secret_key,
            region_name=region
        )
        transcribe_client = boto3.client(
            "transcribe",
            aws_access_key_id=aws_access_key,
            aws_secret_access_key=aws_secret_key,
            region_name=region
        )
        return s3_client, transcribe_client, s3_bucket, False
    except Exception as e:
        logger.error(f"Error initializing AWS clients: {str(e)}. Falling back to MOCK_MODE.")
        return None, None, None, True

# Parser for AWS Transcribe speaker diarization output
def parse_transcribe_json(transcribe_data):
    """
    Parses AWS Transcribe output JSON with speaker labels
    and groups words by speaker into a dialogue structure.
    """
    results = transcribe_data.get("results", {})
    items = results.get("items", [])
    
    # If no items, return empty
    if not items:
        return []
        
    speaker_labels = results.get("speaker_labels", {})
    
    # Map each pronunciation item's start time to a speaker label
    word_speaker_map = {}
    if speaker_labels and "segments" in speaker_labels:
        for segment in speaker_labels["segments"]:
            speaker_label = segment.get("speaker_label", "spk_0")
            for item in segment.get("items", []):
                start_time = item.get("start_time")
                if start_time is not None:
                    word_speaker_map[str(start_time)] = speaker_label

    dialogue = []
    current_speaker = None
    current_bubble = []
    
    for item in items:
        item_type = item.get("type")
        alternatives = item.get("alternatives", [])
        content = alternatives[0].get("content", "") if alternatives else ""
        
        if item_type == "pronunciation":
            start_time = item.get("start_time")
            # Lookup speaker
            speaker = word_speaker_map.get(str(start_time), "spk_0")
            
            # If speaker changes, push the current bubble and start a new one
            if speaker != current_speaker:
                if current_bubble:
                    dialogue.append({
                        "speaker": current_speaker.replace("spk_", "Speaker "),
                        "text": "".join(current_bubble).strip(),
                        "start_time": float(current_bubble_start)
                    })
                current_speaker = speaker
                current_bubble = [content]
                current_bubble_start = start_time
            else:
                # Add a space before this word if not first word
                if current_bubble:
                    current_bubble.append(" " + content)
                else:
                    current_bubble.append(content)
                    current_bubble_start = start_time
                    
        elif item_type == "punctuation" and current_bubble:
            # Append punctuation directly without space
            current_bubble.append(content)
            
    # Append the last bubble
    if current_bubble:
        dialogue.append({
            "speaker": current_speaker.replace("spk_", "Speaker ") if current_speaker else "Speaker 1",
            "text": "".join(current_bubble).strip(),
            "start_time": float(current_bubble_start) if 'current_bubble_start' in locals() else 0.0
        })
        
    return dialogue

# Get Mock Conversation Data in Odia
def get_mock_conversation():
    logger.info("Serving mock conversation data...")
    # Simulate a transcription processing delay
    time.sleep(3)
    return [
        {
            "speaker": "Speaker 1",
            "text": "ନମସ୍କାର, ଆପଣ କେମିତି ଅଛନ୍ତି?",
            "start_time": 0.5
        },
        {
            "speaker": "Speaker 2",
            "text": "ନମସ୍କାର! ମୁଁ ଭଲ ଅଛି। ଆପଣ କେମିତି ଅଛନ୍ତି?",
            "start_time": 2.8
        },
        {
            "speaker": "Speaker 1",
            "text": "ମୁଁ ମଧ୍ୟ ଭଲ ଅଛି। ଆପଣଙ୍କ ଓଡ଼ିଆ ଅନୁବାଦ ପ୍ରୋଜେକ୍ଟ କେମିତି ଚାଲିଛି?",
            "start_time": 6.2
        },
        {
            "speaker": "Speaker 2",
            "text": "ପ୍ରୋଜେକ୍ଟଟି ବହୁତ ଭଲ ଚାଲିଛି। ଆମେ ଏବେ AWS Transcribe ବ୍ୟବହାର କରି ଓଡ଼ିଆ କଥାବାର୍ତ୍ତାକୁ ରେକର୍ଡ଼ କରୁଛୁ।",
            "start_time": 10.5
        },
        {
            "speaker": "Speaker 1",
            "text": "ଏହା ବହୁତ ବଢ଼ିଆ କଥା! ଏହି ଆପ୍ଲିକେସନ୍‌ରେ ଓଡ଼ିଆ ଭାଷା ବହୁତ ସଠିକ୍ ଭାବରେ ଚିହ୍ନଟ ହୋଇପାରୁଛି।",
            "start_time": 17.1
        },
        {
            "speaker": "Speaker 2",
            "text": "ହଁ, ଆଉ ଏହି ମୋବାଇଲ୍ ସ୍କ୍ରିନ୍‌ରେ ଚାଟ୍ ଭଳି ଦେଖାଯିବା ଦ୍ୱାରା ପଢ଼ିବା ସହଜ ହେଉଛି। ଆଶା କରେ ଆପଣଙ୍କୁ ଏହା ପସନ୍ଦ ଆସିବ।",
            "start_time": 23.4
        }
    ]

@app.get("/api/health")
def health_check():
    s3_client, _, _, mock_active = get_aws_clients()
    return {
        "status": "healthy",
        "mock_mode": mock_active,
        "aws_configured": not mock_active
    }

@app.post("/api/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    use_mock: str = Form("false")
):
    """
    Endpoint to receive audio recordings and transcribe them.
    Supports runtime credentials overrides for flexible front-end usage.
    """
    # Force mock mode if request requests it
    if use_mock.lower() == "true":
        return {"dialogue": get_mock_conversation(), "mode": "mock"}

    # Resolve S3 credentials
    s3_client, transcribe_client, s3_bucket, mock_active = get_aws_clients()
    
    # Credential override removed; using server-side AWS configuration
    # Custom credential handling removed; using server-side AWS configuration

    if mock_active:
        return {"dialogue": get_mock_conversation(), "mode": "mock"}

    # AWS Mode Execution
    temp_file_path = f"/tmp/{uuid.uuid4()}-{file.filename}"
    os.makedirs(os.path.dirname(temp_file_path), exist_ok=True)
    
    try:
        # Save local copy
        with open(temp_file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            
        file_extension = os.path.splitext(file.filename)[1].replace(".", "").lower()
        if not file_extension:
            file_extension = "webm" # Default standard
            
        # S3 Object name
        s3_key = f"odia_transcribe_audio/{uuid.uuid4()}.{file_extension}"
        
        # Upload file to S3
        logger.info(f"Uploading file to S3: s3://{s3_bucket}/{s3_key}")
        try:
            s3_client.upload_file(temp_file_path, s3_bucket, s3_key)
        except ClientError as e:
            logger.error(f"S3 Upload failed: {str(e)}")
            raise HTTPException(status_code=500, detail=f"S3 Upload failed: {str(e)}")
            
        # Run AWS Transcribe
        job_name = f"odia_transcribe_{uuid.uuid4().hex[:8]}"
        s3_uri = f"s3://{s3_bucket}/{s3_key}"
        region = os.getenv("AWS_REGION", "ap-south-1")
        
        logger.info(f"Starting AWS Transcribe job: {job_name} on {s3_uri}")
        try:
            transcribe_client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": s3_uri},
                MediaFormat=file_extension,
                LanguageCode="or-IN", # Odia - India language code
                Settings={
                    "ShowSpeakerLabels": True,
                    "MaxSpeakerLabels": 5 # Allows diarization of up to 5 people
                }
            )
        except ClientError as e:
            logger.error(f"Failed to start Transcribe job: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Failed to start AWS Transcribe job: {str(e)}")

        # Poll for completion
        max_tries = 60 # 5 minutes max
        status = "IN_PROGRESS"
        while max_tries > 0:
            time.sleep(5)
            job = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
            status = job["TranscriptionJob"]["TranscriptionJobStatus"]
            logger.info(f"Job status: {status}")
            if status in ["COMPLETED", "FAILED"]:
                break
            max_tries -= 1
            
        if status != "COMPLETED":
            logger.error(f"AWS Transcribe job failed or timed out. Status: {status}")
            raise HTTPException(status_code=500, detail=f"AWS Transcribe job failed with status: {status}")
            
        # Get Transcription Result URL
        transcript_uri = job["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
        logger.info(f"Job completed. Fetching results from {transcript_uri}")
        
        response = requests.get(transcript_uri)
        transcribe_data = response.json()
        
        # Parse dialogue
        dialogue = parse_transcribe_json(transcribe_data)
        
        # Clean up S3 object (optional, comment out if you want to retain them)
        try:
            s3_client.delete_object(Bucket=s3_bucket, Key=s3_key)
            logger.info(f"Deleted S3 temp file: {s3_key}")
        except Exception as e:
            logger.warning(f"Failed to delete S3 temp file: {str(e)}")

        return {"dialogue": dialogue, "mode": "aws", "job_name": job_name}

    except Exception as e:
        logger.exception("An error occurred during transcription flow.")
        raise HTTPException(status_code=500, detail=str(e))
        
    finally:
        # Local cleanup
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

class DialogueStreamHandler(TranscriptResultStreamHandler):
    def __init__(self, output_stream, websocket: WebSocket):
        super().__init__(output_stream)
        self.websocket = websocket
        self.turns = {}

    async def handle_transcript_event(self, transcript_event):
        results = transcript_event.transcript.results
        if not results:
            return

        for result in results:
            result_id = result.result_id
            is_partial = result.is_partial
            alt = result.alternatives[0] if result.alternatives else None
            if not alt:
                continue

            # Identify the speaker
            speaker = "Speaker 1"
            for item in alt.items:
                if item.speaker is not None:
                    try:
                        spk_num = int(item.speaker) + 1
                        speaker = f"Speaker {spk_num}"
                    except ValueError:
                        speaker = item.speaker.replace("spk_", "Speaker ")
                    break

            start_time = result.start_time or 0.0
            text = alt.transcript.strip()
            if not text:
                continue

            self.turns[result_id] = {
                "speaker": speaker,
                "text": text,
                "start_time": start_time,
                "is_final": not is_partial
            }

        # Send sorted turns back to client
        sorted_dialogue = sorted(self.turns.values(), key=lambda x: x["start_time"])
        try:
            await self.websocket.send_json({
                "dialogue": sorted_dialogue,
                "mode": "aws"
            })
        except Exception as e:
            logger.error(f"Error sending WebSocket message: {e}")


@app.websocket("/ws/transcribe")
async def websocket_transcribe(websocket: WebSocket):
    await websocket.accept()
    # Extract use_mock flag only; AWS credentials are read from environment variables for security.
    use_mock = websocket.query_params.get("use_mock", "false").lower() == "true"

    logger.info(f"WebSocket connection accepted. use_mock={use_mock}")

    if use_mock:
        try:
            mock_conversation = [
                {
                    "speaker": "Speaker 1",
                    "text": "ନମସ୍କାର, ଆପଣ କେମିତି ଅଛନ୍ତି?",
                    "start_time": 0.5
                },
                {
                    "speaker": "Speaker 2",
                    "text": "ନମସ୍କାର! ମୁଁ ଭଲ ଅଛି। ଆପଣ କେମିତି ଅଛନ୍ତି?",
                    "start_time": 2.8
                },
                {
                    "speaker": "Speaker 1",
                    "text": "ମୁଁ ମଧ୍ୟ ଭଲ ଅଛି। ଆପଣଙ୍କ ଓଡ଼ିଆ ଅନୁବାଦ ପ୍ରୋଜେକ୍ଟ କେମିତି ଚାଲିଛି?",
                    "start_time": 6.2
                },
                {
                    "speaker": "Speaker 2",
                    "text": "ପ୍ରୋଜେକ୍ଟଟି ବହୁତ ଭଲ ଚାଲିଛି। ଆମେ ଏବେ AWS Transcribe ବ୍ୟବହାର କରି ଓଡ଼ିଆ କଥାବାର୍ତ୍ତାକୁ ରେକର୍ଡ଼ କରୁଛୁ।",
                    "start_time": 10.5
                },
                {
                    "speaker": "Speaker 1",
                    "text": "ଏହା ବହୁତ ବଢ଼ିଆ କଥା! ଏହି ଆପ୍ଲିକେସନ୍‌ରେ ଓଡ଼ିଆ ଭାଷା ବହୁତ ସଠିକ୍ ଭାବରେ ଚିହ୍ନଟ ହୋଇପାରୁଛି।",
                    "start_time": 17.1
                },
                {
                    "speaker": "Speaker 2",
                    "text": "ହଁ, ଆଉ ଏହି ମୋବାଇଲ୍ ସ୍କ୍ରିନ୍‌ରେ ଚାଟ୍ ଭଳି ଦେଖାଯିବା ଦ୍ୱାରା ପଢ଼ିବା ସହଜ ହେଉଛି। ଆଶା କରେ ଆପଣଙ୍କୁ ଏହା ପସନ୍ଦ ଆସିବ।",
                    "start_time": 23.4
                }
            ]
            current_dialogue = []
            for item in mock_conversation:
                words = item["text"].split()
                partial_text = ""
                for word in words:
                    partial_text += (" " if partial_text else "") + word
                    current_dialogue_with_partial = current_dialogue + [{
                        "speaker": item["speaker"],
                        "text": partial_text,
                        "start_time": item["start_time"],
                        "is_final": False
                    }]
                    await websocket.send_json({
                        "dialogue": current_dialogue_with_partial,
                        "mode": "mock"
                    })
                    await asyncio.sleep(0.35)

                # Send final turn
                current_dialogue.append({
                    "speaker": item["speaker"],
                    "text": item["text"],
                    "start_time": item["start_time"],
                    "is_final": True
                })
                await websocket.send_json({
                    "dialogue": current_dialogue,
                    "mode": "mock"
                })
                await asyncio.sleep(1.2)

            while True:
                await websocket.receive_bytes()

        except WebSocketDisconnect:
            logger.info("Mock WebSocket disconnected.")
        except Exception as e:
            logger.error(f"Error in mock WS stream: {e}")
        return

    # AWS Mode
    aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    aws_region = os.getenv("AWS_REGION", "ap-south-1")

    if not aws_access_key or not aws_secret_key:
        logger.warning("AWS Credentials or S3 Bucket missing for streaming.")
        await websocket.send_json({"error": "AWS Credentials not configured."})
        await websocket.close()
        return

    try:
        credential_resolver = StaticCredentialResolver(
            access_key_id=aws_access_key,
            secret_access_key=aws_secret_key
        )
        client = TranscribeStreamingClient(
            region=aws_region,
            credential_resolver=credential_resolver
        )
        stream = await client.start_stream_transcription(
            language_code="or-IN",
            media_sample_rate_hz=16000,
            media_encoding="pcm",
            show_speaker_label=False
        )
    except Exception as e:
        logger.exception("Failed to initialize or start Transcribe Streaming")
        await websocket.send_json({"error": f"Failed to initialize AWS Transcribe: {str(e)}"})
        await websocket.close()
        return

    handler = DialogueStreamHandler(stream.output_stream, websocket)

    async def write_chunks():
        try:
            while True:
                data = await websocket.receive_bytes()
                if not data:
                    break
                await stream.input_stream.send_audio_event(audio_chunk=data)
        except WebSocketDisconnect:
            logger.info("AWS WebSocket disconnected by client.")
        except Exception as e:
            logger.error(f"Error in write_chunks: {e}")
        finally:
            try:
                await stream.input_stream.end_stream()
            except Exception:
                pass

    async def read_events():
        try:
            await handler.handle_events()
        except Exception as e:
            logger.error(f"Error in read_events: {e}")

    await asyncio.gather(write_chunks(), read_events())


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    uvicorn.run("main:app", host=host, port=port, reload=True)
