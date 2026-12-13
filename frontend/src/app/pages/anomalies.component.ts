import { Component } from "@angular/core";

import { LucideAngularModule } from "lucide-angular";

import { WorkspaceView } from "../core/workspace-view";
import { Alert } from "../core/models";

@Component({
  selector: "app-anomalies",
  imports: [LucideAngularModule],
  templateUrl: "./anomalies.component.html",
  styles: [":host{display:contents}"],
})
export class AnomaliesComponent extends WorkspaceView {
  get alert() {
    return this.api.alert();
  }
  inspect(a: Alert) {
    this.api.alert.set(a);
  }
  investigate(a: Alert) {
    this.open(this.d.campaigns.find((c) => c.id === a.id));
  }
}
