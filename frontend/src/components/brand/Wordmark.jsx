import './Wordmark.css'

const FONT_SIZE = 115
const CAP_HEIGHT = FONT_SIZE * 0.715

// The giant WOLVSTREET: SVG text fitted with textLength so it spans exactly the
// content width, margin to margin, at every viewport. Letter spacing absorbs
// the difference; glyphs are never distorted. The viewBox is cropped to cap
// height so the letters sit precisely on the section rules.
export default function Wordmark({ className = '' }) {
  return (
    <svg className={`ws-wordmark ${className}`.trim()} viewBox={`0 0 1000 ${CAP_HEIGHT}`} aria-hidden="true" focusable="false">
      <text x="0" y={CAP_HEIGHT} fontSize={FONT_SIZE} textLength="1000" lengthAdjust="spacing">WOLVSTREET</text>
    </svg>
  )
}
