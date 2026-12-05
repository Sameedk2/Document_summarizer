import { useEffect, useState } from "react";

/** Whole seconds since `active` became true. */
export function useElapsedSeconds(active: boolean): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!active) {
      setSeconds(0);
      return;
    }
    const started = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [active]);
  return seconds;
}

/** Counts down from `from` seconds to zero; returns 0 when `from` is null. */
export function useCountdown(from: number | null): number {
  const [remaining, setRemaining] = useState(from ?? 0);
  useEffect(() => {
    setRemaining(from ?? 0);
    if (!from) return;
    const timer = setInterval(() => setRemaining((value) => Math.max(0, value - 1)), 1000);
    return () => clearInterval(timer);
  }, [from]);
  return remaining;
}
