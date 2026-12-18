import { useState } from "react";

import type { AccountFreshness } from "../../api/client";
import { useImportFile } from "../../api/queries";
import { Icon } from "../../components/Icon";
import { Pills } from "../../components/Pills";
import { Sheet } from "../../components/ui/sheet";
import { formatInstitution } from "../../format";
import { goTo } from "../../route";

const UPLOAD = "M12 16V4m-5 5 5-5 5 5M4 20h16";

type ImportSheetProps = { accounts: AccountFreshness[]; onClose: () => void };

/** Import an export into an account (U10); a staged batch opens in Review. */
export function ImportSheet({ accounts, onClose }: ImportSheetProps) {
  const [accountId, setAccountId] = useState(String(accounts[0]?.account_id ?? ""));
  const [file, setFile] = useState<File | null>(null);
  const importing = useImportFile();
  const account = accounts.find((a) => String(a.account_id) === accountId);
  const refusal = importing.data?.status === "rejected" ? importing.data.refusal : null;

  const choose = (chosen: File | null) => {
    setFile(chosen);
    importing.reset();
  };
  const start = () =>
    file &&
    account &&
    importing.mutate(
      { accountId: account.account_id, file },
      {
        onSuccess: (result) => {
          if (result.status !== "staged") return;
          onClose();
          goTo(`#/review/${result.batch_id}`);
        },
      },
    );

  return (
    <Sheet
      title="Import an export"
      open
      onClose={onClose}
      footer={
        <button
          disabled={!file || !account || importing.isPending || refusal !== null}
          onClick={start}
          className="w-full rounded-full bg-primary py-2.5 font-semibold text-white disabled:opacity-40"
        >
          Import
        </button>
      }
    >
      {accounts.length === 0 ? (
        <p className="text-muted-foreground">
          No accounts yet: <code>our-pocket account add</code>
        </p>
      ) : (
        <div className="grid gap-3">
          <Pills
            label="Account"
            inCard
            value={accountId}
            onChange={(id) => {
              setAccountId(id);
              choose(null);
            }}
            options={accounts.map((a): [string, string] => [String(a.account_id), a.account])}
          />
          <label className="flex cursor-pointer items-center gap-3 rounded-xl bg-secondary px-3 py-3 focus-within:ring-2 focus-within:ring-primary">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-card text-primary">
              <Icon path={UPLOAD} />
            </span>
            <span className="min-w-0">
              <span className="block truncate font-medium">{file?.name ?? "Choose a CSV"}</span>
              <span className="block text-[13px] text-muted-foreground">
                {file ? "Tap to choose another" : account && `The ${formatInstitution(account.institution)} export`}
              </span>
            </span>
            <input
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              onChange={(event) => choose(event.target.files?.[0] ?? null)}
            />
          </label>
          {refusal !== null && <p className="text-[14px] text-destructive">Rejected: {refusal}</p>}
          {importing.isError && <p className="text-[14px] text-destructive">{importing.error.message}</p>}
        </div>
      )}
    </Sheet>
  );
}
