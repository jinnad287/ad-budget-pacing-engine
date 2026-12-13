export interface Account {
  id: number;
  name: string;
}
export interface Campaign extends Account {
  channel: string;
  budget: number;
  spend: number;
  daily: number[];
  CPA: number | null;
  CTR: number | null;
  CPC: number | null;
  clicks: number;
  conversions: number;
}
export interface Alert extends Account {
  metric: string;
  value: number;
  baseline: number;
  z: number;
}
export interface Diff {
  name: string;
  created: string;
  id: number;
  action: string;
  actor: string;
  rule_id: number | null;
  version: number | null;
  campaign: number;
  original: number;
  proposed: number;
}
export interface Report extends Omit<Account, "id"> {
  currency: string;
  zone: string;
  plan: number;
  spend: number;
  ratio: number;
  status: string;
  forecast: number;
  allowance: number;
  days: number;
  daily: number[];
  campaigns: Campaign[];
  alerts: Alert[];
  rules: Rule[];
  audit: Diff[];
}

export interface User {
  access_token: string;
  role: "admin" | "editor" | "viewer";
  email: string;
}
export interface Rule {
  metric: string;
  operator: string;
  threshold: number;
  id: number;
  campaign: number;
  percent: number;
  status: string;
  version: number;
}
export interface Stats {
  spend: number;
  clicks: number;
  impressions: number;
  conversions: number;
  revenue: number;
  roas: number | null;
  cpa: number | null;
  cvr: number | null;
  ctr: number | null;
  cpc: number | null;
}
export interface Period extends Stats {
  previous: Stats | null;
}
export interface Breakdown extends Period, Account {
  channel: string;
  budget: number;
  days: (Stats & { day: string })[];
}
export interface Portfolio extends Account {
  currency: string;
  spend: number;
  forecast: number;
  plan: number;
  ratio: number;
  alerts: number;
  status: string;
}
export interface Insights {
  start: string;
  end: string;
  previousStart: string | null;
  previousEnd: string;
  summary: Period;
  campaigns: Breakdown[];
  allocations: { name: string; before: number; after: number; gain: number }[];
  alerts: (Alert & {
    advice: string;
    factors: {
      metric: string;
      current: number;
      prior: number;
      delta: number | null;
    }[];
  })[];
  recommendations: { title: string; detail: string }[];
  tests: {
    start: string;
    end: string;
    predicted: number;
    actual: number;
    error: number;
    naive: number;
  }[];
  settings: { value: number; floor: number };
  jobs: {
    id: number;
    kind: string;
    started: string;
    detail: string;
    status: string;
  }[];
  schedules: { kind: string; minutes: number; due: string }[];
  members: UserMember[];
  seen: string[];
  ads: boolean;
  sheets: boolean;
}
export interface UserMember {
  id: number;
  email: string;
  role: string;
}
