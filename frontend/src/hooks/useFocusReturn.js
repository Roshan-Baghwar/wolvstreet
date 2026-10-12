import { useCallback, useEffect, useRef, useState } from 'react'

// Returning keyboard focus after an inline confirmation panel is dismissed
// without acting (smoke-test F-3, Issue #106). The panel replaces the
// buttons that open it, so the trigger is a new element by the time the
// panel closes: each trigger registers itself under a key with
// `trigger(key)`, and `returnTo(key)` focuses the one rendered for that key
// once the panel (`open`) has gone. A trigger that is missing or disabled
// then is never focused; `fallback`, a focusable heading, takes focus
// instead, so focus never drops to the page. Confirming an action does not
// call `returnTo`: what follows a completed action is unchanged.
export function useFocusReturn(open, fallback) {
  const triggers = useRef(new Map())
  const [target, setTarget] = useState(null)

  useEffect(() => {
    if (target === null || open) return
    const element = triggers.current.get(target)
    if (element?.isConnected && !element.disabled) element.focus()
    else fallback?.current?.focus()
    setTarget(null)
  }, [target, open, fallback])

  const trigger = useCallback(key => element => {
    if (element) triggers.current.set(key, element)
    else triggers.current.delete(key)
  }, [])

  return { trigger, returnTo: setTarget }
}
