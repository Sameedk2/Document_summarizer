import type { DocumentType } from "@/lib/api/types";

/**
 * The backend has no "list documents" endpoint, so this browser remembers the
 * documents it uploaded. Live status always comes from GET /documents/{id}.
 */
export interface LibraryEntry {
  id: string;
  filename: string;
  fileType: DocumentType;
  sizeBytes: number;
  addedAt: string;
}

export const LIBRARY_KEY = "marginalia.library.v1";
export const LIBRARY_LIMIT = 30;

const EMPTY: LibraryEntry[] = [];
let cache: LibraryEntry[] | null = null;
const listeners = new Set<() => void>();

function isEntry(value: unknown): value is LibraryEntry {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.id === "string" &&
    typeof v.filename === "string" &&
    typeof v.fileType === "string" &&
    typeof v.sizeBytes === "number" &&
    typeof v.addedAt === "string"
  );
}

function load(): LibraryEntry[] {
  try {
    const raw = localStorage.getItem(LIBRARY_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter(isEntry).slice(0, LIBRARY_LIMIT) : EMPTY;
  } catch {
    return EMPTY;
  }
}

function commit(next: LibraryEntry[]): void {
  cache = next;
  try {
    localStorage.setItem(LIBRARY_KEY, JSON.stringify(next));
  } catch {
    /* storage unavailable or full: keep the in-memory list for this session */
  }
  listeners.forEach((listener) => listener());
}

export const library = {
  getSnapshot(): LibraryEntry[] {
    if (cache === null) cache = load();
    return cache;
  },
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  add(entry: LibraryEntry): void {
    const rest = library.getSnapshot().filter((item) => item.id !== entry.id);
    commit([entry, ...rest].slice(0, LIBRARY_LIMIT));
  },
  remove(id: string): void {
    commit(library.getSnapshot().filter((item) => item.id !== id));
  },
  clear(): void {
    commit([]);
  },
  /** Test helper: drop the in-memory cache so the next read hits storage. */
  reset(): void {
    cache = null;
  },
};

export function getServerSnapshot(): LibraryEntry[] {
  return EMPTY;
}
