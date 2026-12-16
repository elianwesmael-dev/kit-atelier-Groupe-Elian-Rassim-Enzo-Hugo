import type { Issuer, WorkshopSnapshot } from "./types.ts"
import { change, countryName, date, escape, label, quantity, webUrl } from "./format.ts"
import { renderInvestment } from "./investment.ts"
import { connectTable, issuerLink, metric } from "./view.ts"

const content = document.querySelector<HTMLElement>("#content")!
let snapshot: WorkshopSnapshot | undefined

document.querySelector(".skip")?.addEventListener("click", (event) => {
  event.preventDefault()
  content.focus()
})

const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("en-GB")

function renderResearch(data: WorkshopSnapshot) {
  content.innerHTML = `
    <div class="heading"><div><h1 id="universe-title">Veille d'actualité</h1></div></div>
    <section aria-labelledby="universe-title">
      <div style="padding: 2rem 0; font-size: 1.1rem; color: var(--text);">
        Veille d’actualité — en construction
      </div>
    </section>`
}

function renderIssuer(issuer: Issuer) {
  const { news } = issuer
  const url = webUrl(news?.url ?? null)
  const metadata = [issuer.id, issuer.isin, issuer.sector, issuer.country && countryName(issuer.country)].filter(Boolean).join(" · ")
  const newsStory = news ? `
    <p class="news-title">${url ? `<a href="${url}" target="_blank" rel="noopener noreferrer">${escape(news.title)} <span aria-hidden="true">↗</span></a>` : escape(news.title)}</p>
    <p class="muted">${[news.publisher, news.date && date(news.date)].filter(Boolean).map((text) => escape(text!)).join(" · ")}</p>`
    : '<p class="muted">No news available.</p>'
  content.innerHTML = `
    <a class="back" href="#research">← Research</a>
    <div class="heading"><div><h1>${escape(issuer.name)}</h1><p>${escape(metadata)}</p></div></div>
    <dl class="metrics">
      ${metric("Last close", quantity(issuer.close, issuer.currency ?? ""), date(issuer.closeDate))}
      ${metric("1M return", change(issuer.return1m))}
      ${metric("1Y return", change(issuer.return1y))}
      ${metric("vs benchmark", change(issuer.vsBenchmark, "pts"), issuer.vsBenchmarkSince ? `Since ${date(issuer.vsBenchmarkSince)}` : "")}
    </dl>
    <div class="issuer-grid">
      <section class="panel" aria-labelledby="fundamentals-title">
        <header class="panel-header"><h2 id="fundamentals-title">Fundamentals</h2></header>
        <dl class="facts">
          ${metric("Market cap", quantity(issuer.marketCap, issuer.currency ?? "", false, true))}
          ${metric("EV / EBITDA", quantity(issuer.evToEbitda, "×"))}
          ${metric("Net debt / EBITDA", quantity(issuer.netDebtToEbitda, "×"))}
          ${metric("Revenue growth", change(issuer.revenueGrowth))}
          ${metric("Operating margin", quantity(issuer.operatingMargin, "%"))}
          ${metric("Benchmark weight", quantity(issuer.benchmarkWeight, "%"))}
          ${metric("Simulated portfolio weight", quantity(issuer.fundWeight ?? "0", "%"))}
        </dl>
      </section>
      <section class="panel news"><h2>Latest news</h2>${newsStory}</section>
    </div>`
}

function renderRoute() {
  if (!snapshot) return
  const route = location.hash.slice(1)
  const research = route === "research" || route.startsWith("research/")
  const view = research ? "research" : "investment"
  const issuer = research && snapshot.issuers.find((item) => route === `research/${encodeURIComponent(item.id)}`)
  const title = research ? "Veille d'actualité" : "Investissement"
  document.title = `Workshop · ${issuer ? issuer.name : title}`
  document.querySelectorAll<HTMLElement>("nav [data-view]").forEach((item) => {
    if (item.dataset.view === view) item.setAttribute("aria-current", "page")
    else item.removeAttribute("aria-current")
  })

  if (issuer) renderIssuer(issuer)
  else if (route.startsWith("research/")) {
    content.innerHTML = '<div class="heading"><h1>Issuer not found</h1></div><a class="button" href="#research">Back to research</a>'
  } else if (research) renderResearch(snapshot)
  else renderInvestment(content, snapshot)
}

async function load() {
  content.setAttribute("aria-busy", "true")
  content.innerHTML = '<p role="status">Loading data…</p>'
  try {
    const response = await fetch(new URL("api/workshop.json", document.baseURI))
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    snapshot = await response.json() as WorkshopSnapshot
    renderRoute()
  } catch {
    snapshot = undefined
    content.innerHTML = '<h1>Data unavailable</h1><p role="alert">Could not load the dashboard.</p><button id="retry" type="button">Retry</button>'
    content.querySelector("#retry")?.addEventListener("click", () => void load())
  } finally {
    content.setAttribute("aria-busy", "false")
  }
}

addEventListener("hashchange", () => {
  renderRoute()
  content.focus({ preventScroll: true })
  scrollTo(0, 0)
})
void load()
