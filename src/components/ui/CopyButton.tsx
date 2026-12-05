import { Check, Copy } from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { Button } from "./Button";
import { useToast } from "./Toast";

interface Props {
  /** Text to copy, or a function that produces it on click. */
  text: string | (() => string);
  label: string;
  copiedLabel: string;
  variant?: "secondary" | "ghost";
}

const CONFIRM_MS = 2_000;

export function CopyButton({ text, label, copiedLabel, variant = "secondary" }: Props) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const toast = useToast();

  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    try {
      await navigator.clipboard.writeText(typeof text === "function" ? text() : text);
      setCopied(true);
      toast(copiedLabel);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), CONFIRM_MS);
    } catch {
      toast("Copying is blocked by the browser. Select the text and copy it manually.", "danger");
    }
  }

  return (
    <Button
      size="sm"
      variant={variant}
      onClick={copy}
      icon={copied ? <Check size={16} aria-hidden /> : <Copy size={16} aria-hidden />}
    >
      {copied ? "Copied" : label}
    </Button>
  );
}
