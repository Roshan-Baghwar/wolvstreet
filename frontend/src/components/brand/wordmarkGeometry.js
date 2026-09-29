// The wordmark sets the grid. These are the left edges of the ten glyphs of
// WOLVSTREET as a percentage of the wordmark's width (Archivo 900, width 125%,
// fitted with textLength). They are constant at every viewport because the
// wordmark always spans the content width, so they are measured once rather
// than at runtime. Re-measure if the typeface, weight or width changes
// (docs/frontend/02-c3-frontend-foundation.md).
export const LETTER_X = Object.freeze([0, 13.154, 24.215, 31.458, 41.715, 51.327, 60.882, 71.196, 80.555, 89.914])

// The definition begins where the S begins.
export const S_OFFSET = `${LETTER_X[4]}%`

// Five columns, each starting exactly where its letter pair starts.
export const PAIR_COLUMNS = [0, 2, 4, 6, 8]
  .map(i => `${((i < 8 ? LETTER_X[i + 2] : 100) - (i === 0 ? 0 : LETTER_X[i])).toFixed(3)}fr`)
  .join(' ')
