import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const token = body.token || body.accessToken;
    const user = body.user;

    if (!token) {
      return NextResponse.json(
        { error: "Token manquant" },
        { status: 400 }
      );
    }

    const response = NextResponse.json({ success: true, user });

    // Stockage dans un cookie HttpOnly sécurisé pour le middleware et les requêtes serveur
    response.cookies.set({
      name: "snf_token",
      value: token,
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 60 * 60 * 24 * 7, // 7 jours
    });

    // Stockage du rôle pour le middleware de protection sans devoir décoder le JWT côté Edge si non signé symétriquement
    if (user?.role) {
      response.cookies.set({
        name: "snf_role",
        value: user.role,
        httpOnly: true,
        secure: process.env.NODE_ENV === "production",
        sameSite: "lax",
        path: "/",
        maxAge: 60 * 60 * 24 * 7,
      });
    }

    return response;
  } catch (error) {
    return NextResponse.json(
      { error: "Erreur lors de la configuration de session" },
      { status: 500 }
    );
  }
}

