import type { AccountNetWorth } from "../../api/client";
import { formatEuros, formatInstitution } from "../../format";

type AccountListProps = {
  accounts: AccountNetWorth[];
  chosen: number | null;
  /** Tapping an account shows only it; tapping it again, every account. */
  onChoose: (accountId: number | null) => void;
};

export function AccountList({ accounts, chosen, onChoose }: AccountListProps) {
  return (
    <section className="overflow-hidden rounded-card bg-card">
      <div className="label px-4 pt-4 pb-1">Accounts · today</div>
      <ul>
        {accounts.map((account) => (
          <li key={account.account_id}>
            <button
              aria-pressed={chosen === account.account_id}
              onClick={() => onChoose(chosen === account.account_id ? null : account.account_id)}
              className={
                "flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-secondary " +
                (chosen === account.account_id ? "bg-secondary" : "")
              }
            >
              <span className="min-w-0">
                <span className="block truncate font-medium">{account.account}</span>
                <span className="block truncate text-[13px] text-muted-foreground">
                  {formatInstitution(account.institution)}
                </span>
              </span>
              <span className="num shrink-0 text-[18px] font-semibold">{formatEuros(account.total)}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
