import { useSyncExternalStore } from "react";
import { getServerSnapshot, library } from "@/lib/library";

export function useLibrary() {
  return useSyncExternalStore(library.subscribe, library.getSnapshot, getServerSnapshot);
}
