export type Issuer = {
  id: string
  name: string
  isin: string | null
  sector: string | null
  country: string | null
  currency: string | null
  close: string | null
  closeDate: string | null
  return1m: string | null
  return1y: string | null
  vsBenchmark: string | null
  vsBenchmarkSince: string | null
  marketCap: string | null
  evToEbitda: string | null
  netDebtToEbitda: string | null
  revenueGrowth: string | null
  operatingMargin: string | null
  benchmarkWeight: string | null
  fundWeight: string | null
  news: { title: string; date: string | null; publisher: string | null; url: string | null } | null
}

export type Constituent = {
  issuerId: string | null
  name: string
  weight: string
  currency: string | null
  sector: string | null
  country: string | null
  reason: string | null
}

export type Position = {
  issuerId: string
  name: string
  sector: string | null
  country: string | null
  weight: string
  benchmarkWeight: string
  activeWeight: number
}

export type ETFPosition = {
  ticker: string
  country: string
  weight: number
  benchmarkWeight: number
  activeWeight: number
  return1m: number
  return1y: number
}

export type Exposure = {
  key: string | null
  fundWeight: number
  benchmarkWeight: number
  activeWeight: number
}

export type PerformanceAttribution = {
  countries: Record<string, {
    country: string
    averageActiveWeight: number
    cumulativeReturn: number
    totalAllocationEffect: number
  }>
  sumEffects: number
  sumMonthlyExcess: number
  nMonths: number
}

export type RiskContributionItem = {
  ticker: string
  country: string
  weight: number
  riskContribution: number
  riskShare: number
}

export type RiskContributionData = {
  fundVolatility: number
  riskContributions: RiskContributionItem[]
}

export type StrategyData = {
  cumulativePerformance: number
  annualizedPerformance: number
  portfolio: {
    simulated: boolean
    totalWeight: number
    etfHoldings: ETFPosition[]
    riskContribution?: RiskContributionData
    exposures?: {
      long: number
      short: number
      net: number
      gross: number
    }
  }
  performanceAttribution: PerformanceAttribution
}

export type WorkshopSnapshot = {
  fund: {
    name: string
    cumulativePerformance: number
    annualizedPerformance: number
  }
  strategies: {
    max_sharpe_lo: StrategyData
    max_sharpe_ls: StrategyData
    equal_weight: StrategyData
  }
  defaultStrategy: string
  portfolio: {
    simulated: boolean
    totalWeight: number
    positions: Position[]
    etfHoldings: ETFPosition[]
    exposures: { sectors: Exposure[]; countries: Exposure[] }
  }
  marketAsOf: string | null
  benchmark: {
    name: string
    asOf: string
    totalWeight: number
    matched: number
    constituents: Constituent[]
    cumulativePerformance: number
    annualizedPerformance: number
  }
  performanceAttribution: PerformanceAttribution
  news?: {
    available: boolean
    updated: string | null
    model: string | null
    note: string | null
    countries: Array<{
      country: string
      count: number
      positive_count: number
      negative_count: number
      balance: number
      label: string
      sentiment: number
      previous_balance: number | null
      trend_delta: number | null
      trend: string | null
      articles: Array<{
        title: string
        date: string | null
        source: string | null
        url: string | null
        sentiment?: number
        label?: string
      }>
    }>
  }
  issuers: Issuer[]
}
