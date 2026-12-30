import { useEffect, useRef, useState } from "react";
import { clearArea, queryArea, valid, type Located, type Point } from "./geo";
export type Failure = "denied" | "timeout" | "unavailable";
export type PositionState =
  | { status: "idle" | "locating" | "searching" | Failure }
  | { status: "ready"; data: Located };
export function getPoint(): Promise<{ origin: Point; accuracy: number }> {
  return new Promise((resolve, reject) => {
    if (!window.isSecureContext || !navigator.geolocation)
      return reject("unavailable");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        const origin: Point = [coords.latitude, coords.longitude];
        if (!valid(origin) || !Number.isFinite(coords.accuracy))
          return reject("unavailable");
        resolve({ origin, accuracy: coords.accuracy });
      },
      (e) =>
        reject(
          e.code === 1 ? "denied" : e.code === 3 ? "timeout" : "unavailable",
        ),
      { enableHighAccuracy: true, maximumAge: 0, timeout: 12000 },
    );
  });
}
export function usePosition() {
  const [state, set] = useState<PositionState>({ status: "idle" });
  const request = useRef<AbortController | null>(null);
  function clear() {
    request.current?.abort();
    request.current = null;
    clearArea();
    set({ status: "idle" });
  }
  useEffect(
    () => () => {
      request.current?.abort();
      clearArea();
    },
    [],
  );
  useEffect(() => {
    if (state.status !== "ready") return;
    const id = window.setTimeout(clear, 300000);
    return () => window.clearTimeout(id);
  }, [state]);
  async function locate(): Promise<PositionState> {
    request.current?.abort();
    const ctrl = (request.current = new AbortController());
    set({ status: "locating" });
    let result: PositionState;
    try {
      const position = await getPoint();
      if (ctrl.signal.aborted) return { status: "idle" };
      if (document.hidden) {
        clear();
        return { status: "idle" };
      }
      set({ status: "searching" });
      const timeout = new AbortController();
      const id = setTimeout(() => timeout.abort(), 10000);
      ctrl.signal.addEventListener("abort", () => timeout.abort(), {
        once: true,
      });
      const data: Located = {
        ...position,
        items: [],
        partial: false,
        at: Date.now(),
      };
      try {
        data.items = await queryArea(position.origin, timeout.signal);
      } catch {
        data.partial = true;
      } finally {
        clearTimeout(id);
      }
      result = { status: "ready", data };
    } catch (e) {
      result = {
        status: e === "denied" || e === "timeout" ? e : "unavailable",
      };
    }
    if (ctrl.signal.aborted) return { status: "idle" };
    set(result);
    return result;
  }
  return { state, locate, clear };
}
