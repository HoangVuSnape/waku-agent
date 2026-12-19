let context = null, stream = null, processor = null, chunks = [];
const button = document.getElementById("talk");
const statusLine = document.getElementById("status");
const transcript = document.getElementById("transcript");
const reply = document.getElementById("reply");
const replayButton = document.getElementById("replay");
const confirmationWarning = document.getElementById("confirmation-warning");
const correctedSpeech = new URLSearchParams(location.search).get("pronunciation") === "corrected";

function showConfirmationWarning(confirmation) {
  confirmationWarning.textContent = confirmation?.warning || "";
  confirmationWarning.hidden = !confirmation?.warning;
}
let irisPttExpiry = null;
let lastIrisSpeech = "";
let cachedIrisSpeech = null;

function rememberIrisSpeech(text) {
  lastIrisSpeech = text;
  replayButton.hidden = !text;
}

replayButton.addEventListener("click", async () => {
  if (!lastIrisSpeech || button.disabled || stream) return;
  prepareNano();
  if (handsfreeStream) stopHandsfree();
  replayButton.disabled = button.disabled = handsfreeButton.disabled = true;
  try {
    await runIrisStage(
      "Đang đọc câu trả lời", "Phát giọng nói quá lâu. Bạn có thể bấm nghe lại.", 60000,
      signal => speak(lastIrisSpeech, signal)
    );
    statusLine.textContent = "Sẵn sàng";
  } catch (error) {
    statusLine.textContent = error.message;
  } finally {
    replayButton.disabled = button.disabled = handsfreeButton.disabled = false;
  }
});

async function runIrisStage(label, timeoutMessage, milliseconds, run, controller = new AbortController()) {
  statusLine.textContent = label;
  let timer;
  const deadline = new Promise((_, reject) => {
    timer = setTimeout(() => {
      reject(new Error(timeoutMessage));
      controller.abort();
    }, milliseconds);
  });
  try {
    return await Promise.race([run(controller.signal), deadline]);
  } finally {
    clearTimeout(timer);
  }
}

button.addEventListener("click", async () => {
  prepareNano();
  if (stream) return finishRecording();
  await beginRecording();
});

async function beginRecording() {
  if (!window.isSecureContext) {
    statusLine.textContent = "Microphone trên Android cần kết nối HTTPS an toàn";
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    statusLine.textContent = "Cần mở trang trong trình duyệt có quyền microphone";
    return;
  }
  try {
    button.disabled = true;
    handsfreeButton.disabled = true;
    if (handsfreeStream) stopHandsfree();
    stream = await navigator.mediaDevices.getUserMedia({audio: true});
    context = new AudioContext();
    const input = context.createMediaStreamSource(stream);
    processor = context.createScriptProcessor(4096, 1, 1);
    chunks = [];
    processor.onaudioprocess = event => chunks.push(
      new Float32Array(event.inputBuffer.getChannelData(0)));
    input.connect(processor);
    processor.connect(context.destination);
    button.textContent = "Nhấn để gửi";
    button.setAttribute("aria-pressed", "true");
    statusLine.textContent = "Đang nghe";
  } catch (error) {
    if (stream) stream.getTracks().forEach(track => track.stop());
    if (context) context.close();
    stream = null;
    context = null;
    processor = null;
    statusLine.textContent = error.name === "NotAllowedError"
      ? "Chưa được cấp quyền microphone"
      : "Không mở được microphone";
    handsfreeButton.disabled = false;
  } finally {
    button.disabled = false;
  }
}

async function finishRecording() {
  const rate = context.sampleRate;
  processor.disconnect();
  stream.getTracks().forEach(track => track.stop());
  await context.close();
  stream = null;
  processor = null;
  button.disabled = true;
  button.textContent = "Đang xử lý";
  button.setAttribute("aria-pressed", "false");
  let retry = false;
  try {
    window.performance?.mark("iris:send");
    const result = await runIrisStage(
      "Đang nhận dạng giọng nói", "Nhận dạng giọng nói quá lâu. Bạn có thể thử lại.", 30000,
      signal => fetch("/api/voice", {
        method: "POST", headers: {"X-Iris-Wake": "1"}, body: encodeWav(chunks, rate), signal
      }).then(response => response.json())
    );
    if (result.error) throw new Error(result.error);
    transcript.textContent = result.text || "Không nhận được lời nói";
    if (!result.text) throw new Error("Không nhận được lời nói. Bạn có thể thử lại.");
    if (result.wake?.matched && !result.wake.message) {
      showConfirmationWarning(null);
      reply.textContent = irisGreeting;
      rememberIrisSpeech(irisGreeting);
      await greetIris();
      statusLine.textContent = "Sẵn sàng";
      return;
    }
    const answer = await runIrisStage(
      "Đang hỏi Waku", "Waku trả lời quá lâu. Bạn có thể thử lại.", 60000,
      signal => askIris(result.wake?.message || result.text, signal)
    );
    reply.textContent = answer;
    const spoken = [confirmationWarning.hidden ? "" : confirmationWarning.textContent, answer]
      .filter(Boolean).join(". ");
    rememberIrisSpeech(confirmationWarning.hidden ? spoken : "");
    await runIrisStage(
      "Đang đọc câu trả lời", "Phát giọng nói quá lâu. Bạn có thể đọc câu trả lời bên dưới.", 60000,
      signal => speak(spoken, signal)
    );
    clearTimeout(irisPttExpiry);
    irisPttExpiry = setTimeout(
      () => fetch("/api/iris/cancel", {method: "POST"}), 8000
    );
    statusLine.textContent = "Sẵn sàng";
  } catch (error) {
    retry = true;
    statusLine.textContent = error.message;
  } finally {
    chunks = [];
    button.disabled = false;
    handsfreeButton.disabled = false;
    button.textContent = retry ? "Nhấn để thử lại" : "Nhấn để nói";
  }
}

async function askIris(message, signal) {
  window.performance?.mark("iris:ask");
  const response = await fetch("/api/iris/stream", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({message}), signal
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
      if (data.kind === "voice_reply" || data.kind === "done") {
        signal.throwIfAborted();
        if (data.error) throw new Error(data.error);
        answer = data.reply || "";
        showConfirmationWarning(data.confirmation);
        if (data.kind === "voice_reply" && answer) {
          reader.cancel().catch(() => {});
          return answer;
        }
      }
    }
  }
  if (!answer) throw new Error("Waku trả lời rỗng");
  return answer;
}

const previewButton = document.getElementById("preview");
const voiceSource = document.getElementById("voice-source");
const nanoEnabled = previewButton.dataset?.nano === "on";
let outputContext = null;

function prepareNano() {
  if (!nanoEnabled) return;
  try {
    if (!outputContext || outputContext.state === "closed") outputContext = new AudioContext();
    if (outputContext.state === "suspended") outputContext.resume().catch(() => {});
  } catch {
    outputContext = null;
  }
}

async function playNano(audio, signal) {
  const bytes = Uint8Array.from(atob(audio), c => c.charCodeAt(0));
  const buffer = await outputContext.decodeAudioData(bytes.buffer);
  signal.throwIfAborted();
  if (outputContext.state !== "running") throw new Error("Audio suspended");
  const source = outputContext.createBufferSource();
  source.buffer = buffer;
  source.connect(outputContext.destination);
  await new Promise((resolve, reject) => {
    function finish() {
      signal.removeEventListener("abort", cancel);
      source.disconnect();
      resolve();
    }
    function cancel() {
      source.stop();
      finish();
    }
    source.onended = finish;
    signal.addEventListener("abort", cancel, {once: true});
    try {
      source.start();
      voiceSource.textContent = "Trúc Ly · Nano";
      window.performance?.mark("iris:segment_start");
    } catch (error) {
      signal.removeEventListener("abort", cancel);
      source.disconnect();
      reject(error);
    }
  });
}

async function playSpeech({audio, segments}, signal) {
  signal.throwIfAborted();
  window.performance?.mark("iris:tts_ready");
  if (audio && outputContext) {
    try {
      await playNano(audio, signal);
      return;
    } catch {
      signal.throwIfAborted();
    }
  }
  if (nanoEnabled) voiceSource.textContent = "Giọng dự phòng của trình duyệt";
  if (!window.speechSynthesis) throw new Error("Trình duyệt này không hỗ trợ phát giọng nói.");
  const voices = speechSynthesis.getVoices();
  speechSynthesis.cancel();
  for (const segment of segments) await playIrisSegment(segment, voices, signal);
}

async function speak(text, signal) {
  window.performance?.mark("iris:tts_request");
  if (text === irisGreeting) return playGreeting(signal);
  if (cachedIrisSpeech?.text !== text) {
    const response = await fetch("/api/iris/speech", {
      method: "POST",
      headers: speechHeaders(),
      body: JSON.stringify({text, corrected: correctedSpeech}), signal
    });
    if (!response.ok) throw new Error("Chưa chuẩn bị được giọng đọc. Bạn có thể bấm nghe lại.");
    cachedIrisSpeech = {text, ...await response.json()};
  }
  await playSpeech(cachedIrisSpeech, signal);
}

function speechHeaders() {
  const headers = {"Content-Type": "application/json"};
  if (nanoEnabled) headers["X-Iris-Audio"] = "nano";
  return headers;
}

function playIrisSegment(segment, voices, signal) {
  signal.throwIfAborted();
  return new Promise((resolve, reject) => {
    const utterance = new SpeechSynthesisUtterance(segment.text);
    utterance.lang = segment.lang;
    utterance.voice = voices.find(voice =>
      voice.lang.toLowerCase().startsWith(segment.lang.slice(0, 2).toLowerCase())) || null;
    function finish() {
      signal.removeEventListener("abort", cancel);
      resolve();
    }
    function cancel() {
      speechSynthesis.cancel();
      finish();
    }
    utterance.onstart = () => window.performance?.mark("iris:segment_start");
    utterance.onend = finish;
    utterance.onerror = event => {
      signal.removeEventListener("abort", cancel);
      if (signal.aborted) return resolve();
      const messages = {
        "not-allowed": "Trình duyệt chặn tự phát giọng. Bạn có thể bấm nghe lại.",
        "language-unavailable": "Thiết bị thiếu giọng đọc cho ngôn ngữ này.",
        "voice-unavailable": "Thiết bị chưa có giọng đọc dùng được.",
        "audio-hardware": "Thiết bị chưa phát được âm thanh. Hãy kiểm tra loa hoặc tai nghe."
      };
      reject(new Error(messages[event.error] || "Không phát được giọng. Bạn có thể bấm nghe lại."));
    };
    signal.addEventListener("abort", cancel, {once: true});
    speechSynthesis.speak(utterance);
  });
}

function encodeWav(parts, rate) {
  const size = parts.reduce((total, part) => total + part.length, 0);
  const buffer = new ArrayBuffer(44 + size * 2);
  const view = new DataView(buffer);
  const tag = (offset, value) => [...value].forEach((char, index) =>
    view.setUint8(offset + index, char.charCodeAt(0)));
  tag(0, "RIFF"); view.setUint32(4, 36 + size * 2, true); tag(8, "WAVE");
  tag(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true);
  view.setUint16(22, 1, true); view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true);
  view.setUint16(34, 16, true); tag(36, "data");
  view.setUint32(40, size * 2, true);
  let offset = 44;
  for (const part of parts) for (const sample of part) {
    const clipped = Math.max(-1, Math.min(1, sample));
    view.setInt16(offset, clipped < 0 ? clipped * 0x8000 : clipped * 0x7fff, true);
    offset += 2;
  }
  return new Blob([view], {type: "audio/wav"});
}

const irisGreeting = "Chào anh Vũ, anh cần gì không?";

function playGreeting(signal) {
  return playSpeech({
    audio: nanoEnabled && previewButton.dataset.wav,
    segments: [{text: irisGreeting, lang: "vi-VN"}]
  }, signal);
}

function greetIris(controller) {
  return runIrisStage("Đang chào", "Chưa phát được lời chào.", 10000, playGreeting, controller);
}

previewButton.hidden = !nanoEnabled;
previewButton.addEventListener("click", async () => {
  if (button.disabled || handsfreeButton.disabled || stream || handsfreeStream) {
    statusLine.textContent = "Hãy dừng thu âm hoặc tắt nghe Hey Iris trước khi nghe thử.";
    return;
  }
  prepareNano();
  previewButton.disabled = button.disabled = handsfreeButton.disabled = true;
  try {
    await greetIris();
    statusLine.textContent = "Sẵn sàng";
  } catch (error) {
    statusLine.textContent = error.message;
  } finally {
    previewButton.disabled = button.disabled = handsfreeButton.disabled = false;
  }
});
