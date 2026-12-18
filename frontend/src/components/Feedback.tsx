export function Failed({ message = "Can't reach the API" }: { message?: string }) {
  return <p className="px-1 text-destructive">{message}</p>;
}

/** A short note after an action, at the top of the screen; `undo` adds a button to take the
 * action back. */
export function Toast({ text, undo }: { text: string; undo?: () => void }) {
  return (
    <div
      role="status"
      className={`fixed top-16 left-1/2 z-30 flex -translate-x-1/2 max-w-[calc(100vw-32px)] items-center gap-4 rounded-full bg-foreground py-2 text-[14px] text-card shadow-lg ${undo ? "pr-2 pl-4" : "px-4"}`}
    >
      {text}
      {undo && (
        <button onClick={undo} className="rounded-full bg-[rgba(255,255,255,.16)] px-3 py-1 font-semibold">
          Undo
        </button>
      )}
    </div>
  );
}
