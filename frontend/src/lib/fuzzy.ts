/**
 * Lightweight fuzzy string matcher tolerant of Bengaluru spelling variants
 * (e.g. "Kormangala" -> "Koramangala", "Indranagar" -> "Indiranagar", "Ecity" -> "Electronic City").
 */

const COMMON_SHORTCUTS: Record<string, string> = {
  ecity: "electronic city",
  "e city": "electronic city",
  kora: "koramangala",
  kormangala: "koramangala",
  indranagar: "indiranagar",
  orr: "outer ring road",
  bellandur: "bellandur",
  hsr: "hsr layout",
  btm: "btm layout",
  jp: "jp nagar",
  kr: "kr puram",
  wf: "whitefield",
  itpl: "whitefield",
  manyata: "manyata tech park",
};

function levenshtein(a: string, b: string): number {
  const m = a.length;
  const n = b.length;
  if (m === 0) return n;
  if (n === 0) return m;
  const dp: number[] = Array.from({ length: n + 1 }, (_, i) => i);
  for (let i = 1; i <= m; i++) {
    let prev = dp[0];
    dp[0] = i;
    for (let j = 1; j <= n; j++) {
      const temp = dp[j];
      if (a[i - 1] === b[j - 1]) {
        dp[j] = prev;
      } else {
        dp[j] = 1 + Math.min(prev, dp[j], dp[j - 1]);
      }
      prev = temp;
    }
  }
  return dp[n];
}

export function fuzzyScore(query: string, candidateText: string): number {
  const qRaw = query.trim().toLowerCase();
  if (!qRaw) return 1;

  const q = COMMON_SHORTCUTS[qRaw] ?? qRaw;
  const target = candidateText.toLowerCase();
  const compactQ = q.replace(/[^a-z0-9]/g, "");
  const compactT = target.replace(/[^a-z0-9]/g, "");

  if (target === q || compactT === compactQ) return 100;
  if (target.startsWith(q) || compactT.startsWith(compactQ)) return 90;
  if (target.includes(q) || compactT.includes(compactQ)) return 75;

  // Token-level prefix or edit distance tolerance (1-2 typos allowed)
  const words = target.split(/[\s/\-(),]+/).filter(Boolean);
  let best = 0;
  for (const w of words) {
    if (w.startsWith(compactQ)) {
      best = Math.max(best, 70);
      continue;
    }
    if (compactQ.length >= 3) {
      const compareSlice = w.slice(0, Math.min(w.length, compactQ.length + 1));
      const dist = levenshtein(compactQ, compareSlice);
      const maxAllowed = compactQ.length <= 4 ? 1 : 2;
      if (dist <= maxAllowed) {
        best = Math.max(best, 60 - dist * 12);
      }
    }
  }

  if (best === 0 && compactQ.length >= 4) {
    const fullDist = levenshtein(compactQ, compactT.slice(0, compactQ.length + 2));
    if (fullDist <= 2) {
      best = 45 - fullDist * 10;
    }
  }

  return best;
}

export function filterFuzzy<T>(
  items: T[],
  query: string,
  getText: (item: T) => string,
  limit = 12
): T[] {
  if (!query.trim()) return items.slice(0, limit);
  return items
    .map((item) => ({ item, score: fuzzyScore(query, getText(item)) }))
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((entry) => entry.item);
}
