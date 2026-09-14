export function safeDownloadName(value, fallback = 'document.pdf') {
  const basename = String(value || fallback).replaceAll('\\', '/').split('/').at(-1)
  const name = [...basename].map((character) => {
    const code = character.charCodeAt(0)
    return code < 32 || code === 127 ? '_' : character
  }).join('').replace(/[<>:"|?*]/g, '_').trim().slice(0, 180)
  return name || fallback
}

export function downloadBlob(blob, filename) {
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = safeDownloadName(filename)
  link.hidden = true
  document.body.append(link)
  try {
    link.click()
  } finally {
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0)
  }
}
