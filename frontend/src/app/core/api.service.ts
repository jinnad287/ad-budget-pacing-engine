import { inject, Injectable, signal } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { firstValueFrom } from "rxjs";
import { Account, Campaign, Alert, Report, Rule, Diff } from "./models";
import { AuthService } from "./auth.service";

@Injectable({ providedIn: "root" })
export class ApiService {
  private http = inject(HttpClient);
  auth = inject(AuthService);
  period = { start: "2026-04-01", end: "2026-04-15" };
  accounts = signal<Account[]>([]);
  account = signal(0);
  data = signal<Report | null>(null);
  busy = signal(false);
  error = signal("");
  selected = signal<Campaign | undefined>(undefined);
  alert = signal<Alert | undefined>(undefined);
  private generation = 0;
  get base() {
    return "/api/accounts/" + this.account();
  }
  reset() {
    this.generation++;
    this.data.set(null);
    this.account.set(0);
    this.accounts.set([]);
    this.close();
    this.busy.set(false);
    this.error.set("");
  }
  close() {
    this.selected.set(undefined);
    this.alert.set(undefined);
  }
  async load(id?: number) {
    const gen = ++this.generation;
    this.close();
    this.error.set("");
    this.data.set(null);
    try {
      if (!id) {
        const list = await firstValueFrom(
          this.http.get<Account[]>("/api/accounts"),
        );
        if (gen !== this.generation) return;
        this.accounts.set(list);
        id = list[0].id;
      }
      this.account.set(id);
      const result = await firstValueFrom(this.http.get<Report>(this.base));
      if (gen === this.generation) this.data.set(result);
    } catch {
      if (gen === this.generation)
        this.error.set("Unable to load advertiser data. Please retry.");
    }
  }
  async action<T>(
    method: string,
    path: string,
    body?: object,
  ): Promise<T | undefined> {
    if (this.busy()) return;
    const gen = this.generation;
    this.error.set("");
    this.busy.set(true);
    try {
      const result = await firstValueFrom(
        this.http.request<T>(method, this.base + path, { body }),
      );
      if (gen !== this.generation) return;
      const report = await firstValueFrom(this.http.get<Report>(this.base));
      if (gen !== this.generation) return;
      this.data.set(report);
      return result;
    } catch (e: any) {
      if (gen === this.generation)
        this.error.set(
          typeof e.error?.detail === "string"
            ? e.error.detail
            : "Request failed. Refresh to check the latest state.",
        );
      return;
    } finally {
      if (gen === this.generation) this.busy.set(false);
    }
  }
  request<T>(
    method: string,
    url: string,
    body?: object,
    headers?: Record<string, string>,
  ) {
    return firstValueFrom(this.http.request<T>(method, url, { body, headers }));
  }
  save(campaign: number, percent: number, condition: object = {}) {
    return this.action<Rule>("POST", "/rules", {
      campaign,
      percent,
      ...condition,
    });
  }
  simulate(rule: Rule) {
    return this.action<Diff>("POST", "/rules/" + rule.id + "/dry-run");
  }
  approve(diff: Diff) {
    return this.action<Diff>("PATCH", "/rules/" + diff.rule_id + "/status", {
      status: "LIVE",
      preview_id: diff.id,
    });
  }
}
