const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

async function main(nano) {
  let plays = 0;
  let greetingTest = false;
  const elements = new Map();
  const timers = new Map();
  let capture;
  const audio = {
    sampleRate: 16000,
    state: "running",
    decodeAudioData: async bytes => { assert.equal(bytes.byteLength, 1); return {}; },
    createBufferSource: () => ({
      connect() {}, disconnect() {},
      start() { plays++; this.onended(); }
    }),
    createMediaStreamSource: () => ({connect() {}}),
    createScriptProcessor: () => {
      capture = {connect() {}, disconnect() {}};
      return capture;
    },
    close: async () => {}
  };
  let timerId = 0;
  let pending;
  let stallTranscription = true;
  let completeTurn = false;
  let speechRequests = 0;
  let blockedPlayback = true;
  const spokenLanguages = [];
  const sandbox = vm.createContext({
    atob, AbortController, Blob, URLSearchParams, TextDecoder,
    location: {search: ""},
    window: {isSecureContext: true, addEventListener() {}},
    navigator: {onLine: true, mediaDevices: {
      getUserMedia: async () => ({getTracks: () => [{stop() {}}]})
    }},
    document: {getElementById(id) {
      if (!elements.has(id)) elements.set(id, {
        dataset: nano ? {nano: 'on', wav: 'YQ=='} : {},
        addEventListener(type, fn) { this[type] = fn; },
        setAttribute() {}
      });
      return elements.get(id);
    }},
    AudioContext: function() { return audio; },
    SpeechSynthesisUtterance: function(text) { this.text = text; },
    speechSynthesis: {
      getVoices: () => [],
      cancel() {},
      speak(utterance) {
        spokenLanguages.push(utterance.lang);
        if (blockedPlayback) utterance.onerror({error: "not-allowed"});
        else utterance.onend();
      }
    },
    fetch(path, options) {
      if (path === "/api/iris/cancel") return Promise.resolve({});
      if (path === "/api/voice" && !stallTranscription) {
        if (greetingTest && options.headers?.["X-Iris-Wake"]) {
          return Promise.resolve({ok: true, json: async () => ({
            text: "Hey Iris", wake: {matched: true, message: "", stop: false}
          })});
        }
        return Promise.resolve({ok: true, json: async () => ({text: "Lịch hôm nay"})});
      }
      if (path === "/api/iris/stream" && completeTurn) {
        const stream = ['data: {"kind":"voice_reply","reply":"Lịch sprint planning"}\n\n'];
        return Promise.resolve({ok: true, body: {getReader: () => ({
          cancel: async () => {}, read: async () => stream.length
            ? {value: Buffer.from(stream.shift()), done: false}
            : assert.fail("must speak before consolidation")
        })}});
      }
      if (path === "/api/iris/speech" && completeTurn) {
        speechRequests++;
        if (nano) assert.equal(options.headers["X-Iris-Audio"], "nano");
        if (nano && speechRequests === 1) {
          return Promise.resolve({ok: true, json: async () => ({audio: 'YQ==', segments: []})});
        }
        return Promise.resolve({ok: true, json: async () => ({segments: [
          {text: "Lịch ", lang: "vi-VN"}, {text: "sprint planning", lang: "en-US"}
        ]})});
      }
      pending = {path, signal: options.signal};
      return new Promise(() => {});
    },
    setTimeout(fn) { timers.set(++timerId, fn); return timerId; },
    clearTimeout(id) { timers.delete(id); }
  });
  for (const path of process.argv.slice(2)) {
    vm.runInContext(fs.readFileSync(path, "utf8"), sandbox);
  }
  const talk = elements.get("talk");
  sandbox.window.speechSynthesis = sandbox.speechSynthesis;
  const handsfree = elements.get("handsfree");
  const status = elements.get("status");
  if (nano) {
    const preview = elements.get("preview");
    assert.equal(preview.hidden, false);
    await preview.click();
    assert.equal(plays, 1);
    completeTurn = true;
    stallTranscription = false;
    await talk.click();
    await talk.click();
    await elements.get("replay").click();
    assert.equal(plays, 3);
    assert.equal(speechRequests, 1);
    assert.equal(elements.get("voice-source").textContent, "Trúc Ly · Nano");
    blockedPlayback = false;
    await sandbox.speakHandsfree("Đọc thử", new AbortController().signal);
    assert.match(elements.get("voice-source").textContent, /dự phòng/);
    assert.equal(spokenLanguages.length, 2);
    return;
  }
  await handsfree.click();
  await talk.click();
  assert.equal(handsfree.disabled, true);
  assert.match(handsfree.textContent, /Bật nghe/);
  const first = talk.click();
  await new Promise(setImmediate);
  assert.match(status.textContent, /nhận dạng giọng nói/);
  assert.equal(pending.path, "/api/voice");
  [...timers.values()][0]();
  await first;
  assert.equal(pending.signal.aborted, true);
  assert.match(status.textContent, /Nhận dạng giọng nói quá lâu/);
  assert.equal(talk.disabled, false);
  assert.equal(talk.textContent, "Nhấn để thử lại");
  stallTranscription = false;
  await talk.click();
  const second = talk.click();
  await new Promise(setImmediate);
  assert.equal(status.textContent, "Đang hỏi Waku");
  assert.equal(pending.path, "/api/iris/stream");
  [...timers.values()][0]();
  await second;
  assert.equal(pending.signal.aborted, true);
  assert.match(status.textContent, /Waku trả lời quá lâu/);
  assert.equal(talk.disabled, false);

  stallTranscription = true;
  await handsfree.click();
  const frame = samples => ({inputBuffer: {getChannelData: () => samples}});
  capture.onaudioprocess(frame([0.5]));
  for (let i = 0; i < 5; i++) capture.onaudioprocess(frame([0]));
  assert.match(status.textContent, /nhận dạng giọng nói/);
  [...timers.values()][0]();
  await new Promise(setImmediate);
  assert.equal(pending.signal.aborted, true);
  assert.match(status.textContent, /Nhận dạng giọng nói quá lâu/);
  assert.match(handsfree.textContent, /Bật nghe/);
  stallTranscription = false;
  completeTurn = true;
  await talk.click();
  await talk.click();
  assert.match(status.textContent, /Trình duyệt chặn tự phát giọng/);
  assert.equal(elements.get("reply").textContent, "Lịch sprint planning");
  assert.equal(elements.get("replay").hidden, false);
  blockedPlayback = false;
  await elements.get("replay").click();
  assert.equal(status.textContent, "Sẵn sàng");
  assert.deepEqual(spokenLanguages, ["vi-VN", "vi-VN", "en-US"]);
  assert.equal(speechRequests, 1);
  greetingTest = true;
  await talk.click();
  await talk.click();
  assert.equal(spokenLanguages.length, 4);
  await handsfree.click();
  capture.onaudioprocess(frame([0.5]));
  for (let i = 0; i < 5; i++) capture.onaudioprocess(frame([0]));
  await new Promise(setImmediate);
  assert.equal(elements.get("reply").textContent, "Chào anh Vũ, anh cần gì không?");
  assert.equal(spokenLanguages.length, 5);
  assert.equal(speechRequests, 1);
}

main(false).then(() => main(true)).catch(error => { console.error(error); process.exitCode = 1; });
