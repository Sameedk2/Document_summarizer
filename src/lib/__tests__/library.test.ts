import { beforeEach, describe, expect, it } from "vitest";
import { LIBRARY_KEY, LIBRARY_LIMIT, library, type LibraryEntry } from "@/lib/library";

const entry = (id: string): LibraryEntry => ({
  id, filename: `${id}.pdf`, fileType: "pdf", sizeBytes: 10, addedAt: "2026-10-03T09:30:00Z",
});

beforeEach(() => {
  localStorage.clear();
  library.reset();
});

describe("library store", () => {
  it("adds newest first and de-duplicates by id", () => {
    library.add(entry("a"));
    library.add(entry("b"));
    library.add(entry("a"));
    expect(library.getSnapshot().map((e) => e.id)).toEqual(["a", "b"]);
  });

  it("persists to localStorage and reloads", () => {
    library.add(entry("a"));
    library.reset();
    expect(library.getSnapshot()).toHaveLength(1);
    expect(JSON.parse(localStorage.getItem(LIBRARY_KEY)!)).toHaveLength(1);
  });

  it("returns a stable snapshot reference until something changes", () => {
    library.add(entry("a"));
    expect(library.getSnapshot()).toBe(library.getSnapshot());
  });

  it("notifies subscribers", () => {
    let calls = 0;
    const off = library.subscribe(() => calls++);
    library.add(entry("a"));
    library.remove("a");
    off();
    library.add(entry("b"));
    expect(calls).toBe(2);
  });

  it("caps the list length", () => {
    for (let i = 0; i < LIBRARY_LIMIT + 5; i++) library.add(entry(String(i)));
    expect(library.getSnapshot()).toHaveLength(LIBRARY_LIMIT);
  });

  it("ignores corrupted storage", () => {
    localStorage.setItem(LIBRARY_KEY, "{not json");
    library.reset();
    expect(library.getSnapshot()).toEqual([]);
    localStorage.setItem(LIBRARY_KEY, JSON.stringify([{ id: 1 }, entry("ok")]));
    library.reset();
    expect(library.getSnapshot().map((e) => e.id)).toEqual(["ok"]);
  });

  it("removes and clears", () => {
    library.add(entry("a"));
    library.add(entry("b"));
    library.remove("a");
    expect(library.getSnapshot().map((e) => e.id)).toEqual(["b"]);
    library.clear();
    expect(library.getSnapshot()).toEqual([]);
  });
});
