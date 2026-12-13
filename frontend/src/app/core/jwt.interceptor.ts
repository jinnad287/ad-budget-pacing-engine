import { inject } from "@angular/core";
import { HttpInterceptorFn } from "@angular/common/http";
import { catchError, throwError } from "rxjs";
import { AuthService } from "./auth.service";
export const jwtInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const token = auth.user()?.access_token;
  if (!token || !req.url.startsWith("/api/") || req.url === "/api/login")
    return next(req);
  return next(
    req.clone({ setHeaders: { Authorization: "Bearer " + token } }),
  ).pipe(
    catchError((err) => {
      if (err.status === 401 && token === auth.user()?.access_token)
        auth.logout();
      return throwError(() => err);
    }),
  );
};
