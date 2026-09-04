import { useLayoutEffect, useRef } from 'react'

// Native modal behavior supplies focus containment and makes the background inert.
export default function Modal({ children, className, onClose, busy = false, ...props }) {
  const ref = useRef(null)
  const opener = useRef(document.activeElement)
  useLayoutEffect(() => {
    const previous = opener.current
    const dialog = ref.current
    dialog.showModal()
    return () => {
      dialog.close()
      if (previous?.isConnected) previous.focus()
    }
  }, [])
  function containFocus(event) {
    if (event.key !== 'Tab') return
    const controls = [...ref.current.querySelectorAll('button, input, select, textarea, a[href], [tabindex]')]
      .filter(node => !node.disabled && node.tabIndex >= 0 && node.getClientRects().length)
    const first = controls[0], last = controls.at(-1)
    if (!first) { event.preventDefault(); return }
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
  }
  return <dialog {...props} ref={ref} className={`native-admin-modal ${className || ''}`} onKeyDown={containFocus} onCancel={event => { event.preventDefault(); if (!busy) onClose() }} onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose() }}>{children}</dialog>
}
