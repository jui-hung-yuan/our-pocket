import { useEffect, useState } from "react";

import type { Category, CategoryEdit, Subcategory } from "../../api/client";
import { useCategories, useEditCategories } from "../../api/queries";
import { Failed, Toast } from "../../components/Feedback";
import { Icon } from "../../components/Icon";
import type { MenuItem } from "../../components/Menu";
import { formatCount } from "../../format";
import { CategoryCard, type Drag, type Editing, NameField } from "./CategoryCard";
import { MergeSheet, MoveSheet, RemoveCategorySheet, RemoveSheet } from "./CategorySheets";
import { findSubcategory, moveLocally, placeOf, sections } from "./categoryTree";

const PLUS = "M12 5v14M5 12h14";

type Opened =
  | { kind: "move" | "merge" | "remove"; subcategoryId: number }
  | { kind: "remove-category"; categoryId: number };

type Note = { text: string; undo?: () => void };

/** Which field an edit is typed in, whatever its error. */
const fieldOf = (editing: Editing) =>
  editing.kind === "new-subcategory" ? `new-${editing.categoryId}` : `${editing.kind}-${editing.id}`;

/** Add, rename, move, merge and remove categories and subcategories (U15); a subcategory in
 * use is removed into another or left uncategorised, never silently (U17, D-058). */
export function CategoriesPage() {
  const categories = useCategories();
  const editCategories = useEditCategories();
  const [editing, setEditing] = useState<Editing | null>(null);
  const [adding, setAdding] = useState<{ inSpending: boolean; error?: string } | null>(null);
  const [opened, setOpened] = useState<Opened | null>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const [note, setNote] = useState<Note | null>(null);

  useEffect(() => {
    if (!note) return;
    const timer = setTimeout(() => setNote(null), 5000);
    return () => clearTimeout(timer);
  }, [note]);

  if (categories.isError) return <Failed />;
  if (!categories.data) return null;
  const list = categories.data;

  /** Send one edit; `done` names it in a note, and a refusal shows the API's reason. */
  const edit = (change: CategoryEdit, done?: Note, moved?: (list: Category[]) => Category[]) =>
    editCategories.mutate(
      { edit: change, moved },
      { onSuccess: () => done && setNote(done), onError: (error) => setNote({ text: error.message }) },
    );

  const move = (subcategoryId: number, categoryId: number, before: number | null) => {
    const found = findSubcategory(list, subcategoryId);
    const from = placeOf(list, subcategoryId);
    if (!found || !from || (from.categoryId === categoryId && (from.before === before || before === subcategoryId)))
      return;
    const target = list.find((category) => category.category_id === categoryId)!;
    const undo = () => {
      setNote(null);
      edit(
        { kind: "move-subcategory", subcategoryId, categoryId: from.categoryId, before: from.before },
        undefined,
        (current) => moveLocally(current, subcategoryId, from.categoryId, from.before),
      );
    };
    const done = from.categoryId === categoryId ? undefined : { text: `${found.subcategory.name} moved to ${target.name}`, undo };
    edit(
      { kind: "move-subcategory", subcategoryId, categoryId, before },
      done,
      (current) => moveLocally(current, subcategoryId, categoryId, before),
    );
  };

  const removeSubcategory = (sub: Subcategory, moveTo: number | null, merged: boolean) => {
    setOpened(null);
    const into = moveTo === null ? null : findSubcategory(list, moveTo)?.subcategory.name;
    const text = merged
      ? `${sub.name} merged into ${into}`
      : into
        ? `${sub.name} removed; its entries moved to ${into}`
        : `${sub.name} removed`;
    edit({ kind: "remove-subcategory", subcategoryId: sub.subcategory_id, moveTo }, { text });
  };

  /** Saves a name typed in place; a refused one stays open with the reason under it. */
  const saveName = (target: Editing, name: string) => {
    const change: CategoryEdit =
      target.kind === "category"
        ? { kind: "rename-category", categoryId: target.id, name }
        : target.kind === "subcategory"
          ? { kind: "rename-subcategory", subcategoryId: target.id, name }
          : { kind: "add-subcategory", categoryId: target.categoryId, name };
    // Another field may have been opened while this one saved; that one is left open.
    const still = (current: Editing | null) => current !== null && fieldOf(current) === fieldOf(target);
    editCategories.mutateAsync({ edit: change }).then(
      () => setEditing((current) => (still(current) ? null : current)),
      (error: Error) => setEditing((current) => (still(current) ? { ...target, error: error.message } : current)),
    );
  };

  const addCategory = (inSpending: boolean, name: string) => {
    const still = (current: typeof adding) => current?.inSpending === inSpending;
    editCategories.mutateAsync({ edit: { kind: "add-category", name, inSpending } }).then(
      () => setAdding((current) => (still(current) ? null : current)),
      (error: Error) => setAdding((current) => (still(current) ? { inSpending, error: error.message } : current)),
    );
  };

  const categoryActions = (category: Category): MenuItem[] => [
    { text: "Rename", onSelect: () => setEditing({ kind: "category", id: category.category_id }) },
    { text: "Add subcategory", onSelect: () => setEditing({ kind: "new-subcategory", categoryId: category.category_id }) },
    {
      text: "Remove…",
      danger: true,
      onSelect: () => setOpened({ kind: "remove-category", categoryId: category.category_id }),
    },
  ];

  const subcategoryActions = (sub: Subcategory): MenuItem[] => [
    { text: "Rename", onSelect: () => setEditing({ kind: "subcategory", id: sub.subcategory_id }) },
    { text: "Move to…", onSelect: () => setOpened({ kind: "move", subcategoryId: sub.subcategory_id }) },
    { text: "Merge into…", onSelect: () => setOpened({ kind: "merge", subcategoryId: sub.subcategory_id }) },
    {
      text: "Remove…",
      danger: true,
      onSelect: () => setOpened({ kind: "remove", subcategoryId: sub.subcategory_id }),
    },
  ];

  if (list.length === 0) {
    return (
      <div className="grid grid-cols-[minmax(0,1fr)] gap-3 px-1 pt-2">
        <p className="text-muted-foreground">No categories yet.</p>
        <button
          onClick={() => edit({ kind: "add-starter-list" })}
          disabled={editCategories.isPending}
          className="justify-self-start rounded-full bg-primary px-4 py-2 font-semibold text-white disabled:opacity-40"
        >
          Add the starter list
        </button>
      </div>
    );
  }

  const subcategoryCount = list.reduce((sum, category) => sum + category.subcategories.length, 0);
  const openedSub = opened && opened.kind !== "remove-category" ? findSubcategory(list, opened.subcategoryId) : null;
  const openedCategory =
    opened?.kind === "remove-category" ? list.find((category) => category.category_id === opened.categoryId) : undefined;

  return (
    <div className="grid gap-8">
      <div className="px-1 pt-2">
        <div className="num text-[40px] leading-none font-bold tracking-tight">{formatCount(subcategoryCount)}</div>
        <div className="mt-2 text-muted-foreground">
          subcategories in {formatCount(list.length)} categories
        </div>
      </div>

      {sections(list).map((section) => (
        <div key={section.title} className="grid grid-cols-[minmax(0,1fr)] gap-3">
          <div className="label px-1">{section.title}</div>
          <div className="grid grid-cols-[minmax(0,1fr)] gap-3 lg:grid-cols-2 lg:items-start">
            {section.categories.map((category) => (
              <CategoryCard
                key={category.category_id}
                category={category}
                editing={editing}
                drag={drag}
                onDrag={setDrag}
                onDrop={(categoryId, before) => {
                  if (drag) move(drag.subcategoryId, categoryId, before);
                  setDrag(null);
                }}
                onEdit={setEditing}
                onSaveName={saveName}
                categoryActions={categoryActions(category)}
                subcategoryActions={subcategoryActions}
              />
            ))}
            {adding?.inSpending === section.inSpending ? (
              <div className="flex items-center gap-2 rounded-card bg-card py-3 pr-4 pl-1.5">
                <span className="grid size-9 place-items-center text-muted-foreground">
                  <Icon path={PLUS} />
                </span>
                <NameField
                  initial=""
                  error={adding.error}
                  onSave={(name) => addCategory(section.inSpending, name)}
                  onCancel={() => setAdding(null)}
                />
              </div>
            ) : (
              <button
                onClick={() => setAdding({ inSpending: section.inSpending })}
                className="flex items-center gap-2 rounded-card py-3 pr-4 pl-1.5 text-left text-muted-foreground hover:bg-card hover:text-foreground"
              >
                <span className="grid size-9 place-items-center">
                  <Icon path={PLUS} />
                </span>
                Add category
              </button>
            )}
          </div>
        </div>
      ))}

      {openedSub && opened?.kind === "move" && (
        <MoveSheet
          categories={list}
          category={openedSub.category}
          subcategory={openedSub.subcategory}
          onMove={(categoryId) => {
            setOpened(null);
            move(openedSub.subcategory.subcategory_id, categoryId, null);
          }}
          onClose={() => setOpened(null)}
        />
      )}
      {openedSub && opened?.kind === "merge" && (
        <MergeSheet
          categories={list}
          category={openedSub.category}
          subcategory={openedSub.subcategory}
          onMerge={(into) => removeSubcategory(openedSub.subcategory, into, true)}
          onClose={() => setOpened(null)}
        />
      )}
      {openedSub && opened?.kind === "remove" && (
        <RemoveSheet
          categories={list}
          category={openedSub.category}
          subcategory={openedSub.subcategory}
          onRemove={(moveTo) => removeSubcategory(openedSub.subcategory, moveTo, false)}
          onClose={() => setOpened(null)}
        />
      )}
      {openedCategory && (
        <RemoveCategorySheet
          categories={list}
          category={openedCategory}
          onRemove={(moveTo) => {
            setOpened(null);
            const into = list.find((category) => category.category_id === moveTo)?.name;
            edit(
              { kind: "remove-category", categoryId: openedCategory.category_id, moveTo },
              { text: into ? `${openedCategory.name} removed; its subcategories moved to ${into}` : `${openedCategory.name} removed` },
            );
          }}
          onClose={() => setOpened(null)}
        />
      )}

      {note && <Toast text={note.text} undo={note.undo} />}
    </div>
  );
}
