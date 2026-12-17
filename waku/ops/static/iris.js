let context = null, stream = null, processor = null, chunks = [];
const button = document.getElementById("talk");
const statusLine = document.getElementById("status");
const transcript = document.getElementById("transcript");
const reply = document.getElementById("reply");
const confirmationWarning = document.getElementById("confirmation-warning");
const correctedSpeech = new URLSearchParams(location.search).get("pronunciation") === "corrected";

function showConfirmationWarning(confirmation) {
  confirmationWarning.textContent = confirmation?.warning || "";
  confirmationWarning.hidden = !confirmation?.warning;
}
let irisPttExpiry = null;

button.addEventListener("click", async () => {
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
  statusLine.textContent = "Đang chuyển lời nói thành chữ";
  try {
    const result = await fetch("/api/voice", {
      method: "POST", body: encodeWav(chunks, rate)
    }).then(response => response.json());
    if (result.error) throw new Error(result.error);
    transcript.textContent = result.text || "Không nhận được lời nói";
    if (!result.text) return;
    statusLine.textContent = "Đang hỏi Waku";
    const answer = await askIris(result.text);
    reply.textContent = answer;
    const spoken = [confirmationWarning.hidden ? "" : confirmationWarning.textContent, answer]
      .filter(Boolean).join(". ");
    await speak(spoken);
    clearTimeout(irisPttExpiry);
    irisPttExpiry = setTimeout(
      () => fetch("/api/iris/cancel", {method: "POST"}), 8000
    );
    statusLine.textContent = "Sẵn sàng";
  } catch (error) {
    reply.textContent = error.message;
    statusLine.textContent = "Không hoàn thành được yêu cầu";
  } finally {
    chunks = [];
    button.disabled = false;
    button.textContent = "Nhấn để nói";
  }
}

async function askIris(message) {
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
  return answer;
}

async function speak(text) {
  if (!("speechSynthesis" in window)) return;
  const response = await fetch("/api/iris/speech", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({text, corrected: correctedSpeech})
  });
  const {segments} = await response.json();
  const voices = speechSynthesis.getVoices();
  speechSynthesis.cancel();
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
