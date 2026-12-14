export type GdeltArticle = {
  title: string
  url: string
  source: string
  date: string
}

export type GdeltSentiment = {
  tone: number
  articlesCount: number
  zScore: number
  intensityRatio: number
  themeScores: {
    politics: number
    centralBank: number
    growth: number
  }
  compositeScore: number
  signal: string
  riskLevel: string
  recentArticles: GdeltArticle[]
}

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
  direction: string
  thesis: string
  exposureImpact: string
  gdelt?: GdeltSentiment
}

export type Exposure = {
  key: string | null
  fundWeight: number
  benchmarkWeight: number
  activeWeight: number
}

export type WorkshopSnapshot = {
  fund: { name: string }
  portfolio: {
    simulated: boolean
    totalWeight: number
    positions: Position[]
    exposures: { sectors: Exposure[]; countries: Exposure[] }
  }
  marketAsOf: string | null
  benchmark: {
    name: string
    asOf: string
    totalWeight: number
    matched: number
    constituents: Constituent[]
  }
  issuers: Issuer[]
}
