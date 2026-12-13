import { inject } from "@angular/core";
import { Router } from "@angular/router";
import {
  Activity,
  ChevronDown,
  ChevronRight,
  CalendarDays,
  FlaskConical,
  TrendingUp,
  TrendingDown,
  X,
  ArrowRight,
  Search,
  CheckCircle2,
} from "lucide-angular";

import { ApiService } from "./api.service";
import { Campaign, Alert } from "./models";
export abstract class WorkspaceView {
  api = inject(ApiService);
  router = inject(Router);
  get d() {
    return this.api.data()!;
  }
  get editable() {
    return this.api.auth.role() !== "viewer";
  }
  get admin() {
    return this.api.auth.role() === "admin";
  }
  paths = ["/dashboard", "/campaigns", "/anomalies", "/rules"];
  get page() {
    return this.router.url.split("?")[0].slice(1);
  }
  get tab() {
    return this.paths.indexOf(this.router.url.split("?")[0]);
  }
  go(n: number) {
    this.api.close();
    this.router.navigateByUrl(this.paths[n]);
  }
  open(c: Campaign = this.d.campaigns[0]) {
    if (this.editable) {
      this.api.close();
      this.api.selected.set(c);
    }
  }
  close() {
    if (!this.api.busy()) {
      this.api.close();
      this.api.error.set("");
    }
  }
  icons = {
    Activity,
    ChevronDown,
    CalendarDays,
    FlaskConical,
    ChevronRight,
    TrendingUp,
    TrendingDown,
    X,
    ArrowRight,
    Search,
    CheckCircle2,
  };
  sum = (list: number[]) => list.reduce((a, b) => a + b, 0);
  money = (n: number, dec = 0) =>
    n.toLocaleString(this.d.currency === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency: this.d.currency,
      maximumFractionDigits: dec,
      minimumFractionDigits: dec,
    });
  pct = (n: number) => Math.round(n * 100) + "%";
  time = (s: string) => new Date(s).toLocaleString();
  metric = (key: string, n: number) =>
    key === "CTR" ? n.toFixed(2) + "%" : this.money(n, 2);
  delta = (a: Alert) => this.pct(a.value / a.baseline - 1);
}
