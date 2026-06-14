import sys
import os

# Add parent directory to path so main can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import parse_transcribe_json

def test_parser():
    # Mock AWS Transcribe Output JSON
    mock_transcribe_data = {
        "results": {
            "transcripts": [
                {
                    "transcript": "ନମସ୍କାର ଆପଣ କେମିତି ଅଛନ୍ତି ? ମୁଁ ଭଲ ଅଛି ।"
                }
            ],
            "speaker_labels": {
                "speakers": 2,
                "segments": [
                    {
                        "start_time": "0.0",
                        "end_time": "2.0",
                        "speaker_label": "spk_0",
                        "items": [
                            {"start_time": "0.1", "end_time": "0.8", "speaker_label": "spk_0"},
                            {"start_time": "0.9", "end_time": "1.8", "speaker_label": "spk_0"},
                            {"start_time": "1.8", "end_time": "2.0", "speaker_label": "spk_0"}
                        ]
                    },
                    {
                        "start_time": "2.0",
                        "end_time": "4.0",
                        "speaker_label": "spk_1",
                        "items": [
                            {"start_time": "2.1", "end_time": "3.0", "speaker_label": "spk_1"},
                            {"start_time": "3.1", "end_time": "3.8", "speaker_label": "spk_1"}
                        ]
                    }
                ]
            },
            "items": [
                {
                    "start_time": "0.1",
                    "end_time": "0.8",
                    "alternatives": [{"confidence": "0.99", "content": "ନମସ୍କାର"}],
                    "type": "pronunciation"
                },
                {
                    "start_time": "0.9",
                    "end_time": "1.8",
                    "alternatives": [{"confidence": "0.95", "content": "ଆପଣ"}],
                    "type": "pronunciation"
                },
                {
                    "start_time": "1.8",
                    "end_time": "2.0",
                    "alternatives": [{"confidence": "0.98", "content": "କେମିତି"}],
                    "type": "pronunciation"
                },
                {
                    "alternatives": [{"confidence": "0.0", "content": "?"}],
                    "type": "punctuation"
                },
                {
                    "start_time": "2.1",
                    "end_time": "3.0",
                    "alternatives": [{"confidence": "0.99", "content": "ମୁଁ"}],
                    "type": "pronunciation"
                },
                {
                    "start_time": "3.1",
                    "end_time": "3.8",
                    "alternatives": [{"confidence": "0.98", "content": "ଭଲ"}],
                    "type": "pronunciation"
                },
                {
                    "alternatives": [{"confidence": "0.0", "content": "।"}],
                    "type": "punctuation"
                }
            ]
        }
    }

    dialogue = parse_transcribe_json(mock_transcribe_data)
    
    print("Parsed Dialogue Output:")
    for turn in dialogue:
        print(f"  {turn['speaker']}: {turn['text']} (Starts: {turn['start_time']}s)")

    # Assertions
    assert len(dialogue) == 2, f"Expected 2 dialogue bubbles, got {len(dialogue)}"
    assert dialogue[0]["speaker"] == "Speaker 0"
    assert dialogue[0]["text"] == "ନମସ୍କାର ଆପଣ କେମିତି?"
    assert dialogue[0]["start_time"] == 0.1
    
    assert dialogue[1]["speaker"] == "Speaker 1"
    assert dialogue[1]["text"] == "ମୁଁ ଭଲ।"
    assert dialogue[1]["start_time"] == 2.1
    
    print("\nParser test PASSED successfully!")

if __name__ == "__main__":
    test_parser()
