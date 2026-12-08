import { NextRequest, NextResponse } from "next/server";

export function middleware(request: NextRequest) {
  const token = request.cookies.get("snf_token")?.value;
  const role = request.cookies.get("snf_role")?.value;
  const { pathname } = request.nextUrl;

  // Routes protégées de l'application (app)
  const isAppRoute =
    pathname.startsWith("/dashboard") ||
    pathname.startsWith("/nutrition") ||
    pathname.startsWith("/coach") ||
    pathname.startsWith("/profile") ||
    pathname.startsWith("/onboarding");

  // Routes d'administration
  const isAdminRoute = pathname.startsWith("/admin");

  // Routes d'authentification publique
  const isAuthRoute = pathname === "/login" || pathname === "/register";

  // 1. Redirection si non authentifié tentant d'accéder à l'application ou l'admin
  if (!token && (isAppRoute || isAdminRoute)) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  // 2. Redirection si authentifié tentant d'accéder à /login ou /register
  if (token && isAuthRoute) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  // 3. Protection stricte du rôle ADMIN
  if (isAdminRoute && role !== "ADMIN") {
    // Si l'utilisateur est connecté mais non-admin, redirection vers le dashboard utilisateur
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/nutrition/:path*",
    "/coach/:path*",
    "/profile/:path*",
    "/onboarding/:path*",
    "/admin/:path*",
    "/login",
    "/register",
  ],
};

