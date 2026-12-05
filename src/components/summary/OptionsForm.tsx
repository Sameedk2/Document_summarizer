import { Button } from "@/components/ui/Button";
import { ChoiceList } from "@/components/ui/ChoiceList";
import { Segmented, type Choice } from "@/components/ui/Segmented";
import { SwitchRow } from "@/components/ui/SwitchRow";
import type { SummarizationOptions, SummaryLength, SummaryStyle } from "@/lib/api/types";

const LENGTHS: Choice<SummaryLength>[] = [
  { value: "short", label: "Short", hint: "Two to three sentences and a few key points." },
  { value: "medium", label: "Medium", hint: "One paragraph and five to eight key points." },
  { value: "detailed", label: "Detailed", hint: "Two to three paragraphs and up to fifteen key points." },
];

const STYLES: Choice<SummaryStyle>[] = [
  { value: "professional", label: "Professional", hint: "Clear, neutral business prose." },
  { value: "simple", label: "Simple", hint: "Plain language for non-experts." },
  { value: "technical", label: "Technical", hint: "Precise terms and quantitative detail." },
  { value: "executive", label: "Executive", hint: "Conclusions, impact and risks first." },
];

interface Props {
  value: SummarizationOptions;
  onChange: (value: SummarizationOptions) => void;
  onSubmit: () => void;
  generating: boolean;
}

export function OptionsForm({ value, onChange, onSubmit, generating }: Props) {
  const set = <K extends keyof SummarizationOptions>(key: K, next: SummarizationOptions[K]) =>
    onChange({ ...value, [key]: next });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      aria-label="Summary settings"
      className="self-start rounded-surface bg-sheet p-5 lg:sticky lg:top-24"
    >
      <fieldset disabled={generating} className="grid min-w-0 gap-6 disabled:opacity-60">
        <Segmented legend="Length" name="length" value={value.length} options={LENGTHS} onChange={(v) => set("length", v)} />
        <ChoiceList legend="Style" name="style" value={value.style} options={STYLES} onChange={(v) => set("style", v)} />
        <fieldset className="min-w-0">
          <legend className="mb-1 text-sm font-medium">Include</legend>
          <SwitchRow label="Key points" checked={value.include_key_points} onChange={(v) => set("include_key_points", v)} />
          <SwitchRow label="Topics" checked={value.include_topics} onChange={(v) => set("include_topics", v)} />
          <SwitchRow label="Action items" checked={value.include_action_items} onChange={(v) => set("include_action_items", v)} />
          <SwitchRow label="Source references" checked={value.include_source_references} onChange={(v) => set("include_source_references", v)} />
        </fieldset>
      </fieldset>
      <Button type="submit" className="mt-6 w-full" loading={generating}>
        {generating ? "Generating" : "Generate summary"}
      </Button>
    </form>
  );
}
