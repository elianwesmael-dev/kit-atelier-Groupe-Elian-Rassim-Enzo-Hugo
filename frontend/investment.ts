import type { WorkshopSnapshot } from "./types.ts"
import { countryName, escape, quantity } from "./format.ts"
import { connectTable, metric } from "./view.ts"

export function renderInvestment(content: HTMLElement, data: WorkshopSnapshot) {
  const { benchmark, portfolio } = data
  content.innerHTML = `
    <div class="heading investment-heading">
      <div><h1>${escape(data.fund.name)}</h1><p>10 ETF pays · équipondéré · données Yahoo Finance</p></div>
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
    </div>`

  const composition = content.querySelector<HTMLElement>("#book-table")!
  const title = content.querySelector<HTMLElement>("#holdings-title")!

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

  drawTable()
}
