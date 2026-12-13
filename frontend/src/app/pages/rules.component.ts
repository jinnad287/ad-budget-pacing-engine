import { Component, input, signal } from "@angular/core";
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
  get events() {
    return this.d.audit.filter((e) =>
      this.page === "approvals"
        ? this.eligible(e)
        : this.page === "executions"
          ? e.action === "LIVE"
          : true,
    );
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
  }
  eligible(entry: Diff) {
    return (
      entry.action === "DRY_RUN" &&
      this.d.rules.some(
        (r) =>
          r.id === entry.rule_id &&
          r.version === entry.version &&
          r.status === "DRY_RUN",
      ) &&
      this.d.audit.find((a) => a.rule_id === entry.rule_id)?.id === entry.id
    );
  }
  async sync() {
    this.notice.set("");
    if (await this.api.action("POST", "/sync"))
      this.notice.set(
        "The account metrics are up to date. Run a new preview before applying a change.",
      );
  }
}
