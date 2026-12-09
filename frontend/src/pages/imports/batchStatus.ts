import type { BatchStatus } from "../../api/client";
import type { Tone } from "../../components/Dot";

/** How each batch status reads on screen: its words, text colour and dot. */
export const BATCH_STATUS: Record<BatchStatus, { text: string; className: string; tone: Tone }> = {
  staged: { text: "To review", className: "text-warning", tone: "yellow" },
  committed: { text: "Committed", className: "text-muted-foreground", tone: "green" },
  rejected: { text: "Rejected", className: "text-destructive", tone: "red" },
};
