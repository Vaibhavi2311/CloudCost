import { useCallback, useEffect, useState } from "react";
import { ACCOUNT_KEY, api } from "../lib/api";
import type { Account } from "../types";

export function useAccount() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [accountId, setAccountId] = useState<number | undefined>(() => {
    const stored = localStorage.getItem(ACCOUNT_KEY);
    return stored ? Number(stored) : undefined;
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const list = await api.accounts();
      setAccounts(list);
      setError(null);
      if (list.length > 0 && !list.some((item) => item.id === accountId)) {
        setAccountId(list[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load accounts.");
    } finally {
      setLoading(false);
    }
    // accountId is intentionally read once; selecting an account must not refetch the list
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const select = useCallback((id: number) => {
    setAccountId(id);
    localStorage.setItem(ACCOUNT_KEY, String(id));
  }, []);

  const account = accounts.find((item) => item.id === accountId) || accounts[0] || null;
  return { accounts, account, accountId: account?.id, select, loading, error, reload };
}
