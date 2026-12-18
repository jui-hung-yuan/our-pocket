// One category: its name and total, then a row per subcategory. Each row's handle opens its
// actions and drags it to another place (design.md rule 6).
import { useRef, useState } from "react";

import type { Category, Subcategory } from "../../api/client";
import { Icon } from "../../components/Icon";
import { Menu, type MenuItem } from "../../components/Menu";
import { formatCount } from "../../format";
import { entryTypeNames } from "./categoryTree";

const PLUS = "M12 5v14M5 12h14";

/** A name typed in place. Enter or leaving the field saves, Escape cancels; a blank or
 * unchanged name cancels too. `error`, the API's reason a save was refused, keeps it open
 * until the name is changed, or the field is left. */
export function NameField({
  initial,
  error,
  onSave,
  onCancel,
}: {
  initial: string;
  error?: string;
  onSave: (name: string) => void;
  onCancel: () => void;
}) {
  const [value, setValue] = useState(initial);
  // A save is sent once: the blur after Enter, or a second Enter while it is on its way, must
  // not send it again. A refused name can be saved again once it is changed.
  const sent = useRef(false);
  const save = () => {
    if (sent.current) return;
    sent.current = true;
    const name = value.trim();
    if (name && name !== initial) onSave(name);
    else onCancel();
  };
  return (
    <div className="min-w-0 flex-1">
      <input
        autoFocus
        value={value}
        aria-label="Name"
        aria-invalid={error ? true : undefined}
        onFocus={(event) => event.target.select()}
        onChange={(event) => {
          sent.current = false;
          setValue(event.target.value);
        }}
        onKeyDown={(event) => {
          if (event.key === "Enter") save();
          if (event.key === "Escape") {
            sent.current = true;
            onCancel();
          }
        }}
        onBlur={() => (sent.current && error ? onCancel() : save())}
        className="w-full rounded-lg bg-secondary px-2 py-1 outline-none focus:ring-2 focus:ring-primary"
      />
      {error && <p className="px-2 pt-1 text-[13px] text-destructive">{error}</p>}
    </div>
  );
}

/** What is being named in place: a rename, or a new subcategory at the end of a category. */
export type Editing =
  | { kind: "category"; id: number; error?: string }
  | { kind: "subcategory"; id: number; error?: string }
  | { kind: "new-subcategory"; categoryId: number; error?: string };

/** A drag in progress: the subcategory dragged, and the row or card it is over. */
export type Drag = { subcategoryId: number; overRow: number | null; overCategory: number | null };

type CardProps = {
  category: Category;
  editing: Editing | null;
  drag: Drag | null;
  onDrag: (drag: Drag | null) => void;
  onDrop: (categoryId: number, before: number | null) => void;
  onEdit: (editing: Editing | null) => void;
  onSaveName: (editing: Editing, name: string) => void;
  categoryActions: MenuItem[];
  subcategoryActions: (subcategory: Subcategory) => MenuItem[];
};

export function CategoryCard({
  category,
  editing,
  drag,
  onDrag,
  onDrop,
  onEdit,
  onSaveName,
  categoryActions,
  subcategoryActions,
}: CardProps) {
  const total = category.subcategories.reduce((sum, sub) => sum + sub.entries, 0);
  const overCard = drag !== null && drag.overCategory === category.category_id && drag.overRow === null;
  const field = (target: Editing, initial: string) => (
    <NameField
      initial={initial}
      error={editing?.error}
      onSave={(name) => onSaveName(target, name)}
      onCancel={() => onEdit(null)}
    />
  );

  const row = (sub: Subcategory) => {
    const dropHere = drag !== null && drag.overRow === sub.subcategory_id && drag.subcategoryId !== sub.subcategory_id;
    const isEditing = editing?.kind === "subcategory" && editing.id === sub.subcategory_id;
    const actions = subcategoryActions(sub);
    return (
      <li
        key={sub.subcategory_id}
        onDragOver={(event) => {
          if (!drag) return;
          event.preventDefault();
          event.stopPropagation();
          if (drag.overRow !== sub.subcategory_id)
            onDrag({ ...drag, overRow: sub.subcategory_id, overCategory: category.category_id });
        }}
        onDrop={(event) => {
          event.preventDefault();
          event.stopPropagation();
          onDrop(category.category_id, sub.subcategory_id);
        }}
        className={
          "flex items-center gap-2 py-1.5 pr-4 pl-1.5 " +
          (dropHere ? "shadow-[inset_0_2px_0_var(--primary)] " : "") +
          (drag?.subcategoryId === sub.subcategory_id ? "opacity-40" : "")
        }
      >
        <Menu
          label={`Actions for ${sub.name}`}
          side="left"
          items={
            sub.entry_types.length ? [{ text: `Set by type: ${entryTypeNames(sub)}` }, ...actions] : actions
          }
          handle={{
            draggable: true,
            onDragStart: (event) => {
              event.dataTransfer.effectAllowed = "move";
              event.dataTransfer.setData("text/plain", String(sub.subcategory_id));
              onDrag({ subcategoryId: sub.subcategory_id, overRow: null, overCategory: null });
            },
            onDragEnd: () => onDrag(null),
            className: "cursor-grab active:cursor-grabbing",
          }}
        />
        {isEditing ? field(editing, sub.name) : <span className="min-w-0 flex-1 truncate">{sub.name}</span>}
        <span className="num text-[13px] text-muted-foreground">{formatCount(sub.entries)}</span>
      </li>
    );
  };

  return (
    <section
      aria-label={category.name}
      onDragOver={(event) => {
        if (!drag) return;
        event.preventDefault();
        if (drag.overCategory !== category.category_id || drag.overRow !== null)
          onDrag({ ...drag, overRow: null, overCategory: category.category_id });
      }}
      onDrop={(event) => {
        event.preventDefault();
        onDrop(category.category_id, null);
      }}
      className={"rounded-card bg-card pb-2 " + (overCard ? "shadow-[0_0_0_2px_var(--primary)]" : "")}
    >
      <div className="flex items-center gap-2 pt-3 pr-4 pb-1 pl-1.5">
        <Menu label={`Actions for ${category.name}`} side="left" items={categoryActions} />
        {editing?.kind === "category" && editing.id === category.category_id ? (
          field(editing, category.name)
        ) : (
          <h2 className="min-w-0 flex-1 truncate text-[17px] font-semibold">{category.name}</h2>
        )}
        <span className="num text-[13px] text-muted-foreground">{formatCount(total)}</span>
      </div>
      <ul>
        {category.subcategories.map(row)}
        {editing?.kind === "new-subcategory" && editing.categoryId === category.category_id && (
          <li className="flex items-center gap-2 py-1.5 pr-4 pl-1.5">
            <span className="grid size-9 place-items-center text-muted-foreground">
              <Icon path={PLUS} />
            </span>
            {field(editing, "")}
          </li>
        )}
      </ul>
      {category.subcategories.length === 0 && editing?.kind !== "new-subcategory" && (
        <p className="px-4 py-1.5 text-[14px] text-muted-foreground">No subcategories</p>
      )}
    </section>
  );
}
