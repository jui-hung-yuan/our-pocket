// A choice is a pill row; the selected pill is filled with the accent (design.md rule 4).
// Pills that don't fit scroll sideways rather than wrap onto a second row.
type PillsProps<Key extends string> = {
  label: string;
  options: [Key, string][];
  value: Key;
  onChange: (key: Key) => void;
  /** On a card the pills are filled like rows (secondary), on the page like cards. */
  inCard?: boolean;
};

export function Pills<Key extends string>({ label, options, value, onChange, inCard = false }: PillsProps<Key>) {
  const idle = inCard ? "bg-secondary hover:bg-[#e3e8ef]" : "bg-card hover:bg-secondary";
  return (
    <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1" role="group" aria-label={label}>
      {options.map(([key, text]) => (
        <button
          key={key}
          aria-pressed={value === key}
          onClick={() => onChange(key)}
          className={
            "shrink-0 rounded-full px-3.5 py-1.5 text-[14px] font-medium whitespace-nowrap transition-colors " +
            (value === key ? "bg-primary text-white" : `text-foreground ${idle}`)
          }
        >
          {text}
        </button>
      ))}
    </div>
  );
}
