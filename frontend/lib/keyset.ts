/**
 * KEYSET (CURSOR) PAGING for PostgREST reads that need more than one 1,000-row page.
 *
 * WHY NOT .range(). `.range(from, to)` is OFFSET paging. Each page is a fresh query, and Postgres
 * must walk past every row it skips: page 4 reads 4,000 rows to return 1,000. A keyset page asks
 * instead for the rows strictly AFTER the last one it saw, in the same total order, so every page
 * starts where an index puts it and costs only the rows it returns. It also cannot drop or repeat
 * a row at a page boundary when rows are written between pages, which OFFSET can.
 *
 * HOW. The read orders by a list of columns that together are unique (a key, ending in a
 * tie-breaker such as the primary key), and after each page passes the last row's values to
 * keysetAfter(). That gives the PostgREST `or` filter for "after this row" in that order, the
 * row-value comparison (a, b) > (x, y) written out, since PostgREST has no tuple operator:
 *
 *     a > x  OR  (a = x AND b > y)
 *
 * A descending column flips its comparison (`lt`). Every value is double-quoted, as PostgREST
 * requires for values holding its reserved characters (a timestamp's `:` and `.`, a `,`); inside
 * the quotes `\` and `"` are backslash-escaped. supabase-js URL-encodes the whole filter, the `+`
 * of a UTC offset included.
 *
 * Import-free, so lib/keyset.test.mts runs on bare Node.
 */

export const KEYSET_PAGE = 1000;

export type KeyCol = { col: string; value: string | number; desc?: boolean };

const COL_RE = /^[a-z_][a-z0-9_]*$/;

/** A filter value, quoted for a PostgREST logic tree. */
export function quoteValue(v: string | number): string {
  if (typeof v === 'number') {
    if (!Number.isFinite(v)) throw new Error(`keyset: not a finite number: ${v}`);
    return String(v);
  }
  return `"${v.replace(/[\\"]/g, (c) => `\\${c}`)}"`;
}

/**
 * The `or` filter (without its outer parentheses, as supabase-js `.or()` takes it) selecting the
 * rows strictly after *key* in the order the columns are listed, each ascending unless `desc`.
 */
export function keysetAfter(key: readonly KeyCol[]): string {
  if (key.length === 0) throw new Error('keyset: no columns');
  for (const k of key) if (!COL_RE.test(k.col)) throw new Error(`keyset: bad column ${k.col}`);
  const branches: string[] = [];
  for (let i = 0; i < key.length; i++) {
    const eqs = key.slice(0, i).map((k) => `${k.col}.eq.${quoteValue(k.value)}`);
    const k = key[i];
    const step = `${k.col}.${k.desc ? 'lt' : 'gt'}.${quoteValue(k.value)}`;
    branches.push(eqs.length === 0 ? step : `and(${[...eqs, step].join(',')})`);
  }
  return branches.join(',');
}

/** The cursor for the page after *rows*: the last row's values of *cols*, or null when *rows* is
 *  short of a full page (so there is no next page). */
export function nextCursor<T extends Record<string, unknown>>(
  rows: readonly T[], cols: readonly { col: keyof T & string; desc?: boolean }[], page = KEYSET_PAGE,
): KeyCol[] | null {
  if (rows.length < page) return null;
  const last = rows[rows.length - 1];
  return cols.map(({ col, desc }) => {
    const value = last[col];
    if (typeof value !== 'string' && typeof value !== 'number') {
      throw new Error(`keyset: the last row's ${col} is ${value === null ? 'null' : typeof value}`);
    }
    return { col, value, desc };
  });
}
