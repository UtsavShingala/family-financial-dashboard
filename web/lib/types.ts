// Shapes returned by the FastAPI read endpoints (src/financial_dashboard/read/*.py).

export type Tier =
  | "EXTREME"
  | "VERY_HIGH"
  | "HIGH"
  | "MEDIUM"
  | "LOW"
  | "UNKNOWN"
  | "NOT_MATERIAL";

export interface Moved {
  reaction_day: string;
  last_day: string;
  sessions: number;
  stock_pct: number;
  market_pct: number | null;
  vs_market_pct: number | null;
}

export interface Precedent {
  n: number;
  median_ret_5d: number | null;
  median_vs_market_5d: number | null;
  gave_back: number;
}

export interface FilingEvent {
  id: number;
  /** The plain news sentence, and BSE's own words when they add something. */
  news: { line: string; detail: string | null };
  event_type: string;
  category: string | null;
  subcategory: string | null;
  symbol: string | null;
  name: string;
  group: string | null;
  is_sme: boolean | null;
  is_illiquid: boolean | null;
  mcap_cr: number | null;
  filed_at: string;
  filed_on: string;
  in_market_hours: boolean;
  headline: string;
  pdf_url: string | null;
  revision_of: number | null;
  summary: string | null;
  counterparty: string | null;
  rating_action: string | null;
  method: string | null;
  model: string | null;
  evidence_verified: boolean | null;
  llm_pending: boolean;
  order: {
    value_cr: number | null;
    amount: number | null;
    unit: string | null;
    currency: string | null;
    evidence: string | null;
    source: string | null;
  } | null;
  score: { order_to_mcap: number | null; tier: Tier; alertable: boolean; materiality: number };
  moved: Moved | null;
  moved_reason: "no_price_data" | "awaiting_session" | null;
  precedent: Precedent | null;
}

export interface EventsResponse {
  day?: string;
  from?: string;
  to?: string;
  count: number;
  events: FilingEvent[];
}

export interface Bar {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  vwap: number | null;
  volume: number | null;
  deliv_pct: number | null;
}

export interface StockPage {
  instrument: {
    isin: string;
    symbol: string | null;
    nse_symbol: string | null;
    bse_symbol: string | null;
    bse_scrip_cd: string | null;
    name: string;
    industry: string | null;
    group: string | null;
    status: string | null;
    is_sme: boolean;
    is_illiquid: boolean;
    mcap_cr: number | null;
    mcap_as_of: string | null;
    cap_bucket: string | null;
    plain_line: string;
  };
  figures: Figures | null;
  ownership: { as_of: string; promoter_pct: number | null; public_pct: number | null }[];
  price: {
    date: string;
    close: number | null;
    chg_1d_pct: number | null;
    chg_1w_pct: number | null;
    chg_1m_pct: number | null;
    range_high: number | null;
    range_low: number | null;
    range_sessions: number;
    deliv_pct: number | null;
    deliv_pct_avg20: number | null;
    close_vs_vwap_pct: number | null;
  } | null;
  volatility?: Volatility | null;
  expected_move?: ExpectedMove | null;
  results_days?: ResultsDays | null;
  bars: Bar[];
  filings: FilingEvent[];
  other_filings: {
    filed_at: string;
    category: string | null;
    subcategory: string | null;
    headline: string;
    pdf_url: string | null;
  }[];
  board_meetings: {
    meeting_date: string;
    purpose: string | null;
    description: string | null;
    days_away: number;
  }[];
  corporate_actions: {
    ex_date: string;
    record_date: string | null;
    subject: string;
    upcoming: boolean;
  }[];
  deals: {
    date: string;
    deal_type: string;
    client_name: string;
    buy_sell: string;
    qty: number;
    price: number;
    value_cr: number;
  }[];
  news: { title: string; url: string; source: string; published_at: string }[];
}

export interface ResultsResponse {
  from: string;
  to: string;
  meetings: {
    meeting_date: string;
    days_away: number;
    symbol: string;
    name: string;
    mcap_cr: number | null;
    is_sme: boolean | null;
    purpose: string | null;
    description: string | null;
    is_results: boolean;
    last_results?: { filed_on: string; ret_1d: number | null; mkt_1d: number | null; ret_5d: number | null; mkt_5d: number | null } | null;
    expected_move?: { move_pct: number; event_move_pct: number | null; iv_pct: number; expiry: string } | null;
  }[];
  corporate_actions: {
    ex_date: string;
    days_away: number;
    symbol: string;
    name: string;
    mcap_cr: number | null;
    subject: string;
  }[];
}

export interface HomeResponse {
  today: string;
  holds_anything: boolean;
  portfolio: {
    totals: PortfolioResponse["totals"];
    attention: { isin: string; symbol: string | null; name: string; action: SuggestedAction }[];
  } | null;
  my_news: FilingEvent[];
  coming_up: {
    meetings: ResultsResponse["meetings"];
    corporate_actions: ResultsResponse["corporate_actions"];
  };
  market_top: FilingEvent[];
  news_top: NewsStory[];
  mood: MarketMood | null;
}

export interface SearchResult {
  symbol: string | null;
  name: string;
  isin: string;
  group: string | null;
  is_sme: boolean;
  mcap_cr: number | null;
  has_prices: boolean;
}

export interface Lot {
  id: number;
  owner: string | null;
  qty: number;
  buy_price: number;
  buy_date: string | null;
  note: string | null;
  split?: SplitSince | null;
}

export interface SplitSince {
  factor: number;
  confirmed: boolean;
  through: string;
  new_qty: number;
  new_price: number;
  events: { date: string; factor: number; confirmed: boolean; what: string }[];
}

export interface Position {
  isin: string;
  symbol: string | null;
  name: string;
  group: string | null;
  is_sme: boolean | null;
  is_illiquid: boolean | null;
  cap_bucket: string | null;
  industry: string | null;
  qty: number;
  avg_price: number | null;
  invested: number;
  close: number | null;
  price_date: string | null;
  value: number | null;
  pnl: number | null;
  pnl_pct: number | null;
  day_change: number | null;
  day_change_pct: number | null;
  weight_pct: number | null;
  lots: Lot[];
  sales: SaleRow[];
  realised_pnl: number | null;
  dividends: number | null;
  health: Observation[];
  action: SuggestedAction;
  figures: Figures | null;
  ownership: Ownership | null;
}

export interface Ownership {
  as_of: string;
  promoter_pct: number | null;
  public_pct: number | null;
  promoter_prev_pct: number | null;
  prev_as_of: string | null;
}

export interface Figures {
  as_of: string;
  basis: string | null;
  source?: "NSE" | "BSE";
  eps: number | null;
  pe: number | null;
  pb: number | null;
  roe: number | null;
    roe_as_of?: string | null;
  opm: number | null;
  npm: number | null;
  mcap_cr: number | null;
  industry_pe: number | null;
  industry_n: number;
}

export interface SuggestedAction {
  code: "watch_results" | "trim" | "review" | "hard_to_exit" | "hold";
  label: string;
  why: string;
  reasons: string[];
  also: string | null;
}

export interface Observation {
  code: string;
  tone: "caution" | "good" | "info";
  text: string;
}

export interface PortfolioResponse {
  owner: string | null;
  owners: string[];
  totals: {
    positions: number;
    invested: number;
    value: number;
    pnl: number;
    pnl_pct: number | null;
    day_change: number;
    day_change_pct: number | null;
    unpriced_positions: number;
    unpriced_invested: number;
    realised_pnl: number;
    dividends: number;
    dividends_assumed: number; // the part resting on purchases with no buy date
    undated_purchases: number;
    xirr_pct: number | null;
    xirr_missing: string | null;
    sales_count: number;
  };
  positions: Position[];
  closed: ClosedPosition[];
  dividends: { isin: string; symbol: string | null; ex_date: string; per_share: number; qty: number; amount: number }[];
  dividends_since: string;
}

export interface SaleRow {
  id: number;
  owner: string | null;
  qty: number;
  price: number;
  sold_on: string;
  note: string | null;
}

export interface ClosedPosition {
  isin: string;
  symbol: string | null;
  name: string;
  lots: Lot[];
  sales: SaleRow[];
  realised_pnl: number | null;
  dividends: number | null;
}

export interface PerformanceResponse {
  owner: string | null;
  from?: string;
  to?: string;
  sessions: number;
  history: { date: string; value: number; invested: number }[];
  periods: {
    key: "1w" | "1m" | "3m" | "6m" | "1y" | "3y" | "5y";
    pct: number | null;
    benchmark_pct: number | null;
    lots_covered: number;
    lots_total: number;
  }[];
  benchmark: {
    name: string;
    invested: number;
    stocks_value: number;
    benchmark_value: number;
    stocks_pct: number | null;
    benchmark_pct: number | null;
    ahead_by: number | null;
    lots_covered: number;
    lots_skipped: number;
  } | null;
}

export interface StatusFinding {
  check: string;
  status: "ok" | "warn" | "fail";
  title: string;
  detail: string;
}

export interface StatusResponse {
  status: "ok" | "warn" | "fail";
  ok: number;
  warn: number;
  fail: number;
  checked_at: string;
  findings: StatusFinding[];
  jobs: {
    job: string;
    ok: boolean | null;
    rows: number | null;
    started_at: string | null;
    finished_at: string | null;
    message: string | null;
  }[];
}

export interface NewsStory {
  title: string;
  url: string;
  source: string;
  summary: string;
  published_at: string;
  topic: string;
  official: boolean;
  outlets: number;
  also: { source: string; url: string; title: string }[];
  symbol: string | null;
  yours: boolean;
  sectors: string[];
  whole_market: boolean;
  held_in_sectors: string[];
  signals: { id: string; direction: "up" | "down"; name: string; possible: boolean }[];
}

export interface SignalGroup {
  label: string;
  symbols: string[];
  sector: string | null;
  held: string[];
}

export interface NewsSignal {
  id: string;
  direction: "up" | "down";
  name: string;
  why: string;
  helps: SignalGroup[];
  hurts: SignalGroup[];
  whole_market: "helps" | "hurts" | null;
  held_helped: string[];
  held_hurt: string[];
  headlines: number;
  mixed: boolean;
  possible: boolean;
  story: { title: string; url: string; source: string; published_at: string; outlets: number };
}

export interface NewsResponse {
  hours: number;
  topic: string | null;
  sector: string | null;
  topics: string[];
  counts: Record<string, number>;
  sectors: { id: string; label: string; count: number }[];
  signals: NewsSignal[];
  top: NewsStory[];
  latest: NewsStory[];
  sources: { name: string; topic: string | null; official: boolean }[];
}

export interface Mover {
  symbol: string;
  isin: string | null;
  name: string;
  industry: string | null;
  pct: number;
  close: number | null;
  turnover_cr: number;
  deliv_pct: number | null;
  sessions: number;
  held: boolean;
  news: FilingEvent | null;
}

export interface MoversResponse {
  window: string;
  label: string;
  windows: { key: string; label: string; days: number; available: boolean }[];
  from: string;
  to: string;
  sessions: number;
  universe: number;
  set_aside: number;
  min_turnover_cr: number;
  news_days: number;
  gainers: Mover[];
  losers: Mover[];
  sectors: { industry: string; median_pct: number; count: number; up: number }[];
}

export interface FlowsResponse {
  as_of: string | null;
  sessions: number;
  latest: Record<string, { buy_cr: number | null; sell_cr: number | null; net_cr: number | null }>;
  net_5d: Record<string, number | null>;
  net_20d: Record<string, number | null>;
  days: { date: string; FII: number | null; DII: number | null }[];
}

export interface Drawdown {
  worst_pct: number;
  peak: string;
  trough: string;
  recovered: string | null;
  sessions_to_recover: number | null;
  sessions_since_trough: number;
  current_pct: number;
  high: string;
}

export interface MarketMood {
  label: "calm" | "normal" | "stormy";
  swing_pct: number;
  percentile: number;
  below_high_pct: number;
  sessions: number;
  as_of?: string;
  benchmark?: string;
}

export interface ShutOut {
  left_out: { symbol: string; sessions: number; value: number | null }[];
  unpriced: { symbol: string }[];
  filled: string[];
}

export interface RiskHolding {
  isin: string;
  symbol: string;
  name: string;
  value: number;
  weight_pct: number;
  risk_share_pct: number;
  vol_pct: number | null;
  beta: number | null;
  beta_r2: number | null;
  beta_weeks: number;
  beta_hidden: string | null;
  from: string;
  sessions: number;
  filled: boolean;
  volatility?: Volatility | null;
  drawdown: Drawdown | null;
  moves_with: string[];
}

export interface RiskResponse extends Partial<ShutOut> {
  owner: string | null;
  owners: string[];
  empty: boolean;
  benchmark?: string;
  from?: string;
  to?: string;
  sessions?: number;
  portfolio?: {
    value: number;
    holdings: number;
    vol_pct: number | null;
    bench_vol_pct: number | null;
    beta: number | null;
    beta_r2: number | null;
    beta_weeks: number;
    drawdown: Drawdown | null;
    bench_drawdown: Drawdown | null;
    underwater: { date: string; portfolio: number; bench: number }[];
  };
  together?: {
    bets: number;
    bets_bad_days: number;
    bad_days: number;
    money_spread: number;
    avg_corr: number;
    ceiling: number | null;
    groups: { symbols: string[]; money_pct: number; risk_pct: number; avg_corr: number }[];
    group_min_corr: number;
  };
  holdings?: RiskHolding[];
  mood?: MarketMood | null;
}

export interface OutlookSummary {
  value_now: number;
  end: { p05: number; p10: number; p25: number; p50: number; p75: number; p90: number; p95: number };
  worst5_avg: number | null;
  fall_median_pct: number;
  fall_bad_pct: number;
  down_years: number;
}

export interface StressReplay {
  name: string;
  kind: "named" | "worst";
  from: string;
  to: string;
  sessions: number;
  mine: { end_change: number; end_pct: number; worst_change: number; worst_pct: number; worst_at: string };
  fund: { end_change: number; end_pct: number; worst_change: number; worst_pct: number; worst_at: string };
}

export interface FanPoint {
  step: number;
  p05: number;
  p25: number;
  p50: number;
  p75: number;
  p95: number;
  bench_p50: number;
  bench_p05: number;
}

export interface OutlookResponse extends Partial<ShutOut> {
  owner: string | null;
  owners: string[];
  empty: boolean;
  benchmark?: string;
  window_from?: string;
  window_to?: string;
  window_sessions?: number;
  horizon_sessions?: number;
  paths?: number;
  mean_block?: number;
  mine?: OutlookSummary;
  fund?: OutlookSummary;
  fan?: FanPoint[];
  stress?: StressReplay[];
  stress_pending?: string[];
  checks?: {
    p05_block_1: number;
    p05_block_10: number;
    p05_block_40: number;
    with_drift_p05: number;
    with_drift_p50: number;
    with_drift_p95: number;
  };
}

export interface BrokerChoice {
  key: string;
  label: string;
  remembered: boolean;
}

export type ImportField = "isin" | "symbol" | "name" | "qty" | "price" | "buy_date";

export interface ImportRowPreview {
  line: number;
  given: string | null;
  given_name: string | null;
  qty: number | null;
  buy_price: number | null;
  buy_date: string | null;
  isin: string | null;
  symbol: string | null;
  name: string | null;
  matched_by: string | null;
  status: "ok" | "unmatched" | "bad" | "skip";
  problem: string | null;
}

export interface ImportPreview {
  broker: string;
  headers: string[];
  header_line: number;
  mapping: Record<ImportField, string | null>;
  mapping_source: "yours" | "remembered" | "guessed";
  rows: ImportRowPreview[];
  counts: { ok: number; unmatched: number; bad: number; skip: number };
  truncated: boolean;
}

export interface WeekMover {
  isin: string;
  symbol: string | null;
  name: string;
  pct: number;
  from: string;
  to: string;
  filings: { line: string | null; url: string | null }[];
}

export interface WeeklyBrief {
  from: string;
  to: string;
  portfolio: { value: number; week_pct: number | null; bench_week_pct: number | null; benchmark: string | null; holdings: number };
  best: WeekMover[];
  worst: WeekMover[];
  filings: FilingEvent[];
  filings_total: number;
  dividends: PortfolioResponse["dividends"];
  dividends_total: number;
  ahead: { meetings: ResultsResponse["meetings"]; corporate_actions: ResultsResponse["corporate_actions"] };
  market: { flows_5d: Record<string, number | null>; flows_as_of: string | null; mood: MarketMood | null; stories: NewsStory[] };
}

export interface RuleScore {
  rule: string;
  label: string;
  tone: "caution" | "good";
  window: number;
  outcome: "trailed" | "fell" | "beat";
  period: "all" | "2020-23" | "2024-26";
  n_flags: number;
  n_months: number;
  hits: number;
  hit_rate: number | null;
  base_rate: number | null;
  lift: number | null;
  low: number | null;
  high: number | null;
  shuffle_p95: number | null;
  beats_random: boolean | null;
  median_excess: number | null;
  enough: boolean;
}

export interface RuleSummary {
  label: string;
  tone: "caution" | "good";
  outcome: "trailed" | "beat";
  window: number;
  verdict: string;
  main: RuleScore;
  early: RuleScore | null;
  late: RuleScore | null;
  fell: RuleScore | null;
}

export interface RuleRecords {
  ran_at?: string;
  code_version?: string | null;
  params: { from: string; to: string; months: number; universe: number; cases: number; trail_points: number; fall_pct: number; split: string; benchmark: string; symbols: number } | null;
  summary: Record<string, RuleSummary>;
  rows: RuleScore[];
}

export interface Volatility {
  now_pct: number;
  long_run_pct: number;
  today_move_pct: number;
  today_sigma: number;
  words: string;
  half_life_days: number | null;
  alpha: number;
  beta: number;
  sessions: number;
}

export interface ExpectedMove {
  as_of: string;
  expiry: string;
  results_date: string | null;
  days: number;
  spot: number;
  strike: number;
  straddle: number;
  iv_pct: number;
  move_pct: number;
  move_rs: number;
  event_move_pct: number | null;
}

/** One past results day: the move on the reaction day against the Nifty fund. */
export interface Reaction {
  announced: string;
  day: string;
  stock_pct: number;
  market_pct: number;
  excess_pct: number;
  normal_pct: number | null;
  z: number | null; // the excess move in this stock's normal days
  before_pct: number | null;
  after_pct: number | null;
}

export interface ReactionSummary {
  n: number;
  up: number;
  typical_pct: number;
  low_pct: number | null;
  high_pct: number | null;
  times_normal: number | null;
  before_pct: number | null;
  after_pct: number | null;
  normal_now_pct: number | null;
  range: { low_pct: number; high_pct: number; scaled: boolean } | null;
}

export interface ResultsDays {
  summary: ReactionSummary | null;
  reactions: Reaction[];
}

export interface AheadResult {
  kind: "results";
  date: string;
  days_away: number;
  estimated: { quarter_end: string; date: string; earliest: string; latest: string; years: number } | null;
  symbol: string;
  name: string;
  industry: string | null;
  held: boolean;
  value_rs: number | null;
  at_stake_rs: number | null;
  range_rs: [number, number] | null;
  summary: ReactionSummary | null;
  recent: Reaction[];
  expected_move: { move_pct: number; event_move_pct: number | null; expiry: string } | null;
  peers: { symbol: string; name: string; filed_on: string; excess_pct: number }[];
}

export interface AheadAction {
  kind: "dividend" | "bonus" | "split" | "rights" | "buyback" | "other";
  date: string;
  days_away: number;
  last_day_to_buy: string;
  symbol: string;
  name: string;
  subject: string;
  held: boolean;
  amount: number | null;
  yield_pct: number | null;
  you_receive_rs: number | null;
  history: {
    n: number;
    median_yield_pct: number;
    median_kept_pct: number;
    past: { ex_date: string; amount: number; yield_pct: number; excess_pct: number; kept_pct: number }[];
  } | null;
}

export interface AheadResponse {
  from: string;
  to: string;
  mine: boolean;
  results: AheadResult[];
  actions: AheadAction[];
  method: { window: string; range: string; min_events: number };
}

export interface EventTypeRate {
  event_type: string;
  n: number;
  typical_pct: number;
  median_pct: number;
  up_share: number;
  low_pct: number;
  high_pct: number;
  after_5d_pct: number | null;
}

export interface EventTypesResponse {
  since: string;
  min_mcap_cr: number;
  types: EventTypeRate[];
}

/** One sector of the portfolio: its share, and your part's move next to the sector's. */
export interface SectorRow {
  sector: string;
  value: number;
  weight_pct: number | null;
  count: number;
  symbols: string[];
  yours_pct?: number | null;
  sector_pct?: number | null; // the sector's middle stock
  sector_count?: number;
  sector_up?: number;
}

export interface SectorsResponse {
  window: string;
  label: string;
  windows: { key: string; label: string; days: number; available: boolean }[];
  from: string | null;
  to: string | null;
  sectors: SectorRow[];
  holdings: number;
  to_check: { symbol: string; sector: string; like: string }[];
}

/** Gold next to the holdings, on the same past days. */
export interface GoldResponse {
  empty: boolean;
  name: string;
  from: string;
  to: string;
  corr_mine: number;
  corr_market: number;
  gold_vol_pct: number;
  bad_days: { days: number; mine_pct: number; other_pct: number; other_up: number };
  episodes: { name: string; from: string; to: string; mine: number; market: number; gold: number }[];
  mixes: { part: number; vol_pct: number; worst_pct: number }[];
}

/** One method of the Forecast lab. `gain` and `p` compare it with the yardstick's daily loss. */
export interface ForecastRow {
  model: string;
  label: string;
  verdict: string;
  gain?: number;
  p?: number;
  better_in?: number;
  each: Record<string, { gain: number; p: number; miss?: number; rmse?: number; mae?: number; hit?: number | null }>;
}

export interface ForecastLab {
  ran_at: string;
  code_version: string | null;
  params: {
    symbols: { symbol: string; name: string }[];
    from: string;
    to: string;
    days: number;
    fits: number;
    refit_every: number;
    lookback: number;
    hidden: number;
    seeds: number;
    alpha: number;
    notes?: string[];
  };
  volatility: ForecastRow[];
  price: ForecastRow[];
  days_up: Record<string, number>;
}
