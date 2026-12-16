import type { WorkshopSnapshot, StrategyData } from "./types.ts"
import { displayCountry, escape, webUrl } from "./format.ts"

function formatDate(dateStr: string | null): string {
  if (!dateStr || !Number.isFinite(Date.parse(dateStr))) return "—"
  try {
    return new Date(dateStr).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" })
  } catch {
    return dateStr
  }
}

export function renderResearch(content: HTMLElement, data: WorkshopSnapshot) {
  const newsData = data.news
  if (!newsData || !newsData.available || !newsData.countries || newsData.countries.length === 0) {
    content.innerHTML = `
      <div class="heading"><div><h1 id="universe-title">Veille d'actualité</h1></div></div>
      <section aria-labelledby="universe-title">
        <div style="padding: 2rem 0; font-size: 1.1rem; color: var(--text);">
          Données indisponibles
        </div>
      </section>`
    return
  }

  const strategies = (data.strategies || {}) as Record<string, StrategyData>
  let currentKey = data.defaultStrategy || "max_sharpe_lo"

  content.innerHTML = `
    <div class="heading">
      <div>
        <h1 id="universe-title">Veille d'actualité</h1>
        <p id="news-updated"></p>
      </div>
    </div>
    <div style="margin-bottom: 1.5rem;" id="news-alert-banner"></div>
    <div style="margin-bottom: 1.5rem; display: flex; gap: 0.5rem;" aria-label="Sélecteur de stratégie">
      <button class="button ${currentKey === 'max_sharpe_lo' ? 'active-strategy' : 'secondary'}" data-strategy="max_sharpe_lo">Max Sharpe LO</button>
      <button class="button ${currentKey === 'max_sharpe_ls' ? 'active-strategy' : 'secondary'}" data-strategy="max_sharpe_ls">Max Sharpe LS</button>
      <button class="button ${currentKey === 'equal_weight' ? 'active-strategy' : 'secondary'}" data-strategy="equal_weight">Équipondéré</button>
    </div>
    <div id="news-cards-grid" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 1.5rem; margin-bottom: 2rem;"></div>
    ${newsData.note ? `<div style="font-size: 11px; color: var(--muted); margin-top: 2rem; border-top: 1px solid var(--rule); padding-top: 1rem;">${escape(newsData.note)}</div>` : ''}
  `

  const updatedEl = content.querySelector<HTMLElement>("#news-updated")!
  const alertEl = content.querySelector<HTMLElement>("#news-alert-banner")!
  const gridEl = content.querySelector<HTMLElement>("#news-cards-grid")!
  const buttons = content.querySelectorAll<HTMLButtonElement>("[data-strategy]")

  function updateNewsView(key: string) {
    currentKey = key
    const strat: StrategyData = strategies[key]
    const holdings = strat?.portfolio?.etfHoldings || data.portfolio.etfHoldings || []

    const weightMap = new Map<string, number>()
    holdings.forEach(h => {
      weightMap.set(h.country, h.weight)
    })

    if (newsData && newsData.updated) {
      updatedEl.textContent = `Mise à jour : ${formatDate(newsData.updated)}`
    } else {
      updatedEl.textContent = ""
    }

    const countries = newsData?.countries || []
    let negativeCountries = countries.filter(c => c.label === "négatif")
    let alertHtml = ""
    if (negativeCountries.length > 0) {
      negativeCountries.sort((a, b) => {
        const wA = Math.abs(weightMap.get(a.country) ?? 0)
        const wB = Math.abs(weightMap.get(b.country) ?? 0)
        return wB - wA
      })
      const topNeg = negativeCountries[0]
      const wNeg = (weightMap.get(topNeg.country) ?? 0) * 100
      alertHtml = `<strong>À surveiller :</strong> ${escape(displayCountry(topNeg.country))} — ${wNeg.toFixed(2)} % du fonds, sentiment ${topNeg.sentiment.toFixed(2)}`
    } else {
      alertHtml = `Aucun signal négatif cette semaine`
    }

    alertEl.innerHTML = `
      <div style="padding: 0.75rem 1rem; background: var(--chrome); border: 1px solid var(--rule); border-radius: 4px; font-size: 0.95rem;">
        ${alertHtml}
      </div>
    `

    // Sort countries by absolute weight in selected strategy descending
    const sortedCountries = [...countries].sort((a, b) => {
      const wA = Math.abs(weightMap.get(a.country) ?? 0)
      const wB = Math.abs(weightMap.get(b.country) ?? 0)
      return wB - wA
    })

    gridEl.innerHTML = sortedCountries.map(c => {
      if (!c.articles || c.articles.length === 0) {
        return `
          <div class="panel" style="background: var(--chrome); border: 1px solid var(--rule); border-radius: 6px; padding: 1.25rem;">
            <h2 style="font-size: 1.1rem; margin-bottom: 0.5rem;">${escape(displayCountry(c.country))}</h2>
            <p class="muted">Données indisponibles</p>
          </div>
        `
      }

      const w = (weightMap.get(c.country) ?? 0) * 100
      const colorClass = c.label === "positif" ? "up" : c.label === "négatif" ? "down" : "muted"
      const x = Math.round(c.positive_share * c.count)
      const y = Math.round(c.negative_share * c.count)
      
      const articlesHtml = c.articles.map(art => {
        const artUrl = webUrl(art.url)
        const meta = [art.source, formatDate(art.date)].filter(Boolean).join(" · ")
        return `
          <div style="margin-bottom: 0.75rem; font-size: 0.9rem;">
            <p style="margin-bottom: 2px;">
              ${artUrl ? `<a href="${artUrl}" target="_blank" rel="noopener noreferrer">${escape(art.title)} <span aria-hidden="true">↗</span></a>` : escape(art.title)}
            </p>
            ${meta ? `<p class="muted" style="font-size: 0.8rem;">${escape(meta)}</p>` : ''}
          </div>
        `
      }).join("")

      return `
        <div class="panel" style="background: var(--chrome); border: 1px solid var(--rule); border-radius: 6px; padding: 1.25rem; display: flex; flex-direction: column; justify-content: space-between;">
          <div>
            <div style="display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 0.5rem;">
              <h2 style="font-size: 1.15rem; font-weight: 650;">${escape(displayCountry(c.country))}</h2>
              <span class="muted" style="font-size: 0.85rem;">Poids : ${w.toFixed(2)} %</span>
            </div>
            <div style="margin-bottom: 1rem; font-size: 0.95rem;">
              Sentiment : <strong class="${colorClass}">${c.sentiment.toFixed(2)}</strong> (${escape(c.label)})<br>
              <span class="muted" style="font-size: 0.85rem;">${x} titres positifs / ${y} négatifs sur ${c.count}</span>
            </div>
            <div style="border-top: 1px solid var(--rule); padding-top: 0.75rem; margin-top: 0.75rem;">
              <h3 style="font-size: 0.9rem; font-weight: 600; margin-bottom: 0.5rem; color: var(--muted);">Derniers articles</h3>
              ${articlesHtml}
            </div>
          </div>
        </div>
      `
    }).join("")

    buttons.forEach(btn => {
      if (btn.dataset.strategy === key) {
        btn.classList.add("active-strategy")
        btn.classList.remove("secondary")
      } else {
        btn.classList.remove("active-strategy")
        btn.classList.add("secondary")
      }
    })
  }

  buttons.forEach(btn => {
    btn.addEventListener("click", () => {
      const stratKey = btn.dataset.strategy
      if (stratKey) updateNewsView(stratKey)
    })
  })

  updateNewsView(currentKey)
}
