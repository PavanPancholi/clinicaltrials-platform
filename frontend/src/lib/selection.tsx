import { createContext, type ReactNode, use, useMemo, useState } from "react";

export const MAX_COMPARED = 4;

export interface Selected {
  id: string;
  title: string;
}
interface Selection {
  selected: Selected[];
  toggle: (trial: Selected) => void;
  clear: () => void;
}

const SelectionContext = createContext<Selection | null>(null);

/** The trials picked for comparison, kept while the visitor moves between pages. */
export function SelectionProvider({ children }: { children: ReactNode }) {
  const [selected, setSelected] = useState<Selected[]>([]);
  const value = useMemo<Selection>(
    () => ({
      selected,
      toggle: (trial) =>
        setSelected((current) => {
          if (current.some((t) => t.id === trial.id)) return current.filter((t) => t.id !== trial.id);
          return current.length < MAX_COMPARED ? [...current, trial] : current;
        }),
      clear: () => setSelected([]),
    }),
    [selected],
  );
  return <SelectionContext value={value}>{children}</SelectionContext>;
}

export function useSelection(): Selection {
  const selection = use(SelectionContext);
  if (!selection) throw new Error("useSelection needs a SelectionProvider above it");
  return selection;
}
