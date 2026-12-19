import { createContext, useContext, type ReactNode } from "react";
import { useAccount } from "../hooks/useAccount";
import type { Account } from "../types";

interface AccountState {
  accounts: Account[];
  account: Account | null;
  accountId: number | undefined;
  select: (id: number) => void;
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

const AccountContext = createContext<AccountState | undefined>(undefined);

export function AccountProvider({ children }: { children: ReactNode }) {
  const value = useAccount();
  return <AccountContext.Provider value={value}>{children}</AccountContext.Provider>;
}

export function useAccounts(): AccountState {
  const context = useContext(AccountContext);
  if (!context) throw new Error("useAccounts must be used inside AccountProvider");
  return context;
}
