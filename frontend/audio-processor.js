class PCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    // sampleRate is a global variable in AudioWorkletGlobalScope representing the AudioContext's sample rate.
    this.inputSampleRate = sampleRate;
    this.targetSampleRate = 16000;
    this.conversionRatio = this.inputSampleRate / this.targetSampleRate;
    this.buffer = new Float32Array(0);
  }

  process(inputs, outputs, parameters) {
    const input = inputs[0];
    if (!input || input.length === 0) return true;
    
    const inputChannel = input[0]; // Mono channel
    if (inputChannel.length === 0) return true;

    // Combine previous leftover samples with new samples
    const totalLength = this.buffer.length + inputChannel.length;
    const combined = new Float32Array(totalLength);
    combined.set(this.buffer);
    combined.set(inputChannel, this.buffer.length);

    // Resample via bucket averaging
    const outputLength = Math.floor(totalLength / this.conversionRatio);
    const pcmData = new Int16Array(outputLength);
    
    let inputIndex = 0;
    for (let i = 0; i < outputLength; i++) {
      const nextInputIndex = Math.round((i + 1) * this.conversionRatio);
      
      let sum = 0;
      let count = 0;
      for (let j = inputIndex; j < nextInputIndex && j < totalLength; j++) {
        sum += combined[j];
        count++;
      }
      
      const avg = count > 0 ? sum / count : 0;
      
      // Clamp to float range [-1.0, 1.0] and convert to 16-bit signed PCM
      const s = Math.max(-1, Math.min(1, avg));
      pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
      
      inputIndex = nextInputIndex;
    }

    // Keep the leftovers for the next iteration
    const consumedInputLength = Math.round(outputLength * this.conversionRatio);
    if (consumedInputLength < totalLength) {
      this.buffer = combined.subarray(consumedInputLength);
    } else {
      this.buffer = new Float32Array(0);
    }

    // Transfer the underlying ArrayBuffer back to the main thread (zero-copy)
    if (pcmData.length > 0) {
      this.port.postMessage(pcmData.buffer, [pcmData.buffer]);
    }

    return true;
  }
}

registerProcessor('pcm-processor', PCMProcessor);
