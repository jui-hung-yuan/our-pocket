// A choice is a pill row; the selected pill is filled with the accent (design.md rule 4).
type PillsProps<Key extends string> = {
  label: string;
  options: [Key, string][];
  value: Key;
  onChange: (key: Key) => void;
};

export function Pills<Key extends string>({ label, options, value, onChange }: PillsProps<Key>) {
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={label}>
      {options.map(([key, text]) => (
        <button
          key={key}
          aria-pressed={value === key}
          onClick={() => onChange(key)}
          className={
            "rounded-full px-3.5 py-1.5 text-[14px] font-medium transition-colors " +
            (value === key ? "bg-primary text-white" : "bg-card text-foreground hover:bg-secondary")
          }
        >
          {text}
        </button>
      ))}
    </div>
  );
}
