/**
 * Format an ISO date string (YYYY-MM-DD) as DD/MM/YYYY.
 */
export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) return '—';
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate.trim());
  if (!match) return isoDate;
  const [, year, month, day] = match;
  return `${day}/${month}/${year}`;
}

/**
 * Parse a DD/MM/YYYY (or DDMMYYYY) string into an ISO YYYY-MM-DD string, or null if invalid.
 */
export function parseDisplayDateToIso(display: string): string | null {
  const cleaned = display.trim();
  let dayStr: string;
  let monthStr: string;
  let yearStr: string;

  const slashMatch = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(cleaned);
  const compactMatch = /^(\d{2})(\d{2})(\d{4})$/.exec(cleaned);
  const isoMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(cleaned);

  if (slashMatch) {
    [, dayStr, monthStr, yearStr] = slashMatch;
  } else if (compactMatch) {
    [, dayStr, monthStr, yearStr] = compactMatch;
  } else if (isoMatch) {
    [, yearStr, monthStr, dayStr] = isoMatch;
  } else {
    return null;
  }

  const day = Number(dayStr);
  const month = Number(monthStr);
  const year = Number(yearStr);
  const dt = new Date(Date.UTC(year, month - 1, day));
  if (
    dt.getUTCFullYear() !== year ||
    dt.getUTCMonth() !== month - 1 ||
    dt.getUTCDate() !== day
  ) {
    return null;
  }
  return `${yearStr}-${monthStr}-${dayStr}`;
}

/**
 * Compute integer days between two ISO dates (YYYY-MM-DD), or null if either is missing.
 */
export function daysBetween(
  outboundIso: string | null | undefined,
  returnIso: string | null | undefined
): number | null {
  if (!outboundIso || !returnIso) return null;
  const start = Date.parse(`${outboundIso}T00:00:00Z`);
  const end = Date.parse(`${returnIso}T00:00:00Z`);
  if (Number.isNaN(start) || Number.isNaN(end)) return null;
  return Math.round((end - start) / 86_400_000);
}
