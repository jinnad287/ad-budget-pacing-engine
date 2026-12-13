import { Component, inject, signal } from "@angular/core";
import { Router } from "@angular/router";
import { AuthService } from "../core/auth.service";
import { ApiService } from "../core/api.service";
import { Activity, LucideAngularModule } from "lucide-angular";
@Component({
  imports: [LucideAngularModule],
  template: ` <main class="login">
    <section class="box">
      <strong class="logo"
        ><i><lucide-icon [img]="icon" /></i>AdPulse</strong
      >
      <h1>Sign in to AdPulse</h1>
      <p>Review campaign spend and test budget changes.</p>
      <form
        (submit)="$event.preventDefault(); login(email.value, password.value)"
      >
        <label
          >Email<input
            type="email"
            required
            #email
            placeholder="you@example.com"
            autocomplete="username"
        /></label>
        <label
          >Password<input
            type="password"
            required
            #password
            autocomplete="current-password"
        /></label>
        <button class="primary" [disabled]="busy()">Sign in</button>
      </form>
      @if (error()) {
        <p role="alert">{{ error() }}</p>
      }
      @if (auth.demo()) {
        <h3>Explore the demo</h3>
        @for (role of roles; track role[0]) {
          <button
            class="pick"
            [disabled]="busy()"
            (click)="login(role[1] + '@agency-demo.io', role[0] + 'Pass123!')"
          >
            <strong>{{ role[0] }}</strong><small>{{ role[2] }}</small>
          </button>
        }
        <p>Demo accounts use synthetic campaign data.</p>
      }
    </section>
  </main>`,
})
export class LoginComponent {
  icon = Activity;
  auth = inject(AuthService);
  private api = inject(ApiService);
  private router = inject(Router);
  busy = signal(false);
  error = signal("");
  roles = [
    ["Admin", "admin", "Sync data and approve changes"],
    ["Editor", "manager", "Build rules and run previews"],
    ["Viewer", "analyst", "Inspect reports and audit history"],
  ];
  constructor() {
    this.auth.loadConfig();
  }

  async login(email: string, password: string) {
    this.busy.set(true);
    try {
      this.api.reset();
      await this.auth.login(email, password);
      await this.router.navigateByUrl("/portfolio");
    } catch (err: any) {
      this.error.set(
        err.status === 429
          ? "Too many attempts. Retry in " +
              (err.headers.get("Retry-After") || 60) +
              " seconds."
          : "Sign-in failed. Check your credentials and API connection.",
      );
    } finally {
      this.busy.set(false);
    }
  }
}
