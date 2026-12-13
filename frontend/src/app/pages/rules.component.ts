import { Component, DestroyRef, inject, input, signal } from "@angular/core";
import { ActivatedRoute } from "@angular/router";
import { LucideAngularModule } from "lucide-angular";
import { WorkspaceView } from "../core/workspace-view";
import { Diff, Rule } from "../core/models";

@Component({
  selector: "app-rules",
  imports: [LucideAngularModule],
  templateUrl: "./rules.component.html",
})
export class RulesComponent extends WorkspaceView {
  modal = input(false);
  percent = 10;
  conditionMetric = "Always";
  operator = ">";
  threshold = 50;
  private route = inject(ActivatedRoute);
  private destroy = inject(DestroyRef);
  private entries = signal<Diff[]>([]);
  private sequence = 0;
  loading = signal(false);
  pageError = signal("");

  constructor() {
    super();
    const page = this.route.snapshot.url[0]?.path;
    if (page === "approvals" || page === "executions") {
      this.refresh();
      const timer = setInterval(() => {
        if (!this.api.busy() && !this.loading()) this.refresh();
      }, 15000);
      this.destroy.onDestroy(() => clearInterval(timer));
    }
  }

  get events() {
    return this.page === "audit" ? this.d.audit : this.entries();
  }

  async refresh() {
    const request = ++this.sequence;
    this.loading.set(true);
    try {
      const rows = await this.api.request<Diff[]>("GET", this.api.base + "/" + this.route.snapshot.url[0].path);
      if (request !== this.sequence || this.destroy.destroyed) return;
      this.entries.set(rows);
      this.pageError.set("");
      const selected = this.diff();
      if (selected && !rows.some(row => row.id === selected.id)) {
        this.diff.set(undefined);
        this.notice.set("This preview is no longer available. Run a new preview to continue.");
      }
    } catch {
      this.pageError.set("Could not refresh this list. Retry to get the latest results.");
    } finally {
      if (request === this.sequence) this.loading.set(false);
    }
  }

  diff = signal<Diff | undefined>(undefined);
  existing = signal<Rule | undefined>(undefined);
  notice = signal("");
  get current() {
    return this.api.selected()!;
  }
  campaign(id: number) {
    return this.d.campaigns.find((c) => c.id === id)!;
  }
  async simulate(rule?: Rule) {
    this.notice.set("");
    const target =
      rule ??
      this.existing() ??
      (await this.api.save(this.current.id, this.percent, {
        metric: this.conditionMetric,
        operator: this.operator,
        threshold: this.threshold,
      }));
    if (!target) return;
    if (this.modal()) this.existing.set(target);
    const result = await this.api.simulate(target);
    if (!result) return;
    if (this.modal()) this.diff.set(result);
    else this.notice.set("Preview #" + result.id + " saved. Budget unchanged.");
  }
  async approve(entry: Diff) {
    const result = await this.api.approve(entry);
    if (result) {
      this.notice.set("Applied preview #" + entry.id + " to the demo budget.");
      this.diff.set(undefined);
    }
    await this.refresh();
  }

  async sync() {
    this.notice.set("");
    if (await this.api.action("POST", "/sync"))
      this.notice.set(
        "The account metrics are up to date. Run a new preview before applying a change.",
      );
  }
}
