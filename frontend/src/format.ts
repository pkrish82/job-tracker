/** Blank, or an http(s) URL. Same rule as HttpUrlStr in the backend's schemas/common.py. */
export const OPTIONAL_HTTP_URL = /^(https?:\/\/\S+)?$/i
export const HTTP_URL_MESSAGE = 'Must start with http:// or https://'

// Timestamps arrive from the API in UTC; formatting into local time happens here.

export function formatDate(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleDateString() : '—'
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

/** ISO timestamp → local `YYYY-MM-DD` for a date input. */
export function toDateInput(iso: string | null | undefined): string {
  if (!iso) {
    return ''
  }
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** Local `YYYY-MM-DD` from a date input → ISO timestamp at local midnight, or null. */
export function fromDateInput(value: string): string | null {
  if (!value) {
    return null
  }
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, month - 1, day).toISOString()
}

export function formatSalary(
  min: number | null | undefined,
  max: number | null | undefined,
  currency: string | null | undefined,
): string {
  const fmt = (n: number) => n.toLocaleString()
  const unit = currency ? ` ${currency}` : ''
  if (min != null && max != null) {
    return `${fmt(min)}–${fmt(max)}${unit}`
  }
  if (min != null) {
    return `${fmt(min)}+${unit}`
  }
  if (max != null) {
    return `up to ${fmt(max)}${unit}`
  }
  return '—'
}

export function label(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1)
}
