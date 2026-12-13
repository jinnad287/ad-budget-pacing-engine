import { Component } from "@angular/core";

import {
  LucideAngularModule,
  Wallet,
  ChartNoAxesCombined,
  Gauge,
  Target,
  Search,
  ShoppingBag,
  Monitor,
  Video,
} from "lucide-angular";

import { WorkspaceView } from "../core/workspace-view";

import { AnomaliesComponent } from "./anomalies.component";
@Component({
  imports: [LucideAngularModule, AnomaliesComponent],
  templateUrl: "./dashboard.component.html",
})
export class DashboardComponent extends WorkspaceView {
  filter = "";
  hover = 0;
  channels: Record<string, typeof Search> = {
    Search,
    Shopping: ShoppingBag,
    Display: Monitor,
    Video,
  };
  get campaigns() {
    return this.d.campaigns
      .filter((c) =>
        (c.name + " " + c.channel)
          .toLowerCase()
          .includes(this.filter.toLowerCase()),
      )
      .sort((a, b) => b.spend - a.spend);
  }
  get cards() {
    const d = this.d,
      n = d.daily.length,
      avg = d.plan / d.days;
    const cumulative = d.daily.map((_, i) => this.sum(d.daily.slice(0, i + 1)));
    const ratios = cumulative.map((v, i) => v / (i + 1) / avg);
    const projections = cumulative.map(
      (v, i) =>
        v +
        (this.sum(d.daily.slice(Math.max(0, i - 6), i + 1)) /
          Math.min(i + 1, 7)) *
          (d.days - i - 1),
    );
    return [
      {
        title: "Spend to date",
        icon: Wallet,
        v: this.money(d.spend),
        note:
          this.pct(d.spend / d.plan) + " of " + this.money(d.plan) + " plan",
        series: d.daily,
        color: "violet",
      },
      {
        title: "Budget pacing",
        icon: Gauge,
        v: this.pct(d.ratio),
        note: d.status,
        series: ratios,
        color: d.status === "On pace" ? "green" : "orange",
      },
      {
        title: "Projected spend",
        icon: ChartNoAxesCombined,
        v: this.money(d.forecast),
        note:
          this.money(Math.abs(d.forecast - d.plan)) +
          (d.forecast > d.plan ? " over plan" : " under plan"),
        series: projections,
        color: d.forecast > d.plan ? "red" : "green",
      },
      {
        title: "Daily allowance",
        icon: Target,
        v: this.money(d.allowance),
        note: d.days - n + " days remaining",
        series: cumulative.map((v, i) => (d.plan - v) / (d.days - i - 1)),
        color: "green",
      },
    ];
  }
  spark(a: number[]) {
    const min = Math.min(...a),
      range = Math.max(...a) - min || 1;
    return a
      .map(
        (v, i) =>
          (i * 92) / (a.length - 1) + "," + (33 - (30 * (v - min)) / range),
      )
      .join(" ");
  }
  get max() {
    return Math.ceil(Math.max(this.d.forecast, this.d.plan) / 4000) * 4000;
  }
  tick(v: number) {
    return this.d.currency === "INR"
      ? "₹" + v / 100000 + "L"
      : this.money(v / 1000) + "k";
  }
  x = (i: number) => (i / this.d.days) * 660;
  y = (v: number) => 190 - (v / this.max) * 186;
  total(i: number) {
    let n = this.d.daily.length;
    return i <= n
      ? this.sum(this.d.daily.slice(0, i))
      : this.d.spend +
          ((i - n) * (this.d.forecast - this.d.spend)) / (this.d.days - n);
  }
  get line() {
    return (
      "M0 190 " +
      this.d.daily
        .map((_, i) => "L" + this.x(i + 1) + " " + this.y(this.total(i + 1)))
        .join(" ")
    );
  }
  move(e: MouseEvent) {
    const rect = (e.currentTarget as Element).getBoundingClientRect();
    this.hover = Math.max(
      1,
      Math.min(30, Math.round(((e.clientX - rect.left) / rect.width) * 30)),
    );
  }
}
