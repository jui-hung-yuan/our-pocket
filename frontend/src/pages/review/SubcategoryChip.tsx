import type { SubcategoryName } from "./subcategoryNames";

type ChipProps = { subcategory: SubcategoryName | undefined; prompt?: string; onClick: () => void };

/** The subcategory picked or suggested, or the prompt to pick one. */
export function SubcategoryChip({ subcategory, prompt = "Pick a subcategory", onClick }: ChipProps) {
  return (
    <button
      onClick={(event) => {
        event.stopPropagation();
        onClick();
      }}
      className={
        "inline-flex max-w-full items-center gap-1 truncate rounded-full px-2.5 py-0.5 text-[13px] font-medium " +
        (subcategory
          ? "bg-secondary text-foreground hover:bg-[#e3e8ef]"
          : "bg-[color-mix(in_srgb,var(--warning)_14%,transparent)] text-warning")
      }
    >
      {subcategory ? (
        <>
          <span className="text-muted-foreground">{subcategory.category} ›</span> {subcategory.name}
        </>
      ) : (
        prompt
      )}
    </button>
  );
}
