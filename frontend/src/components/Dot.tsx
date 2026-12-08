export type Tone = "red" | "yellow" | "green";

const TONES: Record<Tone, string> = {
  red: "bg-destructive",
  yellow: "bg-warning",
  green: "bg-positive",
};

export function Dot({ tone }: { tone: Tone }) {
  return <span className={`mt-[7px] inline-block size-2.5 shrink-0 rounded-full ${TONES[tone]}`} />;
}
