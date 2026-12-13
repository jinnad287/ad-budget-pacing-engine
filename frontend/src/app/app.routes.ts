import { inject } from "@angular/core";
import { Router, Routes, CanActivateFn } from "@angular/router";
import { AuthService } from "./core/auth.service";
import { WorkspaceComponent } from "./app.component";
import { LoginComponent } from "./pages/login.component";
import { DashboardComponent } from "./pages/dashboard.component";
import { RulesComponent } from "./pages/rules.component";
import { ToolsComponent } from "./pages/tools.component";
import { areas } from "./navigation";
const signedIn: CanActivateFn = async () => {
  const router = inject(Router);
  return (await inject(AuthService).restore()) || router.parseUrl("/login");
};
export const routes: Routes = [
  { path: "login", component: LoginComponent },
  {
    path: "",
    component: WorkspaceComponent,
    canActivate: [signedIn],
    children: [
      ...areas.flatMap((g) =>
        g.links.map(([path, title]) => ({
          path,
          title: title + " · AdPulse",
          component:
            path === "dashboard"
              ? DashboardComponent
              : ["rules", "approvals", "audit", "executions"].includes(path)
                ? RulesComponent
                : ToolsComponent,
        })),
      ),
      { path: "", pathMatch: "full", redirectTo: "portfolio" },
    ],
  },
  { path: "**", redirectTo: "portfolio" },
];
