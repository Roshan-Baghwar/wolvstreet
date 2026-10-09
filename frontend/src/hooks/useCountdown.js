import { useEffect, useState } from 'react'

// Seconds left of a Retry-After wait, counting down once a second. A new
// `seconds` (a new 429) restarts it; null means no wait. It never retries.
export function useCountdown(seconds, key) {
  const [left, setLeft] = useState(seconds ?? 0)
  useEffect(() => {
    if (!seconds) { setLeft(0); return undefined }
    const end = Date.now() + seconds * 1000
    setLeft(seconds)
    const timer = setInterval(() => {
      const remaining = Math.max(0, Math.ceil((end - Date.now()) / 1000))
      setLeft(remaining)
      if (remaining === 0) clearInterval(timer)
    }, 1000)
    return () => clearInterval(timer)
  }, [seconds, key])
  return left
}
