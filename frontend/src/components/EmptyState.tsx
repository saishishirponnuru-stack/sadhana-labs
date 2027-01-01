export function EmptyState({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <div className="border border-dashed border-cream/25 px-5 py-6">
      <h3 className="font-semibold text-cream">{title}</h3>
      <div className="mt-2 text-sm leading-relaxed text-cream/65">{children}</div>
    </div>
  )
}
