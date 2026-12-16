const numberFormat = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 2 })
const compactFormat = new Intl.NumberFormat("en-GB", { notation: "compact", maximumFractionDigits: 2 })
const dayFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" })
const unsafeCharacters: Record<string, string> = {
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}

export const escape = (value: string) => value.replace(/[&<>"']/g, (char) => unsafeCharacters[char]!)
export const label = (value: string | null) => escape(value ?? "—")
export const date = (value: string | null) => value && Number.isFinite(Date.parse(value))
  ? dayFormat.format(new Date(value))
  : "—"

export function quantity(value: string | number | null, unit = "", signed = false, compact = false) {
  if (value === null || !Number.isFinite(Number(value))) return "—"
  const number = Number(value)
  const formatted = (compact ? compactFormat : numberFormat).format(number)
  return `${signed && number > 0 ? "+" : ""}${formatted}${unit === "%" ? "%" : unit ? " " + escape(unit) : ""}`
}

export function change(value: string | null, unit = "%") {
  const sign = Number(value)
  return `<span class="${sign > 0 ? "up" : sign < 0 ? "down" : ""}">${quantity(value, unit, true)}</span>`
}

export function webUrl(value: string | null) {
  if (!value) return null
  try {
    const url = new URL(value)
    return url.protocol === "https:" || url.protocol === "http:" ? escape(url.href) : null
  } catch {
    return null
  }
}

const regionNames = new Intl.DisplayNames("en-GB", { type: "region" })

export function displayCountry(name: string | null): string {
  if (!name) return ""
  const translations: Record<string, string> = {
    "China": "Chine",
    "Taiwan": "Taïwan",
    "South Korea": "Corée du Sud",
    "United Arab Emirates": "Émirats arabes unis",
    "Saudi Arabia": "Arabie saoudite",
    "South Africa": "Afrique du Sud",
    "Indonesia": "Indonésie",
    "Thailand": "Thaïlande",
    "Mexico": "Mexique",
    "Brazil": "Brésil",
    "India": "Inde",
  }
  return translations[name] ?? name
}

export function countryName(code: string | null) {
  return code && /^[A-Z]{2}$/.test(code) ? regionNames.of(code) ?? code : code ?? "Unclassified"
}
