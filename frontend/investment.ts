import type { WorkshopSnapshot, StrategyData } from "./types.ts"
import { countryName, displayCountry, escape, quantity } from "./format.ts"
import { connectTable, metric } from "./view.ts"

export function renderInvestment(content: HTMLElement, data: WorkshopSnapshot) {
  const { benchmark } = data
  const strategies = (data.strategies || {
    max_sharpe_lo: {
      cumulativePerformance: data.fund.cumulativePerformance,
      annualizedPerformance: data.fund.annualizedPerformance,
      portfolio: data.portfolio,
      performanceAttribution: data.performanceAttribution,
    },
    max_sharpe_ls: {
      cumulativePerformance: 0,
      annualizedPerformance: 0,
      portfolio: { simulated: true, totalWeight: 100, etfHoldings: [] },
      performanceAttribution: data.performanceAttribution,
    },
    equal_weight: {
      cumulativePerformance: 0,
      annualizedPerformance: 0,
      portfolio: { simulated: true, totalWeight: 100, etfHoldings: [] },
      performanceAttribution: data.performanceAttribution,
    },
  }) as Record<string, StrategyData>

  let currentKey = data.defaultStrategy || "max_sharpe_lo"

  content.innerHTML = `
    <div class="heading investment-heading">
      <div>
        <h1 id="inv-title">Fonds ETF Pays Émergents</h1>
        <p id="inv-subtitle"></p>
      </div>
      <dl class="reference">
        <div><dt>Benchmark</dt><dd>MSCI EM (EEM)</dd></div>
      </dl>
    </div>
    <div style="margin-bottom: 1.5rem; display: flex; gap: 0.5rem;" aria-label="Sélecteur de stratégie">
      <button class="button ${currentKey === 'max_sharpe_lo' ? 'active-strategy' : 'secondary'}" data-strategy="max_sharpe_lo">Max Sharpe LO</button>
      <button class="button ${currentKey === 'max_sharpe_ls' ? 'active-strategy' : 'secondary'}" data-strategy="max_sharpe_ls">Max Sharpe LS</button>
      <button class="button ${currentKey === 'equal_weight' ? 'active-strategy' : 'secondary'}" data-strategy="equal_weight">Équipondéré</button>
    </div>
    <div id="exposures-container"></div>
    <dl class="metrics" id="inv-metrics" aria-label="Portfolio and benchmark statistics"></dl>
    <div class="book-grid single-column">
      <section class="panel book-panel" aria-labelledby="holdings-title">
        <header class="panel-header panel-heading">
          <h2 id="holdings-title">Portfolio holdings</h2>
        </header>
        <div id="book-table"></div>
      </section>
      <section class="panel book-panel" aria-labelledby="attribution-title">
        <header class="panel-header panel-heading" id="attribution-header">
          <h2 id="attribution-title">Attribution de performance (Brinson)</h2>
        </header>
        <div id="attribution-table"></div>
      </section>
      <section class="panel book-panel" aria-labelledby="risk-title" style="grid-column: 1 / -1;">
        <header class="panel-header panel-heading" id="risk-header">
          <h2 id="risk-title">Contribution au risque — 36 derniers mois</h2>
        </header>
        <div id="risk-table"></div>
      </section>
    </div>`

  const titleEl = content.querySelector<HTMLElement>("#inv-title")!
  const subtitleEl = content.querySelector<HTMLElement>("#inv-subtitle")!
  const metricsEl = content.querySelector<HTMLElement>("#inv-metrics")!
  const exposuresContainer = content.querySelector<HTMLElement>("#exposures-container")!
  const composition = content.querySelector<HTMLElement>("#book-table")!
  const holdingsTitle = content.querySelector<HTMLElement>("#holdings-title")!
  const attributionHeader = content.querySelector<HTMLElement>("#attribution-header")!
  const attributionContainer = content.querySelector<HTMLElement>("#attribution-table")!
  const riskHeader = content.querySelector<HTMLElement>("#risk-header")!
  const riskContainer = content.querySelector<HTMLElement>("#risk-table")!
  const buttons = content.querySelectorAll<HTMLButtonElement>("[data-strategy]")

  function strategyName(key: string): string {
    if (key === "max_sharpe_lo") return "Max Sharpe LO"
    if (key === "max_sharpe_ls") return "Max Sharpe LS"
    if (key === "equal_weight") return "Équipondéré"
    return key
  }

  function updateView(key: string) {
    currentKey = key
    const strat: StrategyData = strategies[key as keyof typeof strategies]
    const holdings = strat.portfolio.etfHoldings
    const attr = strat.performanceAttribution

    // Update buttons styling
    buttons.forEach(btn => {
      if (btn.dataset.strategy === key) {
        btn.classList.add("active-strategy")
        btn.classList.remove("secondary")
      } else {
        btn.classList.remove("active-strategy")
        btn.classList.add("secondary")
      }
    })

    // Title & Subtitle
    titleEl.textContent = "Fonds ETF Pays Émergents"
    subtitleEl.textContent = `${holdings.length} ETF pays · ${strategyName(key)} · données Yahoo Finance`

    // Exposures cards for LS only
    if (key === "max_sharpe_ls" && strat.portfolio.exposures) {
      const exp = strat.portfolio.exposures
      exposuresContainer.innerHTML = `
        <dl class="metrics" aria-label="Expositions Long/Short" style="margin-bottom: 1.5rem;">
          ${metric("Exposition longue", (exp.long * 100).toFixed(2) + "%")}
          ${metric("Exposition courte", (exp.short * 100).toFixed(2) + "%")}
          ${metric("Exposition nette", (exp.net * 100).toFixed(2) + "%")}
          ${metric("Exposition brute", (exp.gross * 100).toFixed(2) + "%")}
        </dl>
        <p style="margin-top: -1rem; margin-bottom: 1.5rem; font-size: 0.85rem; color: var(--muted);">Poids cibles au dernier rééquilibrage</p>`
    } else {
      exposuresContainer.innerHTML = ""
    }

    // Metrics
    metricsEl.innerHTML = `
      ${metric("Nombre de positions", quantity(holdings.length))}
      ${metric("Performance cumulée (fonds)", quantity(strat.cumulativePerformance * 100, "%"))}
      ${metric("Performance annualisée (fonds)", quantity(strat.annualizedPerformance * 100, "%"))}
      ${metric("Performance cumulée (EEM)", quantity(benchmark.cumulativePerformance * 100, "%"))}
      ${metric("Performance annualisée (EEM)", quantity(benchmark.annualizedPerformance * 100, "%"))}`

    // Holdings Table
    holdingsTitle.textContent = "Composition du portefeuille"
    composition.innerHTML = `
      <div class="table-scroll" tabindex="0" role="region" aria-label="${holdingsTitle.textContent}">
        <table class="book-table"><thead><tr><th scope="col">Ticker</th><th scope="col">Pays</th>
        <th scope="col" class="number">Poids</th><th scope="col" class="number">Poids benchmark</th><th scope="col" class="number">Poids actif</th><th scope="col" class="number">Rendement 1 mois</th><th scope="col" class="number">Rendement 12 mois</th></tr></thead><tbody></tbody></table>
      </div>
      <div class="pagination"></div>`
    connectTable(composition, () => holdings, (row) => `
      <tr><th scope="row">${escape(row.ticker)}</th>
        <td>${escape(displayCountry(countryName(row.country)))}</td>
        <td class="number"><span class="${row.weight > 0 ? "" : row.weight < 0 ? "down" : ""}">${row.weight > 0 ? "+" : ""}${row.weight < 0 ? "-" : ""}${Math.abs(row.weight * 100).toFixed(2)}%</span></td>
        <td class="number">${(row.benchmarkWeight * 100).toFixed(2)}%</td>
        <td class="number"><span class="${row.activeWeight > 0 ? "up" : row.activeWeight < 0 ? "down" : ""}">${row.activeWeight >= 0 ? "+" : ""}${(row.activeWeight * 100).toFixed(2)}%</span></td>
        <td class="number">${(row.return1m * 100).toFixed(2)}%</td>
        <td class="number">${(row.return1y * 100).toFixed(2)}%</td></tr>`, 7)

    // Attribution Table
    attributionHeader.innerHTML = `<h2 id="attribution-title">Attribution de performance (Brinson) — ${attr.nMonths} derniers mois</h2>`
    const countriesList = Object.values(attr.countries).sort((a, b) => b.totalAllocationEffect - a.totalAllocationEffect)
    attributionContainer.innerHTML = `
      <div class="table-scroll" tabindex="0" role="region" aria-label="Attribution de performance">
        <table class="book-table">
          <thead>
            <tr>
              <th scope="col">Pays</th>
              <th scope="col" class="number">Poids actif moyen</th>
              <th scope="col" class="number">Rendement cumulé</th>
              <th scope="col" class="number">Effet allocation</th>
            </tr>
          </thead>
          <tbody>
            ${countriesList.map(item => {
              const name = item.country === "Autres" ? "Autres" : displayCountry(countryName(item.country))
              const aw = item.averageActiveWeight * 100
              const ret = item.cumulativeReturn * 100
              const eff = item.totalAllocationEffect * 100
              return `<tr>
                <th scope="row">${escape(name)}</th>
                <td class="number"><span class="${aw > 0 ? "up" : aw < 0 ? "down" : ""}">${aw >= 0 ? "+" : ""}${aw.toFixed(2)}%</span></td>
                <td class="number">${ret.toFixed(2)}%</td>
                <td class="number"><span class="${eff > 0 ? "up" : eff < 0 ? "down" : ""}">${eff >= 0 ? "+" : ""}${eff.toFixed(2)}%</span></td>
              </tr>`
            }).join("")}
          </tbody>
        </table>
      </div>
      <div style="padding: 1rem; font-size: 0.9rem; color: var(--muted);">
        <p>Somme des effets = somme des écarts mensuels fonds − EEM : ${(attr.sumEffects * 100).toFixed(2)} %</p>
        <p style="margin-top: 0.5rem; font-size: 0.85rem;">Approximation arithmétique, différente de l'écart de performance cumulée affiché en haut. Poids du benchmark reconstitués par dérive depuis la composition iShares du 11/12/2026. Effet sélection nul par construction (chaque ETF réplique l'indice de son pays).</p>
      </div>`

    // Risk Contribution Section
    const riskData = strat.portfolio.riskContribution
    if (riskData) {
      riskHeader.innerHTML = `<h2 id="risk-title">Contribution au risque — 36 derniers mois</h2>`
      const fundVol = riskData.fundVolatility * 100
      const items = [...riskData.riskContributions].sort((a: any, b: any) => b.riskShare - a.riskShare)

      riskContainer.innerHTML = `
        <div style="padding: 1rem 1.25rem; font-size: 0.95rem; border-bottom: 1px solid var(--border);">
          <strong>Volatilité annualisée du fonds :</strong> <span style="font-weight: 600;">${fundVol.toFixed(2)} %</span>
        </div>
        <div class="table-scroll" tabindex="0" role="region" aria-label="Contribution au risque">
          <table class="book-table">
            <thead>
              <tr>
                <th scope="col">Ticker</th>
                <th scope="col">Pays</th>
                <th scope="col" class="number">Poids</th>
                <th scope="col" class="number">Part du risque</th>
                <th scope="col" class="number">Contribution</th>
              </tr>
            </thead>
            <tbody>
              ${items.map((item: any) => {
                const w = item.weight * 100
                const share = item.riskShare * 100
                const contrib = item.riskContribution * 100
                return `<tr>
                  <th scope="row">${escape(item.ticker)}</th>
                  <td>${escape(displayCountry(countryName(item.country)))}</td>
                  <td class="number"><span class="${w > 0 ? "" : w < 0 ? "down" : ""}">${w > 0 ? "+" : ""}${w < 0 ? "-" : ""}${Math.abs(w).toFixed(2)}%</span></td>
                  <td class="number"><span class="${share > 0 ? "" : share < 0 ? "down" : ""}">${share > 0 ? "+" : ""}${share < 0 ? "-" : ""}${Math.abs(share).toFixed(2)}%</span></td>
                  <td class="number"><span class="${contrib > 0 ? "" : contrib < 0 ? "down" : ""}">${contrib > 0 ? "+" : ""}${contrib < 0 ? "-" : ""}${Math.abs(contrib).toFixed(2)}%</span></td>
                </tr>`
              }).join("")}
            </tbody>
          </table>
        </div>`
    } else {
      riskHeader.innerHTML = `<h2 id="risk-title">Contribution au risque — 36 derniers mois</h2>`
      riskContainer.innerHTML = `<p style="padding: 1rem;">Données non disponibles</p>`
    }
  }

  buttons.forEach(btn => {
    btn.addEventListener("click", () => {
      const stratKey = btn.dataset.strategy
      if (stratKey) {
        updateView(stratKey)
      }
    })
  })

  updateView(currentKey)
}
