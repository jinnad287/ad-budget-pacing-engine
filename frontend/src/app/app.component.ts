import { Component } from "@angular/core";
import { RouterOutlet, RouterLink, RouterLinkActive } from "@angular/router";
import { LucideAngularModule, Menu, Bell, LogOut } from "lucide-angular";
import { RulesComponent } from "./pages/rules.component";
import { WorkspaceView } from "./core/workspace-view";
import { areas } from "./navigation";
@Component({
  selector: "app-root",
  imports: [RouterOutlet],
  template: "<router-outlet/>",
})
export class AppComponent {}
@Component({
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    LucideAngularModule,
    RulesComponent,
  ],
  templateUrl: "./app.component.html",
})
export class WorkspaceComponent extends WorkspaceView {
  areas = areas;
  Menu = Menu;
  Bell = Bell;
  LogOut = LogOut;
  menu = false;
  drawer = false;
  get area() {
    return (
      areas.find((g) => g.links.some((l) => l[0] === this.page)) || areas[0]
    );
  }
  constructor() {
    super();
    this.api.load();
  }
  logout() {
    this.api.reset();
    this.api.auth.logout();
  }
}
