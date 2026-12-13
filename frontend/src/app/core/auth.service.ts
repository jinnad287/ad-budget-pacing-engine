import { Injectable, signal, computed, inject } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { firstValueFrom } from "rxjs";
import { Router } from "@angular/router";
import { User } from "./models";
@Injectable({ providedIn: "root" })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  user = signal<User | null>(
    JSON.parse(sessionStorage.getItem("adpulse") || "null"),
  );
  role = computed(() => this.user()?.role);
  async login(email: string, password: string) {
    const result = await firstValueFrom(
      this.http.post<User>("/api/login", { email, password }),
    );
    sessionStorage.setItem("adpulse", JSON.stringify(result));
    this.user.set(result);
  }
  logout() {
    sessionStorage.removeItem("adpulse");
    this.user.set(null);
    this.router.navigateByUrl("/login");
  }
}
