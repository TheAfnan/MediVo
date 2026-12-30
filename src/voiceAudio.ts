import { requestHeaders } from "./preview";
export const limit = 25;
export const pcm = (data: Float32Array, rate: number) => {
  const count = Math.min(
    limit * 16000,
    Math.floor((data.length * 16000) / rate),
  );
  const buf = new ArrayBuffer(44 + 2 * count);
  const v = new DataView(buf);
  function ascii(i: number, s: string) {
    for (const ch of s) v.setUint8(i++, ch.charCodeAt(0));
  }
  ascii(0, "RIFF");
  v.setUint32(4, buf.byteLength - 8, true);
  ascii(8, "WAVEfmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, 16000, true);
  v.setUint32(28, 32000, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  ascii(36, "data");
  v.setUint32(40, 2 * count, true);
  for (let i = 0; i < count; i++) {
    const a = Math.floor((i * rate) / 16000),
      b = Math.max(a + 1, Math.floor(((i + 1) * rate) / 16000));
    let sum = 0;
    for (let j = a; j < b; j++) sum += data[j];
    v.setInt16(
      44 + 2 * i,
      Math.round(Math.max(-1, Math.min(1, sum / (b - a))) * 32767),
      true,
    );
  }
  return new Blob([buf], { type: "audio/wav" });
};
// Only use an installed, local voice. A network TTS voice could send
// appointment details to an additional provider without the user's consent.
export function localVoice(lang: string) {
  if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return;
  const language = lang === "en" ? "en" : "hi";
  try {
    const voices = window.speechSynthesis
      .getVoices()
      .filter(
        (v) =>
          v.localService === true &&
          v.lang.toLowerCase().split(/[-_]/)[0] === language,
      );
    return (
      voices.find(
        (v) => v.lang.toLowerCase().replace("_", "-") === language + "-in",
      ) ?? voices[0]
    );
  } catch {
    return;
  }
}
export class AudioDesk {
  private cancelVoice: (() => void) | null = null;
  async readText(voice: SpeechSynthesisVoice, text: string): Promise<boolean> {
    this.stopSound();
    return new Promise((resolve) => {
      const synth = window.speechSynthesis;
      const item = new SpeechSynthesisUtterance(text);
      item.voice = voice;
      item.lang = voice.lang;
      let started = false;
      let settled = false;
      const finish = (ok: boolean, cancel = false) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        this.cancelVoice = null;
        item.onstart = item.onend = item.onerror = null;
        if (cancel) synth.cancel();
        resolve(ok);
      };
      // Some browsers list voices that cannot actually start on this device.
      let timer = setTimeout(() => finish(false, true), 3000);
      this.cancelVoice = () => finish(true, true);
      item.onstart = () => {
        started = true;
        clearTimeout(timer);
        timer = setTimeout(() => finish(true, true), 90000);
      };
      item.onend = () => finish(true);
      item.onerror = () => finish(started);
      try {
        synth.speak(item);
      } catch {
        finish(false);
      }
    });
  }
  ctx: AudioContext | null = null;
  playing: AudioBufferSourceNode | null = null;
  recording: MediaStream | null = null;
  source: MediaStreamAudioSourceNode | null = null;
  micNode: AudioWorkletNode | ScriptProcessorNode | null = null;
  parts: Float32Array[] = [];
  frames = 0;
  generation = 0;
  async unlock() {
    if (!window.AudioContext) throw Error("speaker_down");
    if (!this.ctx || this.ctx.state === "closed") this.ctx = new AudioContext();
    if (this.ctx.state !== "running") await this.ctx.resume();
    return this.ctx;
  }
  stopSound() {
    this.cancelVoice?.();
    if (this.playing) {
      this.playing.onended = null;
      this.playing.stop();
      this.playing.disconnect();
      this.playing = null;
    }
  }
  async play(
    data: ArrayBuffer | AudioBuffer,
    done: () => void,
    valid: () => boolean,
  ) {
    const context = await this.unlock();
    const sound =
      data instanceof AudioBuffer ? data : await context.decodeAudioData(data);
    if (!valid()) return;
    this.stopSound();
    const playback = context.createBufferSource();
    playback.buffer = sound;
    playback.connect(context.destination);
    this.playing = playback;
    playback.onended = () => {
      playback.disconnect();
      this.playing = null;
      done();
    };
    playback.start();
  }
  async record(meter: (rms: number) => void, end: () => void) {
    const id = ++this.generation;
    const context = await this.unlock();
    if (!navigator.mediaDevices?.getUserMedia) throw Error("permission");
    // Fetch and register the processor before the stream opens. Otherwise the
    // microphone can already be delivering the first word while we load it.
    let processor: AudioWorkletNode | null = null;
    try {
      await context.audioWorklet.addModule("/mic.js");
      if (id !== this.generation) return;
      processor = new AudioWorkletNode(context, "medivo-capture", {
        numberOfOutputs: 0,
      });
    } catch {
      // Older browsers can still record through ScriptProcessor below.
    }
    if (id !== this.generation) return;
    const stream = await navigator.mediaDevices
      .getUserMedia({
        audio: {
          channelCount: 1,
          // Recording stops playback first. Avoid conferencing filters that
          // suppress short syllables at the beginning of a request.
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      })
      .catch((error) => {
        processor?.port.close();
        throw error;
      });
    if (id !== this.generation) {
      stream.getTracks().forEach((t) => t.stop());
      processor?.port.close();
      return;
    }
    this.recording = stream;
    const source = context.createMediaStreamSource(stream);
    this.source = source;
    const push = (part: Float32Array) => {
      if (this.generation !== id || !this.recording) return;
      this.parts.push(part);
      this.frames += part.length;
      let sum = 0;
      for (const v of part) sum += v * v;
      meter(Math.sqrt(sum / part.length));
      if (this.frames >= limit * context.sampleRate) end();
    };
    if (processor) {
      processor.port.onmessage = (e) => push(e.data);
      this.micNode = processor;
      source.connect(processor);
    } else {
      const node = context.createScriptProcessor(2048, 1, 1);
      node.onaudioprocess = (e) =>
        push(new Float32Array(e.inputBuffer.getChannelData(0)));
      this.micNode = node;
      source.connect(node);
      node.connect(context.destination);
    }
    stream.getAudioTracks()[0].onended = end;
  }
  finish(send = false) {
    ++this.generation;
    this.recording?.getTracks().forEach((t) => {
      t.onended = null;
      t.stop();
    });
    this.recording = null;
    this.source?.disconnect();
    this.micNode?.disconnect();
    if (this.micNode && "port" in this.micNode) this.micNode.port.close();
    this.micNode = null;
    this.source = null;
    let blob: Blob | undefined;
    if (send && this.ctx) {
      const samples = new Float32Array(this.frames);
      let i = 0;
      for (const block of this.parts) {
        samples.set(block, i);
        i += block.length;
      }
      blob = pcm(samples, this.ctx.sampleRate);
    }
    this.parts = [];
    this.frames = 0;
    return blob;
  }
  async upload(file: File) {
    if (file.size > 6000000) throw Error("too_long");
    const ctx = await this.unlock();
    const data = await file.arrayBuffer();
    // Avoid decoding 16 kHz audio at the output device rate and downsampling it
    // again. Even tiny changes can distort a short spoken confirmation.
    if (data.byteLength >= 44 && data.byteLength % 2 === 0) {
      const h = new DataView(data);
      if (
        h.getUint32(0) === 0x52494646 &&
        h.getUint32(4, true) === data.byteLength - 8 &&
        h.getUint32(8) === 0x57415645 &&
        h.getUint32(12) === 0x666d7420 &&
        h.getUint32(16, true) === 16 &&
        h.getUint16(20, true) === 1 &&
        h.getUint16(22, true) === 1 &&
        h.getUint32(24, true) === 16000 &&
        h.getUint32(28, true) === 32000 &&
        h.getUint16(32, true) === 2 &&
        h.getUint16(34, true) === 16 &&
        h.getUint32(36) === 0x64617461 &&
        h.getUint32(40, true) === data.byteLength - 44
      ) {
        if (data.byteLength - 44 > limit * 32000) throw Error("too_long");
        return new Blob([data], { type: "audio/wav" });
      }
    }
    let audio;
    try {
      audio = await ctx.decodeAudioData(data);
    } catch {
      throw Error("invalid_audio");
    }
    if (audio.duration > limit) throw Error("too_long");
    return pcm(audio.getChannelData(0), audio.sampleRate);
  }
  dispose() {
    this.stopSound();
    this.finish();
    if (this.ctx && this.ctx.state !== "closed") void this.ctx.close();
    this.ctx = null;
  }
}
export async function soundRequest(
  url: string,
  body: Blob | object,
  signal: AbortSignal,
  localPlayback = false,
) {
  const response = await fetch("/api/voice/" + url, {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "content-type": body instanceof Blob ? "audio/wav" : "application/json",
      ...requestHeaders,
      ...(localPlayback ? { accept: "application/json" } : {}),
    },
    body: body instanceof Blob ? body : JSON.stringify(body),
    signal,
  });
  if (!response.ok)
    throw Error((await response.json().catch(() => ({}))).error || "network");
  return response;
}
