export function prefersStaticExperience(): boolean {
  const mediaMatches = (query: string) =>
    typeof window.matchMedia === 'function' && window.matchMedia(query).matches
  const saveData = Boolean(
    (navigator as Navigator & { connection?: { saveData?: boolean } }).connection
      ?.saveData,
  )
  return (
    mediaMatches('(prefers-reduced-motion: reduce)') ||
    mediaMatches('(pointer: coarse)') ||
    saveData
  )
}
