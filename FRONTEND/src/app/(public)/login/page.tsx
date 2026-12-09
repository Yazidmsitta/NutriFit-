"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { Mail, Lock, Eye, EyeOff, Sparkles, ArrowRight, AlertCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/toast";
import { Skeleton } from "@/components/ui/skeleton";

const loginSchema = z.object({
  email: z
    .string()
    .min(1, "L'adresse e-mail est requise")
    .email("Veuillez saisir une adresse e-mail valide"),
  password: z
    .string()
    .min(1, "Le mot de passe est requis")
    .min(6, "Le mot de passe doit comporter au moins 6 caractères"),
});

type LoginFormData = z.infer<typeof loginSchema>;

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectPath = searchParams.get("redirect") || "/dashboard";

  const { login } = useAuth();
  const { showToast } = useToast();

  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });


  const onSubmit = async (data: LoginFormData) => {
    setErrorMessage(null);
    try {
      await login(data);
      showToast({
        type: "success",
        title: "Connexion réussie",
        description: "Ravi de vous revoir sur NutriFit !",
      });
      router.push(redirectPath);
      router.refresh();
    } catch (err: any) {
      const msg =
        err.response?.data?.message ||
        err.message ||
        "Identifiants incorrects. Veuillez réessayer.";
      setErrorMessage(msg);
      showToast({
        type: "error",
        title: "Échec de connexion",
        description: msg,
      });
    }
  };


  // Compte de démonstration : remplit le formulaire puis connecte directement (1 clic)
  const handleDemoLogin = (email: string, pass: string) => {
    setValue("email", email, { shouldValidate: true });
    setValue("password", pass, { shouldValidate: true });
    void handleSubmit(onSubmit)();
  };

  return (
    <Card className="w-full max-w-md shadow-xl border-border/80">
      <CardHeader className="space-y-3 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl brand-gradient text-white shadow-md">
          <Sparkles className="h-6 w-6" />
        </div>
        <div>
          <CardTitle className="text-2xl font-bold tracking-tight">Bienvenue</CardTitle>
          <CardDescription className="text-sm mt-1">
            Connectez-vous à votre espace personnel NutriFit
          </CardDescription>
        </div>
      </CardHeader>

      <CardContent>
        {errorMessage && (
          <div
            className="mb-6 flex items-center gap-2.5 rounded-xl border border-destructive/30 bg-destructive/10 p-3.5 text-xs text-destructive"
            role="alert"
            data-testid="login-error-alert"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          {/* Email Field */}
          <div className="space-y-1.5">
            <label
              htmlFor="email"
              className="text-xs font-semibold text-foreground flex items-center justify-between"
            >
              <span>Adresse e-mail</span>
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground pointer-events-none" />
              <Input
                id="email"
                type="email"
                placeholder="nom@exemple.fr"
                autoComplete="email"
                className="pl-9"
                data-testid="login-email-input"
                {...register("email")}
                aria-invalid={!!errors.email}
              />
            </div>
            {errors.email && (
              <p className="text-xs text-destructive mt-1" data-testid="login-email-error">
                {errors.email.message}
              </p>
            )}
          </div>

          {/* Password Field */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="password" className="text-xs font-semibold text-foreground">
                Mot de passe
              </label>
              <Link
                href="/forgot-password"
                className="text-xs text-primary hover:underline font-medium"
              >
                Mot de passe oublié ?
              </Link>
            </div>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground pointer-events-none" />
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                placeholder="••••••••"
                autoComplete="current-password"
                className="pl-9 pr-10"
                data-testid="login-password-input"
                {...register("password")}
                aria-invalid={!!errors.password}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-2.5 text-muted-foreground hover:text-foreground transition-colors"
                aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password && (
              <p className="text-xs text-destructive mt-1" data-testid="login-password-error">
                {errors.password.message}
              </p>
            )}
          </div>

          {/* Submit Button */}
          <Button
            type="submit"
            variant="gradient"
            className="w-full mt-2 gap-2"
            isLoading={isSubmitting}
            data-testid="login-submit-button"
          >
            <span>Se connecter</span>
            <ArrowRight className="h-4 w-4" />
          </Button>
        </form>

        {/* Demo Accounts Quick Fill */}
        <div className="mt-5 rounded-xl border border-dashed border-border p-3.5 bg-muted/40 space-y-2">
          <p className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider text-center">
            Comptes de démonstration (1-clic)
          </p>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={() => handleDemoLogin("user@smartnutrifit.fr", "password123")}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-left transition-colors disabled:opacity-60 disabled:cursor-wait"
            >
              <p className="text-xs font-bold text-foreground">Athlète (USER)</p>
              <p className="text-[10px] text-muted-foreground truncate">user@smartnutrifit.fr</p>
            </button>
            <button
              type="button"
              disabled={isSubmitting}
              onClick={() => handleDemoLogin("coach@smartnutrifit.fr", "coach123")}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-left transition-colors disabled:opacity-60 disabled:cursor-wait"
            >
              <p className="text-xs font-bold text-foreground">Coach (COACH)</p>
              <p className="text-[10px] text-muted-foreground truncate">coach@smartnutrifit.fr</p>
            </button>
            <button
              type="button"
              disabled={isSubmitting}
              onClick={() => handleDemoLogin("owner@smartnutrifit.fr", "owner123")}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-left transition-colors disabled:opacity-60 disabled:cursor-wait"
            >
              <p className="text-xs font-bold text-foreground">Gérant (GYM_OWNER)</p>
              <p className="text-[10px] text-muted-foreground truncate">owner@smartnutrifit.fr</p>
            </button>
            <button
              type="button"
              disabled={isSubmitting}
              onClick={() => handleDemoLogin("admin@smartnutrifit.fr", "admin123")}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-left transition-colors disabled:opacity-60 disabled:cursor-wait"
            >
              <p className="text-xs font-bold text-foreground">Admin (ADMIN)</p>
              <p className="text-[10px] text-muted-foreground truncate">admin@smartnutrifit.fr</p>
            </button>
          </div>
        </div>

        <div className="mt-6 text-center text-xs text-muted-foreground">
          Pas encore de compte ?{" "}
          <Link
            href="/register"
            className="font-semibold text-primary hover:underline"
            data-testid="login-register-link"
          >
            Créer un compte
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}

export default function LoginPage() {
  return (
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center p-4 sm:p-6">
      <Suspense
        fallback={
          <Card className="w-full max-w-md p-8 space-y-4">
            <Skeleton className="h-12 w-12 rounded-2xl mx-auto" />
            <Skeleton className="h-6 w-48 mx-auto" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </Card>
        }
      >
        <LoginForm />
      </Suspense>
    </div>
  );
}
