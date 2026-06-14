// API Endpoint Configuration
const API_BASE_URL = 'http://localhost:8000';

// App State variables
let mediaRecorder = null;
let audioChunks = [];
let recordingInterval = null;
let recordingSeconds = 0;
let isRecording = false;
let webSocket = null;
let audioContext = null;
let audioWorkletNode = null;
let micSource = null;

// DOM Elements
const chatBoard = document.getElementById('chat-board');
const welcomeScreen = document.getElementById('welcome-screen');
const statusText = document.getElementById('status-text');
const statusBar = document.getElementById('status-bar');
const recordingTimer = document.getElementById('recording-timer');
const waveContainer = document.getElementById('wave-container');
const modeBadge = document.getElementById('mode-badge');

const micBtn = document.getElementById('mic-btn');
const micIcon = document.getElementById('mic-icon');
const stopIcon = document.getElementById('stop-icon');
const clearBtn = document.getElementById('clear-btn');
const audioFileInput = document.getElementById('audio-file-input');

// Settings Elements
const settingsToggle = document.getElementById('settings-toggle');
const settingsDrawer = document.getElementById('settings-drawer');
const settingsClose = document.getElementById('settings-close');
const settingsSave = document.getElementById('settings-save');
const mockModeToggle = document.getElementById('mock-mode-toggle');


// Initialize settings from localStorage on load
document.addEventListener('DOMContentLoaded', () => {
    loadSettings();
    updateUIState();
    
    // Check Backend Health and sync mock badge
    checkBackendHealth();
});

// Event Listeners
settingsToggle.addEventListener('click', () => {
    settingsDrawer.classList.remove('hidden');
});

settingsClose.addEventListener('click', () => {
    settingsDrawer.classList.add('hidden');
});



settingsSave.addEventListener('click', () => {
    saveSettings();
    settingsDrawer.classList.add('hidden');
    updateUIState();
    showNotification('Settings saved successfully!');
});

micBtn.addEventListener('click', toggleRecording);

clearBtn.addEventListener('click', clearChat);

audioFileInput.addEventListener('change', handleFileSelect);

// Check Backend Health
async function checkBackendHealth() {
    try {
        const res = await fetch(`${API_BASE_URL}/api/health`);
        const data = await res.json();
        console.log("Backend status:", data);
    } catch (err) {
        console.warn("Backend not reachable. Ensure the FastAPI server is running on port 8000.", err);
    }
}

// Settings storage logic
function saveSettings() {
    localStorage.setItem('mock_mode', mockModeToggle.checked);
    // AWS credentials are no longer stored on the client for security.
}

function loadSettings() {
    const mockMode = localStorage.getItem('mock_mode') !== 'false'; // Default to true
    mockModeToggle.checked = mockMode;
    // UI dimming not needed for AWS fields as they are removed.
}

function updateUIState() {
    const isMock = mockModeToggle.checked;
    if (isMock) {
        modeBadge.innerText = 'Demo Mode Active';
        modeBadge.id = 'mode-badge';
    } else {
        modeBadge.innerText = 'AWS Mode Active';
        modeBadge.style.backgroundColor = 'rgba(16, 185, 129, 0.15)';
        modeBadge.style.color = '#10b981';
        modeBadge.style.borderColor = 'rgba(16, 185, 129, 0.3)';
    }
}

// Toggle audio recording
async function toggleRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        await startRecording();
    }
}

// Start Recording
async function startRecording() {
    recordingSeconds = 0;
    updateTimerDisplay();
    
    try {
        const isMock = localStorage.getItem('mock_mode') !== 'false';
        const wsScheme = window.location.protocol === 'https:' ? 'wss' : 'ws';
        
        const wsUrl = `${wsScheme}://localhost:8000/ws/transcribe?use_mock=${isMock}`;
        
        webSocket = new WebSocket(wsUrl);
        
        webSocket.onopen = async () => {
            try {
                // Note: Fallback to standard getUserMedia
                async function getUserMediaStream(constraints) {
                    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
                        return await navigator.mediaDevices.getUserMedia(constraints);
                    }
                    const getUserMedia = navigator.getUserMedia || navigator.webkitGetUserMedia || navigator.mozGetUserMedia || navigator.msGetUserMedia;
                    if (!getUserMedia) {
                        throw new Error('getUserMedia is not supported in this browser.');
                    }
                    return new Promise((resolve, reject) => {
                        getUserMedia.call(navigator, constraints, resolve, reject);
                    });
                }

                const audioStream = await getUserMediaStream({ audio: true });
                audioContext = new (window.AudioContext || window.webkitAudioContext)();
                await audioContext.audioWorklet.addModule('audio-processor.js');

                micSource = audioContext.createMediaStreamSource(audioStream);
                audioWorkletNode = new AudioWorkletNode(audioContext, 'pcm-processor');

                audioWorkletNode.port.onmessage = (event) => {
                    if (webSocket && webSocket.readyState === WebSocket.OPEN) {
                        webSocket.send(event.data);
                    }
                };

                micSource.connect(audioWorkletNode);
                audioWorkletNode.connect(audioContext.destination);

                isRecording = true;
                
                // UI Updates
                document.body.classList.add('recording-active');
                statusBar.classList.remove('hidden');
                waveContainer.classList.remove('hidden');
                statusText.innerText = 'Listening & transcribing...';
                
                micIcon.classList.add('hidden');
                stopIcon.classList.remove('hidden');
                
                // Reset screen
                welcomeScreen.classList.add('hidden');
                chatBoard.querySelectorAll('.chat-turn').forEach(n => n.remove());

                // Timer Interval
                recordingInterval = setInterval(() => {
                    recordingSeconds++;
                    updateTimerDisplay();
                }, 1000);

            } catch (err) {
                console.error('Error starting audio capture:', err);
                showNotification(err.message || 'Could not start microphone stream.');
                stopRecording();
            }
        };

        webSocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.error) {
                showNotification(data.error);
                stopRecording();
            } else if (data.dialogue) {
                renderDialogue(data.dialogue);
            }
        };

        webSocket.onerror = (err) => {
            console.error('WebSocket Error:', err);
            showNotification('Failed to connect to transcription server.');
        };

        webSocket.onclose = () => {
            if (isRecording) {
                stopRecording();
            }
        };

    } catch (err) {
        console.error('WebSocket initialization error:', err);
        showNotification('Connection failed.');
    }
}

// Stop Recording
function stopRecording() {
    if (!isRecording && !webSocket) return;
    
    isRecording = false;

    if (webSocket) {
        if (webSocket.readyState === WebSocket.OPEN || webSocket.readyState === WebSocket.CONNECTING) {
            webSocket.close();
        }
        webSocket = null;
    }

    if (audioContext) {
        audioContext.close().catch(e => console.error(e));
        audioContext = null;
    }
    if (audioWorkletNode) {
        audioWorkletNode.disconnect();
        audioWorkletNode = null;
    }
    if (micSource) {
        if (micSource.mediaStream) {
            micSource.mediaStream.getTracks().forEach(track => track.stop());
        } else if (micSource.stream) {
            micSource.stream.getTracks().forEach(track => track.stop());
        }
        micSource.disconnect();
        micSource = null;
    }

    // Clear Timer
    clearInterval(recordingInterval);
    recordingInterval = null;
    
    // UI Updates
    document.body.classList.remove('recording-active');
    micIcon.classList.remove('hidden');
    stopIcon.classList.add('hidden');
    waveContainer.classList.add('hidden');
    statusText.innerText = 'Streaming stopped.';
    setTimeout(() => {
        if (!isRecording && !document.body.classList.contains('processing-active')) {
            statusBar.classList.add('hidden');
        }
    }, 3000);

    if (chatBoard.querySelectorAll('.chat-turn').length > 0) {
        clearBtn.classList.remove('disabled');
        clearBtn.disabled = false;
    }
}

function updateTimerDisplay() {
    const mins = String(Math.floor(recordingSeconds / 60)).padStart(2, '0');
    const secs = String(recordingSeconds % 60).padStart(2, '0');
    recordingTimer.innerText = `${mins}:${secs}`;
}

// Handle Direct File Upload
function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;
    
    // Process selected audio file
    processAudio(file, file.name);
    // Reset file input value
    audioFileInput.value = '';
}

// Core audio processing fetch handler
async function processAudio(audioFile, filename) {
    // UI Updates
    document.body.classList.add('processing-active');
    statusBar.classList.remove('hidden');
    statusText.innerText = 'Connecting...';
    
    // Disable inputs while processing
    micBtn.disabled = true;
    clearBtn.classList.add('disabled');
    
    const formData = new FormData();
    formData.append('file', audioFile, filename);
    
    // Load and append configuration settings
    const isMock = localStorage.getItem('mock_mode') !== 'false';
    formData.append('use_mock', isMock ? 'true' : 'false');
    
    try {
        // We use standard HTTP fetch
        const response = await fetch(`${API_BASE_URL}/api/transcribe`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || 'Failed to process audio.');
        }
        
        if (!isMock) {
            statusText.innerText = 'Transcribing with AWS...';
        }
        
        const result = await response.json();
        
        // Show successful rendering
        renderDialogue(result.dialogue);
        statusText.innerText = 'Success!';
        setTimeout(() => {
            statusBar.classList.add('hidden');
        }, 3000);
        
    } catch (err) {
        console.error('Transcription Flow Error:', err);
        statusText.innerText = 'Transcription failed.';
        showNotification(err.message || 'Error occurred while transcribing.');
        setTimeout(() => {
            statusBar.classList.add('hidden');
        }, 5000);
    } finally {
        // Re-enable actions
        document.body.classList.remove('processing-active');
        micBtn.disabled = false;
        micBtn.classList.remove('disabled');
        
        if (chatBoard.querySelectorAll('.chat-turn').length > 0) {
            clearBtn.classList.remove('disabled');
            clearBtn.disabled = false;
        }
    }
}

// Render the parsed speakers dialogue into chat bubbles
function renderDialogue(dialogue) {
    if (!dialogue || dialogue.length === 0) {
        return;
    }
    
    // Hide welcome screen if showing
    welcomeScreen.classList.add('hidden');
    
    dialogue.forEach((turn, idx) => {
        const bubbleId = `bubble-${idx}`;
        let turnContainer = document.getElementById(bubbleId);
        
        const isSpeaker1 = turn.speaker.toLowerCase().includes('1') || turn.speaker.toLowerCase().includes('0');
        const speakerClass = isSpeaker1 ? 'speaker-1' : 'speaker-2';
        const isFinal = turn.is_final !== false; // default to true if undefined
        const partialClass = isFinal ? '' : 'partial-bubble';
        
        const timeFormatted = formatTime(turn.start_time);
        
        if (turnContainer) {
            // Update text inline if it changed
            const bubbleContent = turnContainer.querySelector('.chat-bubble');
            if (bubbleContent && bubbleContent.innerText !== turn.text) {
                bubbleContent.innerText = turn.text;
            }
            // Toggle partial state class
            if (isFinal) {
                turnContainer.classList.remove('partial-bubble');
            } else {
                turnContainer.classList.add('partial-bubble');
            }
            // Update timestamp
            const timeStampNode = turnContainer.querySelector('.time-stamp');
            if (timeStampNode) {
                timeStampNode.innerText = timeFormatted;
            }
        } else {
            // Create new bubble
            turnContainer = document.createElement('article');
            turnContainer.id = bubbleId;
            turnContainer.className = `chat-turn ${speakerClass} ${partialClass}`;
            turnContainer.style.opacity = '0';
            turnContainer.style.transform = 'translateY(15px)';
            turnContainer.style.transition = 'opacity 0.3s ease, transform 0.3s cubic-bezier(0.25, 0.8, 0.25, 1)';
            
            turnContainer.innerHTML = `
                <div class="speaker-label">
                    <span class="bubble-avatar"></span>
                    <span>${turn.speaker}</span>
                </div>
                <div class="chat-bubble">${turn.text}</div>
                <span class="time-stamp">${timeFormatted}</span>
            `;
            
            chatBoard.appendChild(turnContainer);
            
            // Trigger animation
            setTimeout(() => {
                turnContainer.style.opacity = '1';
                turnContainer.style.transform = 'translateY(0)';
            }, 50);
        }
    });

    // Clean up extra nodes if dialogue size shrank
    const allBubbles = chatBoard.querySelectorAll('.chat-turn');
    allBubbles.forEach((node) => {
        const idx = parseInt(node.id.replace('bubble-', ''));
        if (isNaN(idx) || idx >= dialogue.length) {
            node.remove();
        }
    });
    
    // Scroll to bottom smoothly
    chatBoard.scrollTo({
        top: chatBoard.scrollHeight,
        behavior: 'smooth'
    });
}

// Reset board and clear display
function clearChat() {
    if (clearBtn.classList.contains('disabled')) return;
    
    chatBoard.innerHTML = '';
    chatBoard.appendChild(welcomeScreen);
    welcomeScreen.classList.remove('hidden');
    
    clearBtn.classList.add('disabled');
    clearBtn.disabled = true;
    showNotification('Conversation board cleared.');
}

// Formats timestamp in seconds to MM:SS
function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

// Show standard notification banner
function showNotification(message) {
    const notification = document.createElement('div');
    notification.style.position = 'absolute';
    notification.style.bottom = '110px';
    notification.style.left = '50%';
    notification.style.transform = 'translateX(-50%) translateY(20px)';
    notification.style.background = 'rgba(15, 12, 38, 0.9)';
    notification.style.border = '1px solid var(--glass-border)';
    notification.style.padding = '12px 20px';
    notification.style.borderRadius = '30px';
    notification.style.fontSize = '13px';
    notification.style.fontWeight = '500';
    notification.style.color = '#fff';
    notification.style.boxShadow = '0 10px 25px rgba(0,0,0,0.5)';
    notification.style.zIndex = '1000';
    notification.style.whiteSpace = 'nowrap';
    notification.style.opacity = '0';
    notification.style.transition = 'all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275)';
    notification.innerText = message;
    
    document.querySelector('.app-container').appendChild(notification);
    
    // Trigger slide/fade in
    setTimeout(() => {
        notification.style.opacity = '1';
        notification.style.transform = 'translateX(-50%) translateY(0)';
    }, 50);
    
    // Remove notification after 3.5 seconds
    setTimeout(() => {
        notification.style.opacity = '0';
        notification.style.transform = 'translateX(-50%) translateY(20px)';
        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 3500);
}
