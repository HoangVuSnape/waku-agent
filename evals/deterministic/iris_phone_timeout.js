const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

async function main() {
  const elements = new Map();
  const timers = new Map();
  let capture;
  const audio = {
    sampleRate: 16000,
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
  const sandbox = vm.createContext({
    AbortController, Blob, URLSearchParams, TextDecoder,
    location: {search: ""},
    window: {isSecureContext: true, addEventListener() {}},
    navigator: {onLine: true, mediaDevices: {
      getUserMedia: async () => ({getTracks: () => [{stop() {}}]})
    }},
    document: {getElementById(id) {
      if (!elements.has(id)) elements.set(id, {
        addEventListener(type, fn) { this[type] = fn; },
        setAttribute() {}
      });
      return elements.get(id);
    }},
    AudioContext: function() { return audio; },
    fetch(path, options) {
      if (path === "/api/iris/cancel") return Promise.resolve({});
      if (path === "/api/voice" && !stallTranscription) {
        return Promise.resolve({ok: true, json: async () => ({text: "Lịch hôm nay"})});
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
  const handsfree = elements.get("handsfree");
  const status = elements.get("status");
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
}

main().catch(error => { console.error(error); process.exitCode = 1; });
