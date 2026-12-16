import { api } from "../../../api/client";

interface Placed {
  id: number;
  position: number;
}

export function byPosition<T extends Placed>(items: T[]): T[] {
  return [...items].sort((a, b) => a.position - b.position || a.id - b.id);
}

/** Swaps two neighbours by giving both their new list index as position. */
export async function swap<T extends Placed>(items: T[], from: number, to: number, path: string): Promise<T[]> {
  const a = items[from];
  const b = items[to];
  if (a === undefined || b === undefined) return items;
  const movedA = await api.patch<T>(`${path}/${String(a.id)}`, { position: to });
  const movedB = await api.patch<T>(`${path}/${String(b.id)}`, { position: from });
  const next = [...items];
  next[to] = movedA;
  next[from] = movedB;
  return next;
}

export function replaced<T extends Placed>(items: T[], item: T): T[] {
  return items.map((x) => (x.id === item.id ? item : x));
}

/** Swaps two neighbours; on failure shows the server's order again, then reports the error. */
export async function move<T extends Placed>(
  items: T[],
  from: number,
  to: number,
  path: string,
  onChange: (next: T[]) => void,
): Promise<void> {
  try {
    onChange(await swap(items, from, to, path));
  } catch (error) {
    const fresh = await api.get<T[]>(path).catch(() => null);
    if (fresh !== null) onChange(byPosition(fresh));
    throw error;
  }
}
