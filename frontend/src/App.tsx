import { useFreshness } from "./api/queries";
import { Icon } from "./components/Icon";
import { ImportsPage } from "./pages/imports/ImportsPage";

// The screens of the mockups; only Imports is built in React so far (D-045).
const TABS = [
  { key: "networth", label: "Net worth", path: "M4 19V9m6 10V5m6 14v-7m4 7H2" },
  { key: "spending", label: "Spending", path: "M12 3v9l6 6M21 12a9 9 0 1 1-9-9" },
  { key: "imports", label: "Imports", path: "M12 16V4m-5 5 5-5 5 5M4 20h16" },
  { key: "review", label: "Review", path: "M4 12l5 5L20 6" },
  { key: "categories", label: "Categories", path: "M4 6h16M4 12h10M4 18h6" },
];

function Tabs({ staleCount }: { staleCount: number }) {
  return TABS.map(({ key, label, path }) => {
    const active = key === "imports";
    return (
      <button
        key={key}
        disabled={!active}
        aria-current={active ? "page" : undefined}
        className={
          "relative flex flex-col items-center gap-1 rounded-2xl px-2 py-1.5 text-[12px] font-medium whitespace-nowrap disabled:opacity-40 lg:flex-row lg:gap-2 lg:px-4 lg:py-2 lg:text-[14px] " +
          (active ? "text-primary lg:bg-card" : "text-muted-foreground")
        }
      >
        <Icon path={path} className="size-6 lg:size-5" />
        {label}
        {active && staleCount > 0 && (
          <span
            className="num absolute top-0.5 right-1.5 grid size-[18px] place-items-center rounded-full bg-destructive text-[11px] font-semibold text-white lg:static lg:-ml-0.5"
            aria-label={`${staleCount} stale`}
          >
            {staleCount}
          </span>
        )}
      </button>
    );
  });
}

export default function App() {
  const freshness = useFreshness();
  const staleCount = (freshness.data ?? []).filter((account) => account.is_stale).length;
  return (
    <div className="min-h-full pb-28 font-sans lg:pb-12">
      <header className="sticky top-0 z-20 bg-background px-4">
        <div className="mx-auto flex max-w-[760px] items-center justify-between py-3 lg:max-w-[1100px]">
          <span className="font-semibold tracking-tight">our-pocket</span>
          <nav className="hidden gap-1 lg:flex" aria-label="Screens">
            <Tabs staleCount={staleCount} />
          </nav>
        </div>
      </header>
      <main className="px-4">
        <div className="mx-auto max-w-[760px]">
          <ImportsPage />
        </div>
      </main>
      <nav
        aria-label="Screens"
        className="fixed inset-x-0 bottom-0 z-20 px-4 pb-[max(12px,env(safe-area-inset-bottom,0px))] lg:hidden"
      >
        <div className="mx-auto flex max-w-[480px] justify-around rounded-[28px] bg-card p-1.5 shadow-[0_6px_24px_rgba(18,22,28,.12)]">
          <Tabs staleCount={staleCount} />
        </div>
      </nav>
    </div>
  );
}
