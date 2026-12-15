import type { WorkshopSnapshot } from "./types.ts"
import { countryName, escape, quantity } from "./format.ts"
import { connectTable, metric } from "./view.ts"

export function renderInvestment(content: HTMLElement, data: WorkshopSnapshot) {
  const { benchmark, portfolio, performanceAttribution } = data
  content.innerHTML = `
    <div class="heading investment-heading">
      <div><h1>${escape(data.fund.name)}</h1><p>${portfolio.etfHoldings.length} ETF pays · équipondéré · données Yahoo Finance</p></div>
      <dl class="reference"><div><dt>Benchmark</dt><dd>MSCI EM (EEM)</dd></div>
      </dl>
    </div>
    <dl class="metrics" aria-label="Portfolio and benchmark statistics">
      ${metric("Positions", quantity(portfolio.etfHoldings.length))}
      ${metric("Cumulative performance (Fund)", quantity(data.fund.cumulativePerformance * 100, "%"))}
      ${metric("Annualized performance (Fund)", quantity(data.fund.annualizedPerformance * 100, "%"))}
      ${metric("Cumulative performance (EEM)", quantity(benchmark.cumulativePerformance * 100, "%"))}
      ${metric("Annualized performance (EEM)", quantity(benchmark.annualizedPerformance * 100, "%"))}
    </dl>
    <div class="book-grid single-column">
      <section class="panel book-panel" aria-labelledby="holdings-title">
        <header class="panel-header panel-heading">
          <h2 id="holdings-title">Portfolio holdings</h2>
        </header>
        <div id="book-table"></div>
      </section>
      <section class="panel book-panel" aria-labelledby="attribution-title">
        <header class="panel-header panel-heading">
          <h2 id="attribution-title">Attribution de performance (Brinson) — ${performanceAttribution.nMonths} derniers mois</h2>
        </header>
        <div id="attribution-table"></div>
      </section>
    </div>`

  const composition = content.querySelector<HTMLElement>("#book-table")!
  const title = content.querySelector<HTMLElement>("#holdings-title")!
  const attributionContainer = content.querySelector<HTMLElement>("#attribution-table")!

  function drawTable() {
    title.textContent = "Portfolio holdings"
    composition.innerHTML = `
      <div class="table-scroll" tabindex="0" role="region" aria-label="${title.textContent}">
        <table class="book-table"><thead><tr><th scope="col">Ticker</th><th scope="col">Country</th>
        <th scope="col" class="number">Weight</th><th scope="col" class="number">Benchmark weight</th><th scope="col" class="number">Active weight</th><th scope="col" class="number">Return (1m)</th><th scope="col" class="number">Return (12m)</th></tr></thead><tbody></tbody></table>
      </div>
      <div class="pagination"></div>`
    connectTable(composition, () => portfolio.etfHoldings, (row) => `
      <tr><th scope="row">${escape(row.ticker)}</th>
        <td>${escape(countryName(row.country))}</td>
        <td class="number">${(row.weight * 100).toFixed(2)}%</td>
        <td class="number">${(row.benchmarkWeight * 100).toFixed(2)}%</td>
        <td class="number"><span class="${row.activeWeight > 0 ? "up" : row.activeWeight < 0 ? "down" : ""}">${row.activeWeight >= 0 ? "+" : ""}${(row.activeWeight * 100).toFixed(2)}%</span></td>
        <td class="number">${(row.return1m * 100).toFixed(2)}%</td>
        <td class="number">${(row.return1y * 100).toFixed(2)}%</td></tr>`, 7)
  }

  function drawAttributionTable() {
    const countriesList = Object.values(performanceAttribution.countries).sort((a, b) => b.totalAllocationEffect - a.totalAllocationEffect)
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
              const name = item.country === "Autres" ? "Autres" : countryName(item.country)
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
        <p>Somme des effets = somme des écarts mensuels fonds − EEM : ${(performanceAttribution.sumEffects * 100).toFixed(2)} %</p>
        <p style="margin-top: 0.5rem; font-size: 0.85rem;">Approximation arithmétique, différente de l'écart de performance cumulée affiché en haut. Poids du benchmark reconstitués par dérive depuis la composition iShares du 11/12/2026. Effet sélection nul par construction (chaque ETF réplique l'indice de son pays).</p>
      </div>`
  }

  drawTable()
  drawAttributionTable()
}
