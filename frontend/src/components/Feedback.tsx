export function Failed({ message = "Can't reach the API" }: { message?: string }) {
  return <p className="px-1 text-destructive">{message}</p>;
}

/** A short note after an action, at the top of the screen. */
export function Toast({ text }: { text: string }) {
  return (
    <div
      role="status"
      className="fixed top-16 left-1/2 z-30 -translate-x-1/2 rounded-full bg-foreground px-4 py-2 text-[14px] text-card shadow-lg"
    >
      {text}
    </div>
  );
}
