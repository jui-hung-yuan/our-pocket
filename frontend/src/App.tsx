import { useFreshness } from "./api/queries";
import { Icon } from "./components/Icon";
import { CategoriesPage } from "./pages/categories/CategoriesPage";
import { ImportsPage } from "./pages/imports/ImportsPage";
import { NetWorthPage } from "./pages/networth/NetWorthPage";
import { ReviewPage } from "./pages/review/ReviewPage";
import { goTo, useHash } from "./route";

type Screen = "networth" | "imports" | "review" | "categories";

// The screens of the mockups; those built so far are live, the rest disabled. Each has a URL
// hash, so a reload stays on it.
const TABS = [
  { key: "networth", label: "Net worth", path: "M4 19V9m6 10V5m6 14v-7m4 7H2", hash: "#/net-worth" },
  { key: "spending", label: "Spending", path: "M12 3v9l6 6M21 12a9 9 0 1 1-9-9", hash: null },
  { key: "imports", label: "Imports", path: "M12 16V4m-5 5 5-5 5 5M4 20h16", hash: "#/imports" },
  { key: "review", label: "Review", path: "M4 12l5 5L20 6", hash: "#/review" },
  { key: "categories", label: "Categories", path: "M4 6h16M4 12h10M4 18h6", hash: "#/categories" },
];

/** The screen the URL hash names; Net worth for any other. */
function useScreen(): Screen {
  const hash = useHash();
  if (hash === "#/imports") return "imports";
  if (hash === "#/categories") return "categories";
  return hash.startsWith("#/review") ? "review" : "networth";
}

const PAGES: Record<Screen, () => React.JSX.Element | null> = {
  networth: NetWorthPage,
  imports: ImportsPage,
  review: ReviewPage,
  categories: CategoriesPage,
};

function Tabs({ screen, staleCount }: { screen: Screen; staleCount: number }) {
  return TABS.map(({ key, label, path, hash }) => {
    const active = key === screen;
    return (
      <button
        key={key}
        disabled={hash === null}
        aria-current={active ? "page" : undefined}
        onClick={() => hash && goTo(hash)}
        className={
          "relative flex flex-col items-center gap-1 rounded-2xl px-0.5 py-1.5 text-[12px] font-medium whitespace-nowrap disabled:opacity-40 lg:flex-row lg:gap-2 lg:px-4 lg:py-2 lg:text-[14px] " +
          (active ? "text-primary lg:bg-card" : "text-muted-foreground hover:enabled:text-foreground")
        }
      >
        <Icon path={path} className="size-6 lg:size-5" />
        {label}
        {key === "imports" && staleCount > 0 && (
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
  const screen = useScreen();
  const freshness = useFreshness();
  const staleCount = (freshness.data ?? []).filter((account) => account.is_stale).length;
  // Net worth and Categories set cards side by side on a wide screen; Imports and Review are
  // one column.
  const width = screen === "networth" || screen === "categories" ? "max-w-[1100px]" : "max-w-[760px]";
  const Page = PAGES[screen];
  return (
    <div className="min-h-full pb-28 font-sans lg:pb-12">
      <header className="sticky top-0 z-20 bg-background px-4">
        <div className="mx-auto flex max-w-[760px] items-center justify-between py-3 lg:max-w-[1100px]">
          <span className="font-semibold tracking-tight">our-pocket</span>
          <nav className="hidden gap-1 lg:flex" aria-label="Screens">
            <Tabs screen={screen} staleCount={staleCount} />
          </nav>
        </div>
      </header>
      <main className="px-4">
        <div className={`mx-auto ${width}`}>
          <Page />
        </div>
      </main>
      <nav
        aria-label="Screens"
        className="fixed inset-x-0 bottom-0 z-20 px-3 pb-[max(12px,env(safe-area-inset-bottom,0px))] lg:hidden"
      >
        <div className="mx-auto flex max-w-[480px] justify-around rounded-[28px] bg-card p-1.5 shadow-[0_6px_24px_rgba(18,22,28,.12)]">
          <Tabs screen={screen} staleCount={staleCount} />
        </div>
      </nav>
    </div>
  );
}
