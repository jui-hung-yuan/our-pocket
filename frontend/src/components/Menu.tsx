// A row's or a screen's actions behind one handle (design.md rule 6).
import { useEffect, useRef, useState } from "react";

import { Icon } from "./Icon";

const BURGER = "M4 7h16M4 12h16M4 17h16";

export type MenuItem = { text: string; onSelect?: () => void; danger?: boolean };

/** Items without `onSelect` are read-only lines (a fact about the thing, not an action). */
export function Menu({ label, items }: { label: string; items: MenuItem[] }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (event: MouseEvent) => ref.current?.contains(event.target as Node) || setOpen(false);
    const escape = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("click", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("click", away);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="grid size-10 place-items-center rounded-xl bg-card text-muted-foreground hover:text-foreground"
      >
        <Icon path={BURGER} />
      </button>
      {open && (
        <div
          role="menu"
          className="absolute top-full right-0 z-30 mt-1 min-w-[220px] rounded-xl bg-card p-1 shadow-[0_8px_28px_rgba(18,22,28,.16)]"
        >
          {items.map(({ text, onSelect, danger }) =>
            onSelect ? (
              <button
                key={text}
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onSelect();
                }}
                className={`block w-full rounded-lg px-3 py-2 text-left hover:bg-secondary ${danger ? "text-destructive" : ""}`}
              >
                {text}
              </button>
            ) : (
              <p key={text} className="px-3 py-2 text-[14px] text-muted-foreground">
                {text}
              </p>
            ),
          )}
        </div>
      )}
    </div>
  );
}
