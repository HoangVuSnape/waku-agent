const handsfreeButton = document.getElementById("handsfree");
const handsfreeStatus = document.getElementById("status");
const handsfreeTranscript = document.getElementById("transcript");
const handsfreeReply = document.getElementById("reply");
let handsfreeContext = null, handsfreeStream = null, handsfreeProcessor = null;
let handsfreeFrames = [], handsfreeQuiet = 0, handsfreeBusy = false;
let irisFollowupUntil = 0, irisSpeaking = false;
let irisFollowupTimer = null;

handsfreeButton.addEventListener("click", async () => {
  if (handsfreeStream) {
    stopHandsfree();
    return;
  }
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    handsfreeStatus.textContent = "Microphone cần HTTPS và quyền truy cập";
    return;
  }
  try {
    handsfreeStream = await navigator.mediaDevices.getUserMedia({audio: true});
    handsfreeContext = new AudioContext();
    const input = handsfreeContext.createMediaStreamSource(handsfreeStream);
    handsfreeProcessor = handsfreeContext.createScriptProcessor(4096, 1, 1);
    handsfreeProcessor.onaudioprocess = captureHandsfreeFrame;
    input.connect(handsfreeProcessor);
    handsfreeProcessor.connect(handsfreeContext.destination);
    handsfreeButton.setAttribute("aria-pressed", "true");
    handsfreeButton.textContent = "Tắt nghe Hey Iris";
    handsfreeStatus.textContent = "Đang chờ Hey Iris";
  } catch (error) {
    stopHandsfree();
    handsfreeStatus.textContent = error.name === "NotAllowedError"
      ? "Chưa được cấp quyền microphone"
      : "Không mở được microphone";
  }
});

function captureHandsfreeFrame(event) {
  if (irisSpeaking || handsfreeBusy) return;
  const frame = new Float32Array(event.inputBuffer.getChannelData(0));
  const rms = Math.sqrt(frame.reduce((sum, sample) => sum + sample * sample, 0)
    / frame.length);
  if (rms >= 0.012) {
    handsfreeFrames.push(frame);
    handsfreeQuiet = 0;
  } else if (handsfreeFrames.length) {
    handsfreeFrames.push(frame);
    handsfreeQuiet++;
    if (handsfreeQuiet >= 5) {
      const frames = handsfreeFrames;
      handsfreeFrames = [];
      handsfreeQuiet = 0;
      void processHandsfreePhrase(frames, handsfreeContext.sampleRate);
    }
  }
}

async function processHandsfreePhrase(frames, rate) {
  handsfreeBusy = true;
  try {
    const transcription = await fetch("/api/voice", {
      method: "POST", body: encodeHandsfreeWav(frames, rate)
    }).then(response => response.json());
    if (!transcription.text || transcription.error) return;

    const wake = await fetch("/api/iris/wake", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: transcription.text})
    }).then(response => response.json());
    if (wake.stop) {
      irisFollowupUntil = 0;
      clearTimeout(irisFollowupTimer);
      await fetch("/api/iris/cancel", {method: "POST"});
      handsfreeStatus.textContent = "Đang chờ Hey Iris";
      return;
    }
    if (Date.now() < irisFollowupUntil) {
      handsfreeTranscript.textContent = transcription.text;
      await askHandsfreeIris(transcription.text);
      return;
    }
    if (!wake.matched) return;

    handsfreeTranscript.textContent = transcription.text;
    if (wake.message) await askHandsfreeIris(wake.message);
    else await speakHandsfree("Chào anh Vũ, anh cần gì không?");
    armIrisFollowup();
  } catch (error) {
    handsfreeReply.textContent = error.message;
  } finally {
    handsfreeBusy = false;
    if (handsfreeStream) handsfreeStatus.textContent = "Đang chờ Hey Iris";
  }
}

async function askHandsfreeIris(message) {
  handsfreeStatus.textContent = "Đang hỏi Waku";
  const response = await fetch("/api/iris/stream", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({message})
  });
  if (!response.ok || !response.body) throw new Error("Waku chưa trả lời được");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "", answer = "";
  while (true) {
    const {value, done} = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, {stream: true});
    const events = buffer.split("\n\n");
    buffer = events.pop();
    for (const event of events) {
      const line = event.split("\n").find(row => row.startsWith("data: "));
      if (!line) continue;
      const data = JSON.parse(line.slice(6));
      if (data.kind === "done") {
        if (data.error) throw new Error(data.error);
        answer = data.reply || "";
        showConfirmationWarning(data.confirmation);
      }
    }
  }
  if (!answer) throw new Error("Waku trả lời rỗng");
  handsfreeReply.textContent = answer;
  const spoken = [confirmationWarning.hidden ? "" : confirmationWarning.textContent, answer]
    .filter(Boolean).join(". ");
  await speakHandsfree(spoken);
  armIrisFollowup();
}

function armIrisFollowup() {
  clearTimeout(irisFollowupTimer);
  irisFollowupUntil = Date.now() + 8000;
  irisFollowupTimer = setTimeout(async () => {
    if (Date.now() >= irisFollowupUntil) {
      irisFollowupUntil = 0;
      await fetch("/api/iris/cancel", {method: "POST"});
    }
  }, 8000);
}

async function speakHandsfree(text) {
  if (!window.speechSynthesis) return Promise.resolve();
  const response = await fetch("/api/iris/speech", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({text})
  });
  const {segments} = await response.json();
  const voices = speechSynthesis.getVoices();
  speechSynthesis.cancel();
  irisSpeaking = true;
  try {
    for (const segment of segments) {
      await new Promise(resolve => {
        const utterance = new SpeechSynthesisUtterance(segment.text);
        utterance.lang = segment.lang;
        utterance.voice = voices.find(voice =>
          voice.lang.toLowerCase().startsWith(segment.lang.slice(0, 2).toLowerCase())) || null;
        utterance.onend = utterance.onerror = resolve;
        speechSynthesis.speak(utterance);
      });
    }
  } finally {
    irisSpeaking = false;
  }
}

function stopHandsfree() {
  clearTimeout(irisFollowupTimer);
  irisFollowupUntil = 0;
  void fetch("/api/iris/cancel", {method: "POST"});
  if (handsfreeProcessor) handsfreeProcessor.disconnect();
  if (handsfreeStream) handsfreeStream.getTracks().forEach(track => track.stop());
  if (handsfreeContext) void handsfreeContext.close();
  handsfreeProcessor = null;
  handsfreeStream = null;
  handsfreeContext = null;
  handsfreeFrames = [];
  handsfreeButton.setAttribute("aria-pressed", "false");
  handsfreeButton.textContent = "Bật nghe “Hey Iris”";
}

function encodeHandsfreeWav(frames, rate) {
  const samples = frames.reduce((all, frame) => {
    all.push(...frame);
    return all;
  }, []);
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const tag = (offset, value) => [...value].forEach((char, index) =>
    view.setUint8(offset + index, char.charCodeAt(0)));
  tag(0, "RIFF"); view.setUint32(4, 36 + samples.length * 2, true);
  tag(8, "WAVE"); tag(12, "fmt "); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  tag(36, "data"); view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (const sample of samples) {
    const value = Math.max(-1, Math.min(1, sample));
    view.setInt16(offset, value < 0 ? value * 0x8000 : value * 0x7fff, true);
    offset += 2;
  }
  return new Blob([view], {type: "audio/wav"});
}
