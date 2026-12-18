const handsfreeButton = document.getElementById("handsfree");
const handsfreeStatus = document.getElementById("status");
const handsfreeTranscript = document.getElementById("transcript");
const handsfreeReply = document.getElementById("reply");
let handsfreeContext = null, handsfreeStream = null, handsfreeProcessor = null;
let handsfreeFrames = [], handsfreeQuiet = 0, handsfreeBusy = false;
let irisFollowupUntil = 0, irisSpeaking = false;
let irisFollowupTimer = null;
let handsfreeAbortController = null;
const handsfreeCorrectedSpeech =
  new URLSearchParams(location.search).get("pronunciation") === "corrected";

window.addEventListener("offline", () => {
  discardHandsfreeRequest();
  if (handsfreeStream) handsfreeStatus.textContent = "Mất mạng. Thử lại khi có kết nối.";
});
window.addEventListener("online", () => {
  if (handsfreeStream) handsfreeStatus.textContent = "Đang chờ Hey Iris";
});

handsfreeButton.addEventListener("click", async () => {
  if (handsfreeStream) {
    stopHandsfree();
    handsfreeStatus.textContent = "Sẵn sàng";
    return;
  }
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    handsfreeStatus.textContent = "Microphone cần HTTPS và quyền truy cập";
    return;
  }
  try {
    button.disabled = true;
    handsfreeButton.disabled = true;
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
  } finally {
    button.disabled = false;
    handsfreeButton.disabled = false;
  }
});

function captureHandsfreeFrame(event) {
  if (!navigator.onLine) {
    handsfreeFrames = [];
    handsfreeQuiet = 0;
    return;
  }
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
  if (handsfreeBusy || !navigator.onLine) return;
  handsfreeBusy = true;
  const controller = new AbortController();
  handsfreeAbortController = controller;
  try {
    const transcription = await runIrisStage(
      "Đang nhận dạng giọng nói", "Nhận dạng giọng nói quá lâu. Bạn có thể thử lại.", 30000,
      () => fetch("/api/voice", {
        method: "POST", body: encodeHandsfreeWav(frames, rate), signal: controller.signal
      }).then(response => response.json()), controller
    );
    if (controller.signal.aborted) return;
    if (transcription.error) throw new Error(transcription.error);
    if (!transcription.text) return;

    const wake = await runIrisStage(
      "Đang kiểm tra Hey Iris", "Kiểm tra Hey Iris quá lâu. Bạn có thể thử lại.", 10000,
      signal => fetch("/api/iris/wake", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({text: transcription.text}), signal
      }).then(response => response.json()), controller
    );
    if (controller.signal.aborted) return;
    if (wake.stop) {
      irisFollowupUntil = 0;
      clearTimeout(irisFollowupTimer);
      void fetch("/api/iris/cancel", {method: "POST"}).catch(() => {});
      handsfreeStatus.textContent = "Đang chờ Hey Iris";
      return;
    }
    if (Date.now() < irisFollowupUntil) {
      handsfreeTranscript.textContent = transcription.text;
      await answerHandsfreeIris(transcription.text, controller);
      return;
    }
    if (!wake.matched) return;

    handsfreeTranscript.textContent = transcription.text;
    if (wake.message) await answerHandsfreeIris(wake.message, controller);
    else await playHandsfreeReply("Chào anh Vũ, anh cần gì không?", controller);
    armIrisFollowup();
  } catch (error) {
    if (handsfreeAbortController === controller && error.name !== "AbortError") {
      stopHandsfree();
      handsfreeStatus.textContent = error.message;
      button.textContent = "Nhấn để thử lại";
    }
  } finally {
    if (handsfreeAbortController === controller) {
      handsfreeAbortController = null;
      handsfreeBusy = false;
      if (handsfreeStream && navigator.onLine) handsfreeStatus.textContent = "Đang chờ Hey Iris";
    }
  }
}

async function answerHandsfreeIris(message, controller) {
  const spoken = await runIrisStage(
    "Đang hỏi Waku", "Waku trả lời quá lâu. Bạn có thể thử lại.", 60000,
    signal => askHandsfreeIris(message, signal), controller
  );
  if (controller.signal.aborted) return;
  await playHandsfreeReply(spoken, controller);
}

function playHandsfreeReply(text, controller) {
  return runIrisStage(
    "Đang đọc câu trả lời", "Phát giọng nói quá lâu. Bạn có thể đọc câu trả lời bên dưới.", 60000,
    signal => speakHandsfree(text, signal), controller
  );
}

async function askHandsfreeIris(message, signal) {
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
      if (data.kind === "done") {
        if (signal.aborted) return;
        if (data.error) throw new Error(data.error);
        answer = data.reply || "";
        showConfirmationWarning(data.confirmation);
      }
    }
  }
  if (!answer) throw new Error("Waku trả lời rỗng");
  if (signal.aborted) return;
  handsfreeReply.textContent = answer;
  const spoken = [confirmationWarning.hidden ? "" : confirmationWarning.textContent, answer]
    .filter(Boolean).join(". ");
  rememberIrisSpeech(confirmationWarning.hidden ? spoken : "");
  return spoken;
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

async function speakHandsfree(text, signal) {
  if (!window.speechSynthesis) throw new Error("Trình duyệt này không hỗ trợ phát giọng nói.");
  const response = await fetch("/api/iris/speech", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({text, corrected: handsfreeCorrectedSpeech}), signal
  });
  if (!response.ok) throw new Error("Chưa chuẩn bị được giọng đọc. Bạn có thể bấm nghe lại.");
  const {segments} = await response.json();
  if (signal.aborted) return;
  cachedIrisSpeech = {text, segments};
  const voices = speechSynthesis.getVoices();
  speechSynthesis.cancel();
  irisSpeaking = true;
  try {
    for (const segment of segments) {
      if (signal.aborted) return;
      await playIrisSegment(segment, voices, signal);
    }
  } finally {
    irisSpeaking = false;
  }
}

function discardHandsfreeRequest() {
  clearTimeout(irisFollowupTimer);
  irisFollowupUntil = 0;
  handsfreeFrames = [];
  handsfreeQuiet = 0;
  handsfreeBusy = false;
  if (handsfreeAbortController) handsfreeAbortController.abort();
  handsfreeAbortController = null;
  if (window.speechSynthesis) speechSynthesis.cancel();
  irisSpeaking = false;
  void fetch("/api/iris/cancel", {method: "POST"}).catch(() => {});
}

function stopHandsfree() {
  discardHandsfreeRequest();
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
