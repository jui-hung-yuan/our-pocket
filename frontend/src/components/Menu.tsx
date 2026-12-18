// A row's or a screen's actions behind one handle (design.md rule 6).
import { type ButtonHTMLAttributes, useEffect, useRef, useState } from "react";

import { Icon } from "./Icon";

const BURGER = "M4 7h16M4 12h16M4 17h16";

export type MenuItem = { text: string; onSelect?: () => void; danger?: boolean };

type MenuProps = {
  label: string;
  items: MenuItem[];
  /** A row's handle sits at its left and opens rightwards; a screen's sits at its right. */
  side?: "left" | "right";
  /** Extra handlers for the handle, e.g. to drag the row by it. */
  handle?: ButtonHTMLAttributes<HTMLButtonElement>;
};

/** Items without `onSelect` are read-only lines (a fact about the thing, not an action). */
export function Menu({ label, items, side = "right", handle }: MenuProps) {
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
        {...handle}
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={
          (side === "right"
            ? "grid size-10 place-items-center rounded-xl bg-card text-muted-foreground hover:text-foreground "
            : "grid size-9 place-items-center rounded-lg text-muted-foreground hover:bg-secondary hover:text-foreground ") +
          (handle?.className ?? "")
        }
      >
        <Icon path={BURGER} />
      </button>
      {open && (
        <div
          role="menu"
          className={`absolute top-full ${side === "right" ? "right-0" : "left-0"} z-30 mt-1 min-w-[220px] rounded-xl bg-card p-1 shadow-[0_8px_28px_rgba(18,22,28,.16)]`}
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
