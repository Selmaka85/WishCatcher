import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export interface WishData {
  id: string
  intent: string
  domain: string
  score: number
  business_score: number
  technologies: string[]
  feasibility: string
  source: string
  timestamp: string
  frequency: number
  trigger_analysis?: unknown
  market_analysis?: { market_size?: string; basis?: string }
  monetization?: { model?: string; estimated_price?: string; basis?: string }
  intent_full?: string
  structured?: Record<string, unknown>
  priority_score?: number
  urgency?: string
  timing?: string
  market_readiness?: string
  market_validation?: { is_valid?: boolean; evidence?: { reason?: string } }
  language?: string
  interpretation_mode?: string
  evidence_quote?: string
  precise_context?: { entity_type?: string; entity_name?: string }
  source_url?: string
}

export interface WishResponse {
  wishes: WishData[]
  total: number
  sources_used: string[]
  processing_time: number
  filters_applied?: Record<string, unknown>
  pipeline?: {
    mode?: string
    detail?: string
    model?: string
    dropped_unquoted?: number
    query_expansion?: string[]
  }
}

export interface ProductGap {
  product_name: string
  category: string
  emag_status: string
  emag_price?: number | null
  emag_url?: string | null
  amazon_uk_price?: number | null
  amazon_uk_url?: string | null
  profit_margin?: number | null
  fba_eligible: boolean
  risk_level: string
  image_url?: string | null
}

export interface FBAAnalysis {
  profit_brut: number
  profit_net: number
  roi: number
  break_even_units: number
  risk_level: string
  recommendation: string
}

function explain(error: unknown): never {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { detail?: unknown; message?: unknown } | undefined
    const detail = data?.detail || data?.message
    const text = typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : error.message
    throw new Error(text)
  }
  throw error instanceof Error ? error : new Error('Eroare necunoscută')
}

export const wishesApi = {
  async collect(sources: string[], filters: unknown, limit: number): Promise<WishResponse> {
    try {
      const { data } = await axios.post<WishResponse>(`${API_URL}/api/wishes/collect`, {
        sources,
        filters,
        limit,
      })
      return data
    } catch (error) {
      explain(error)
    }
  },
}

export const businessPlansApi = {
  async generate(wishId: string, includeFinancials = true) {
    try {
      const { data } = await axios.post(`${API_URL}/api/business-plans/generate`, {
        wish_id: wishId,
        include_financials: includeFinancials,
        include_market_analysis: true,
      })
      return data
    } catch (error) {
      explain(error)
    }
  },
}

export const mvpApi = {
  async generate(wishId: string, businessPlanId?: string) {
    try {
      const { data } = await axios.post(`${API_URL}/api/mvp/generate`, {
        wish_id: wishId,
        business_plan_id: businessPlanId ?? null,
      })
      return data
    } catch (error) {
      explain(error)
    }
  },
}

export const productGapsApi = {
  async search(category: string, maxPrice?: number, searchVolume = false) {
    try {
      const { data } = await axios.post(`${API_URL}/api/product-gaps/search`, {
        category,
        max_price: maxPrice,
        search_volume: searchVolume,
      })
      return data as { gaps: ProductGap[]; total_found: number }
    } catch (error) {
      explain(error)
    }
  },
  async calculateFBA(
    amazonPrice: number,
    importCosts: number,
    fbaCosts: number,
    sellingPrice: number,
    quantity: number,
  ) {
    try {
      const { data } = await axios.post<FBAAnalysis>(`${API_URL}/api/product-gaps/calculate-fba`, {
        amazon_price: amazonPrice,
        import_costs: importCosts,
        fba_costs: fbaCosts,
        selling_price: sellingPrice,
        quantity,
      })
      return data
    } catch (error) {
      explain(error)
    }
  },
}
