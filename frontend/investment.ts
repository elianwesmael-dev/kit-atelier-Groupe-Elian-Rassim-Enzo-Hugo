import type { Exposure, WorkshopSnapshot } from "./types.ts"
import { countryName, escape, quantity } from "./format.ts"
import { connectTable, issuerLink, metric } from "./view.ts"

const sectorName = (key: string | null) => key ?? "Unclassified"
const delta = (value: number) => quantity(value, "pt", true).replace("-", "−")

function sectorPanel(rows: Exposure[]) {
  const scale = Math.max(1, ...rows.map((row) => Math.ceil(Math.abs(row.activeWeight))))
  return `
    <section class="panel" aria-labelledby="sector-title">
      <header class="panel-header panel-heading"><h2 id="sector-title">Sector weights vs benchmark</h2><span class="unit">points</span></header>
      <ul class="exposure-list sectors">${rows.map((row) => {
        const name = escape(sectorName(row.key))
        const size = Math.abs(row.activeWeight) / scale * 50
        const tip = `Portfolio ${quantity(row.fundWeight, "%")} · Benchmark ${quantity(row.benchmarkWeight, "%")}`
        return `<li title="${tip}">
          <span>${name}<span class="visually-hidden"> · ${tip}</span></span>
          <span class="diverging-track" aria-hidden="true"><i style="left:${row.activeWeight < 0 ? 50 - size : 50}%;width:${size}%"></i></span>
          <span class="number ${row.activeWeight === 0 ? "muted" : ""}">${delta(row.activeWeight)}</span>
        </li>`
      }).join("")}</ul>
      <div class="exposure-axis" aria-hidden="true"><span><b>−${scale}</b><b>0</b><b>+${scale}</b></span></div>
    </section>`
}

function countryPanel(rows: Exposure[]) {
  const scale = Math.max(1, ...rows.map((row) => Math.max(row.fundWeight, row.benchmarkWeight)))
  return `
    <section class="panel" aria-labelledby="country-title">
      <header class="panel-header panel-heading"><h2 id="country-title">Country exposure</h2><span class="unit">%</span></header>
      <div class="country-exposures">
        <table class="country-table">
          <thead><tr><th scope="col">Country</th><th aria-hidden="true"></th><th scope="col" class="number"><i aria-hidden="true" class="fund-mark"></i>Portfolio</th><th scope="col" class="number"><i aria-hidden="true" class="benchmark-mark"></i>Benchmark</th></tr></thead>
          <tbody>${rows.map((row) => `<tr>
            <th scope="row">${escape(countryName(row.key))}</th>
            <td aria-hidden="true"><span class="country-bars"><i class="fund-mark" style="width:${row.fundWeight / scale * 100}%"></i>
            <i class="benchmark-mark" style="width:${row.benchmarkWeight / scale * 100}%"></i></span></td>
            <td class="number ${row.fundWeight === 0 ? "muted" : ""}">${quantity(row.fundWeight, "%")}</td>
            <td class="number">${quantity(row.benchmarkWeight, "%")}</td>
          </tr>`).join("")}</tbody>
        </table>
      </div>
    </section>`
}

export function renderInvestment(content: HTMLElement, data: WorkshopSnapshot) {
  const { benchmark, portfolio } = data
  content.innerHTML = `
    <div class="heading investment-heading">
      <div><h1>${escape(data.fund.name)}</h1>${portfolio.simulated ? '<p>Simulated portfolio</p>' : ""}</div>
      <dl class="reference"><div><dt>Benchmark</dt><dd>${escape(benchmark.name)}</dd></div>
      </dl>
    </div>
    <dl class="metrics" aria-label="Portfolio and benchmark statistics">
      ${metric("Positions", quantity(portfolio.positions.length))}
      ${metric("Total weight", quantity(portfolio.totalWeight, "%"))}
      ${metric("Benchmark constituents", quantity(benchmark.constituents.length))}
      ${metric("FMP coverage", `${benchmark.matched} / ${benchmark.constituents.length}`)}
    </dl>
    <div class="book-grid">
      <section class="panel book-panel" aria-labelledby="holdings-title">
        <header class="panel-header panel-heading">
          <h2 id="holdings-title">Portfolio holdings</h2>
          <div class="segments" role="group" aria-label="Holdings view">
            <button type="button" aria-pressed="true" data-book="fund">Portfolio</button>
            <button type="button" aria-pressed="false" data-book="decisions">Decisions</button>
            <button type="button" aria-pressed="false" data-book="benchmark">Benchmark</button>
          </div>
        </header>
        <div id="book-table"></div>
      </section>
      <div class="exposure-grid">
        ${sectorPanel(portfolio.exposures.sectors)}
        ${countryPanel(portfolio.exposures.countries)}
      </div>
    </div>`

  const composition = content.querySelector<HTMLElement>("#book-table")!
  const title = content.querySelector<HTMLElement>("#holdings-title")!
  const buttons = content.querySelectorAll<HTMLButtonElement>("[data-book]")

  function drawTable(mode: "fund" | "benchmark" | "decisions") {
    title.textContent = mode === "benchmark" ? "Benchmark constituents" : mode === "decisions" ? "Prises de décision (Long/Short)" : "Portfolio holdings"
    buttons.forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.book === mode))
    })
    if (mode === "benchmark") {
      composition.innerHTML = `
        <div class="table-scroll" tabindex="0" role="region" aria-label="${title.textContent}">
          <table class="book-table"><thead><tr><th scope="col">Issuer</th><th scope="col" class="book-classification">Sector</th>
          <th scope="col" class="number">Weight</th></tr></thead><tbody></tbody></table>
        </div>
        <div class="pagination"></div>`
      connectTable(composition, () => benchmark.constituents, (row) => `
        <tr><th scope="row">${row.issuerId ? issuerLink(row.issuerId, row.name) : escape(row.name)}
          <small class="ticker">${row.issuerId ? escape(countryName(row.country)) : "No FMP profile"}</small></th>
          <td class="book-classification">${escape(sectorName(row.sector))}</td>
          <td class="number">${quantity(row.weight, "%")}</td></tr>`, 3)
    } else if (mode === "decisions") {
      const directions = [...new Set(portfolio.positions.map((p) => p.direction))].sort()
      composition.innerHTML = `
        <div class="filters" style="margin-bottom: 1rem;">
          <label>Filter<input id="decision-search" type="search" placeholder="Position, ticker or thesis" autocomplete="off"></label>
          <label>Sens<select id="decision-direction"><option value="">Tous les sens</option>${directions.map((d) => `<option value="${escape(d)}">${escape(d.toUpperCase())}</option>`).join("")}</select></label>
        </div>
        <div class="table-scroll" tabindex="0" role="region" aria-label="${title.textContent}">
          <table class="book-table"><thead><tr><th scope="col">Position</th><th scope="col">Sens</th><th scope="col">Justification / Thèse</th><th scope="col">Macro GDELT (Z, Intensité, Composite)</th><th scope="col" class="number">Impact exposition</th></tr></thead><tbody></tbody></table>
        </div>
        <div class="pagination"></div>`
      const searchInput = composition.querySelector<HTMLInputElement>("#decision-search")!
      const dirSelect = composition.querySelector<HTMLSelectElement>("#decision-direction")!
      const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("en-GB")
      const updateDecisions = connectTable(composition, () => {
        const query = fold(searchInput.value.trim())
        return portfolio.positions.filter((pos) =>
          (!dirSelect.value || pos.direction === dirSelect.value) &&
          fold(`${pos.name} ${pos.issuerId} ${pos.thesis}`).includes(query))
      }, (pos) => {
        const gdelt = pos.gdelt
        const comp = gdelt ? gdelt.compositeScore : 0
        const compClass = comp > 0 ? "positive" : comp < 0 ? "negative" : "neutral"
        const zScore = gdelt ? gdelt.zScore : 0
        const intensity = gdelt ? gdelt.intensityRatio : 1
        const sig = gdelt ? gdelt.signal : "Neutre"
        const risk = gdelt ? gdelt.riskLevel : "Modéré"
        const themes = gdelt && gdelt.themeScores ? gdelt.themeScores : { politics: 0, centralBank: 0, growth: 0 }
        const topArt = gdelt && gdelt.recentArticles && gdelt.recentArticles[0] ? gdelt.recentArticles[0] : null
        
        const barWidth = Math.min(100, Math.abs(comp))
        const barColor = comp > 0 ? "var(--positive, #10b981)" : "var(--negative, #ef4444)"
        
        const gdeltCell = `
          <div style="font-size: 0.9em;">
            <div><strong>Signal :</strong> ${escape(sig)} | <strong>Risque :</strong> ${escape(risk)}</div>
            <div><strong>Z-Score :</strong> ${zScore > 0 ? "+" : ""}${zScore} | <strong>Intensité :</strong> ${intensity}×</div>
            <div><strong>Composite :</strong> <span class="${compClass}"><strong>${comp > 0 ? "+" : ""}${comp}</strong></span></div>
            <div style="background:#e5e7eb; border-radius:4px; height:6px; width:100%; margin:4px 0; overflow:hidden;">
              <div style="background:${barColor}; width:${barWidth}%; height:100%;"></div>
            </div>
            <details style="margin-top:2px;">
              <summary style="cursor:pointer; font-size:0.85em; color:var(--muted, #6b7280);">Détail thématiques & actus</summary>
              <div style="padding-top:4px; font-size:0.85em;">
                <div>Pol/Géo: ${themes.politics} | BC/Inf: ${themes.centralBank} | Croiss: ${themes.growth}</div>
                ${topArt ? `<div><a href="${escape(topArt.url)}" target="_blank" rel="noopener noreferrer">${escape(topArt.title)} ↗</a> (${escape(topArt.source)})</div>` : ""}
              </div>
            </details>
          </div>`
        return `
          <tr><th scope="row">${issuerLink(pos.issuerId, pos.name)}<small class="ticker">${escape(pos.issuerId)}</small></th>
          <td><span class="badge ${pos.direction}">${escape(pos.direction.toUpperCase())}</span></td>
          <td>${escape(pos.thesis)}</td>
          <td>${gdeltCell}</td>
          <td class="number">${escape(pos.exposureImpact)}</td></tr>`
      }, 5)
      searchInput.addEventListener("input", updateDecisions)
      dirSelect.addEventListener("change", updateDecisions)
    } else {
      composition.innerHTML = `
        <div class="table-scroll" tabindex="0" role="region" aria-label="${title.textContent}">
          <table class="book-table"><thead><tr><th scope="col">Issuer</th><th scope="col" class="book-classification">Sector</th>
          <th scope="col" class="number">Weight</th><th scope="col" class="number">Benchmark</th><th scope="col" class="number">Active weight</th></tr></thead><tbody></tbody></table>
        </div>
        <div class="pagination"></div>`
      connectTable(composition, () => portfolio.positions, (row) => `
        <tr><th scope="row">${issuerLink(row.issuerId, row.name)}<small class="ticker">${escape(row.issuerId)} · ${escape(countryName(row.country))}</small></th>
          <td class="book-classification">${escape(sectorName(row.sector))}</td><td class="number">${quantity(row.weight, "%")}</td>
          <td class="number">${quantity(row.benchmarkWeight, "%")}</td><td class="number">${delta(row.activeWeight)}</td></tr>`, 5)
    }
  }

  buttons.forEach((button) => button.addEventListener("click", () => drawTable((button.dataset.book as "fund" | "benchmark" | "decisions") || "fund")))
  drawTable("fund")
}
