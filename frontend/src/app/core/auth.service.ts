import { Injectable, signal, computed, inject } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { firstValueFrom } from "rxjs";
import { Router } from "@angular/router";
import { User } from "./models";

@Injectable({ providedIn: "root" })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  user = signal<User | null>(null);
  role = computed(() => this.user()?.role);
  demo = signal(false);

  constructor() {
    sessionStorage.removeItem("adpulse");
  }

  loadConfig() {
    this.http.get<{ demo: boolean }>("/api/config").subscribe({
      next: (config) => this.demo.set(config.demo),
      error: () => this.demo.set(false),
    });
  }

  async restore() {
    if (this.user()) return true;
    this.loadConfig();
    try {
      this.user.set(await firstValueFrom(this.http.get<User>("/api/session")));
      return true;
    } catch {
      return false;
    }
  }

  async login(email: string, password: string) {
    const user = await firstValueFrom(
      this.http.post<User>("/api/session", { email, password }),
    );
    this.user.set(user);
  }

  expire() {
    this.user.set(null);
    return this.router.navigateByUrl("/login");
  }

  async logout() {
    await firstValueFrom(this.http.delete("/api/session"));
    await this.expire();
  }
}
