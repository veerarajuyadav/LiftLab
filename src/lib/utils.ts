export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(' ')
}

export function formatKg(value: number): string {
  return `${value} kg`
}
