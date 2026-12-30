// Never request a URL containing a location, distance or hospital ID. On a device
// without a local speech voice, decode just the selected clips of the public pack.
import enUrl from "./near-en.bin?url";
import hiUrl from "./near-hi.bin?url";
import type { HospitalAnswer } from "./Hospitals";
import { ranked } from "./geo";
import type { PositionState } from "./position";
const packs = new Map<string, ArrayBuffer>();
export async function nearAudio(
  context: AudioContext,
  state: PositionState,
  answer: HospitalAnswer,
  lang: string,
  signal: AbortSignal,
) {
  const url = lang === "en" ? enUrl : hiUrl;
  let data = packs.get(url);
  if (!data) {
    const res = await fetch(url, { signal, credentials: "omit" });
    if (!res.ok) throw Error("voice");
    data = await res.arrayBuffer();
    packs.set(url, data);
  }
  const start = 4 + new DataView(data).getUint32(0, true);
  const index = JSON.parse(new TextDecoder().decode(data.slice(4, start)));
  const item =
    state.status === "ready"
      ? ranked(state.data, answer.catalog, answer)[answer.pick ?? 0]
      : undefined;
  const keys = item
    ? [
        ...(item.facility ? [item.id] : []),
        "distance",
        item.km < 0.1 ? "veryClose" : String(Math.round(item.km * 10)),
        lang === "mix" ? "mix" : "directions",
      ]
    : [state.status === "ready" ? "empty" : "permission"];
  const clips = await Promise.all(
    keys.map((key) => {
      const [lo, hi] = index[key];
      return context.decodeAudioData(data.slice(start + lo, start + hi));
    }),
  );
  const pause = Math.round(context.sampleRate * 0.11);
  const buffer = context.createBuffer(
    1,
    clips.reduce((n, c) => n + c.length + pause, 0),
    context.sampleRate,
  );
  let at = 0;
  for (const clip of clips) {
    buffer.copyToChannel(clip.getChannelData(0), 0, at);
    at += clip.length + pause;
  }
  return buffer;
}
