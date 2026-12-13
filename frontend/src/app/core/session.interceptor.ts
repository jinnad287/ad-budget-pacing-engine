import { inject } from "@angular/core";
import { HttpInterceptorFn } from "@angular/common/http";
import { catchError, throwError } from "rxjs";
import { AuthService } from "./auth.service";

// The browser attaches the HttpOnly cookie. A custom header protects mutations.
export const sessionInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith("/api/")) return next(req);
  const auth = inject(AuthService);
  const identity = auth.user();
  const request = req.clone({ setHeaders: { "X-AdPulse-Request": "1" } });
  return next(request).pipe(
    catchError((error) => {
      if (error.status === 401 && identity && identity === auth.user()) {
        void auth.expire();
      }
      return throwError(() => error);
    }),
  );
};
