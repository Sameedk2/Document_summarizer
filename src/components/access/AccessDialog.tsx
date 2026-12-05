import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/Button";
import { getToken, onAuthRequired, setToken } from "@/lib/auth";

/**
 * Opens when any API call returns 401 or 403. The current backend does not
 * require authentication, so this stays closed until a gateway or future
 * backend auth is introduced.
 */
export function AccessDialog() {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const queryClient = useQueryClient();
  const [value, setValue] = useState("");
  const [hasToken, setHasToken] = useState(false);

  useEffect(
    () =>
      onAuthRequired(() => {
        setHasToken(Boolean(getToken()));
        if (dialogRef.current && !dialogRef.current.open) dialogRef.current.showModal();
      }),
    [],
  );

  function save(event: FormEvent) {
    event.preventDefault();
    setToken(value);
    setValue("");
    dialogRef.current?.close();
    void queryClient.invalidateQueries();
  }

  function forget() {
    setToken(null);
    setHasToken(false);
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="access-title"
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-surface border border-line bg-sheet p-6 text-ink backdrop:bg-ink/40"
    >
      <form onSubmit={save} className="grid gap-4">
        <div>
          <h2 id="access-title" className="text-xl font-semibold tracking-tight">
            Access is required
          </h2>
          <p className="mt-1 text-muted">The server rejected the request. Enter an access token to continue.</p>
        </div>
        <div className="grid gap-2">
          <label htmlFor="access-token" className="text-sm font-medium">
            Access token
          </label>
          <input
            id="access-token"
            type="password"
            autoComplete="off"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            className="h-11 rounded-control border border-line bg-paper px-3 text-ink"
          />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          {hasToken && (
            <Button variant="ghost" size="sm" onClick={forget}>
              Remove saved token
            </Button>
          )}
          <Button variant="secondary" size="sm" onClick={() => dialogRef.current?.close()}>
            Cancel
          </Button>
          <Button type="submit" size="sm" disabled={!value.trim()}>
            Save token
          </Button>
        </div>
      </form>
    </dialog>
  );
}
