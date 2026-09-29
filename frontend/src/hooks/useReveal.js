import { useEffect } from 'react'

// One-time structural reveals for [data-reveal] elements inside rootRef.
// Re-run when `key` changes (the route), so each page reveals once.
export function useReveal(rootRef, key) {
  useEffect(() => {
    const root = rootRef.current
    if (!root) return undefined
    const items = Array.from(root.querySelectorAll('[data-reveal]'))
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced || !('IntersectionObserver' in window)) {
      items.forEach(item => item.classList.add('is-in'))
      return undefined
    }
    root.classList.add('ws-motion')
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-in')
          observer.unobserve(entry.target)
        }
      })
    }, { threshold: 0.15, rootMargin: '0px 0px -8% 0px' })
    items.forEach(item => observer.observe(item))
    return () => {
      observer.disconnect()
      root.classList.remove('ws-motion')
    }
  }, [rootRef, key])
}
