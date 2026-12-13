import { Component, DestroyRef, inject, signal } from "@angular/core";
import { ActivatedRoute, RouterLink } from "@angular/router";
import { DecimalPipe } from "@angular/common";
import { WorkspaceView } from "../core/workspace-view";
import { Insights, Portfolio, Stats } from "../core/models";

interface LiveCampaign {
  name: string;
  currency: string;
  spend: number;
  clicks: number;
  conversions: number;
  value: number;
}
@Component({
  imports: [RouterLink, DecimalPipe],
  templateUrl: "./tools.component.html",
})
export class ToolsComponent extends WorkspaceView {
  route = inject(ActivatedRoute);
  destroy = inject(DestroyRef);
  key = this.route.snapshot.url[0].path;
  title = this.route.snapshot.title!.split(" · ")[0];
  period = [
    "campaigns",
    "details",
    "anomalies",
    "diagnosis",
    "recommendations",
    "optimizer",
    "playground",
    "backtest",
    "reports",
    "sheets",
  ].includes(this.key);
  start = this.period ? this.api.period.start : "2026-04-01";
  end = this.period ? this.api.period.end : "2026-04-15";
  id = Number(this.route.snapshot.queryParams["id"]);
  limit = 10;
  search = "";
  scenario = [0, 0, 0];
  sliders = ["Spend", "Cost per click", "Conversion rate"];
  pending = signal(false);
  message = signal("");
  failure = signal("");
  info = signal<Insights | undefined>(undefined);
  accounts = signal<Portfolio[]>([]);
  report = signal("");
  google = signal<LiveCampaign[] | undefined>(undefined);
  kind = this.key === "monitor" ? "sync" : "report";
  choices = [
    [1, "Every minute (demo)"],
    [60, "Hourly"],
    [1440, "Daily"],
    [10080, "Weekly"],
    [0, "Off"],
  ];
  constructor() {
    super();
    this.refresh();
    if (["monitor", "scheduled"].includes(this.key)) {
      const timer = setInterval(() => {
        if (!this.pending()) this.refresh();
      }, 20000);
      this.destroy.onDestroy(() => clearInterval(timer));
    }
  }
  get query() {
    return "?start=" + this.start + "&end=" + this.end + "&limit=" + this.limit;
  }
  get a() {
    return this.info()!;
  }
  get c() {
    return (
      this.a.campaigns.find((x) => x.id === this.id) ?? this.a.campaigns[0]
    );
  }
  get summary() {
    return this.key === "details" ? this.c : this.a.summary;
  }
  get schedule() {
    return this.a.schedules.find((s) => s.kind === this.kind);
  }
  get jobs() {
    return this.a.jobs.filter((j) => j.kind === this.kind);
  }
  get notices() {
    return [
      ...this.a.alerts.map((a) => ({
        key: this.a.end + "-" + a.id + a.metric,
        title: a.name + " · " + a.metric,
        detail: a.advice,
      })),
      ...this.a.jobs
        .filter((j) => j.status === "failed")
        .map((j) => ({
          key: "job" + j.id,
          title: j.kind + " failed",
          detail: j.detail,
        })),
    ];
  }
  get totalGain() {
    return this.sum(this.a.allocations.map((x) => x.gain));
  }
  get totalBudget() {
    return this.sum(this.a.allocations.map((x) => x.before));
  }
  get alerts() {
    return this.sum(this.accounts().map((x) => x.alerts));
  }
  get over() {
    return this.accounts().filter((x) => x.forecast > x.plan).length;
  }
  amount(value: number, currency: string) {
    return value.toLocaleString(currency === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    });
  }
  async perform(work: () => Promise<void>) {
    if (this.pending()) return;
    this.pending.set(true);
    this.failure.set("");
    try {
      await work();
    } catch (e: any) {
      this.failure.set(
        typeof e.error?.detail === "string"
          ? e.error.detail
          : "Request failed. Check dates, values and access.",
      );
    } finally {
      this.pending.set(false);
    }
  }
  async read() {
    const data = await this.api.request<Insights>(
      "GET",
      this.api.base + "/insights" + this.query,
    );
    if (this.destroy.destroyed) return;
    this.info.set(data);
    if (this.period) this.api.period = { start: this.start, end: this.end };
  }
  refresh() {
    return this.perform(async () => {
      if (this.key === "portfolio")
        this.accounts.set(
          await this.api.request<Portfolio[]>("GET", "/api/portfolio"),
        );
      else await this.read();
    });
  }
  dates(from: string, to: string, limit = this.limit) {
    if (!from || !to || from > to || from < "2026-01-16" || to > "2026-04-15") {
      this.failure.set("Select a valid range from Jan 16 to Apr 15, 2026.");
      return;
    }
    this.start = from;
    this.end = to;
    this.limit = limit;
    this.report.set("");
    this.message.set("");
    this.refresh();
  }
  change(id: number) {
    this.api.load(id);
    this.router.navigateByUrl("/dashboard");
  }
  metrics: [keyof Stats, string][] = [
    ["spend", "Spend"],
    ["revenue", "Est. revenue"],
    ["roas", "Est. ROAS"],
    ["conversions", "Conversions"],
    ["cvr", "Conversion rate"],
    ["cpa", "CPA"],
    ["cpc", "CPC"],
    ["ctr", "CTR"],
  ];
  format(k: keyof Stats, n: number | null) {
    if (n === null) return "—";
    return ["spend", "revenue", "cpa", "cpc"].includes(k)
      ? this.money(n, 2)
      : n.toFixed(2) +
          (["ctr", "cvr"].includes(k) ? "%" : k === "roas" ? "×" : "");
  }
  errorAvg(k: "error" | "naive") {
    return this.sum(this.a.tests.map((x) => x[k])) / this.a.tests.length;
  }
  graph(values: number[], both: number[]) {
    const lo = Math.min(...both),
      span = Math.max(...both) - lo || 1;
    return values
      .map((v, i) =>
        [(i * 800) / (values.length - 1), 138 - (126 * (v - lo)) / span].join(
          ",",
        ),
      )
      .join(" ");
  }
  curve(key: "actual" | "predicted") {
    return this.graph(
      this.a.tests.map((r) => r[key]),
      this.a.tests.flatMap((r) => [r.actual, r.predicted]),
    );
  }
  get forecast() {
    const s = this.a.summary;
    const [budget, price, rate] = this.scenario.map((n) => 1 + n / 100);
    const spend = s.spend * budget,
      clicks = spend / ((s.cpc || 1) * price),
      conversions = clicks * Math.min(1, ((s.cvr || 0) * rate) / 100);
    return {
      spend,
      clicks,
      conversions,
      revenue: conversions * this.a.settings.value,
    };
  }
  update(path: string, body?: object, method = "PUT") {
    const url = path.startsWith("/users/")
      ? "/api" + path
      : this.api.base + path;
    this.perform(async () => {
      await this.api.request(method, url, body);
      if (this.destroy.destroyed) return;
      if (path === "/settings") {
        this.api.load(this.api.account());
        return;
      }
      this.message.set("Saved successfully.");
      await this.read();
    });
  }
  generate(id?: number) {
    this.perform(async () => {
      const r = await this.api.request<{ document: string }>(
        id ? "GET" : "POST",
        this.api.base + "/reports" + (id ? "/" + id : this.query),
      );
      this.report.set(r.document);
      await this.read();
    });
  }
  download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([this.report()], { type: "text/plain;charset=utf-8" }),
    );
    a.download = this.d.name + "-review.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  }
  connect(key: HTMLInputElement, verifyOnly = false) {
    const ads = this.key === "google-ads";
    this.perform(async () => {
      this.google.set(undefined);
      this.message.set("");
      const headers = { "X-Operator-Key": key.value };
      key.value = "";
      const endpoint = this.api.base + "/google/" + (ads ? "ads" : "sheets");
      if (verifyOnly) {
        const result = await this.api.request<{message:string}>(
          "POST", endpoint + "/verify", {}, headers,
        );
        this.message.set(result.message);
        return;
      }
      const r = await this.api.request<{ rows: LiveCampaign[] | number }>(
        "POST",
        endpoint + this.query,
        {},
        headers,
      );
      if (typeof r.rows === "number")
        this.message.set(r.rows + " rows appended.");
      else this.google.set(r.rows);
    });
  }
}
