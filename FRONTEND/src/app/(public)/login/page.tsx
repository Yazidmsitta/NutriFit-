"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { Mail, Lock, Eye, EyeOff, ArrowRight, AlertCircle, UserRound, ShieldCheck } from "lucide-react";
import { AuthShell } from "@/components/layout/auth-shell";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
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

const DEMO_ACCOUNTS = [
  {
    label: "Compte athlète",
    text: "Espace membre complet",
    email: "user@smartnutrifit.fr",
    password: "password123",
    redirect: "/dashboard",
    icon: UserRound,
  },
  {
    label: "Compte administrateur",
    text: "Console d'administration",
    email: "admin@smartnutrifit.fr",
    password: "admin123",
    redirect: "/admin",
    icon: ShieldCheck,
  },
];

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


  const onSubmit = async (data: LoginFormData, target: string = redirectPath) => {
    setErrorMessage(null);
    try {
      await login(data);
      showToast({
        type: "success",
        title: "Connexion réussie",
        description: "Ravi de vous revoir sur NutriFit !",
      });
      router.push(target);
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
  const handleDemoLogin = (email: string, pass: string, target: string) => {
    setValue("email", email, { shouldValidate: true });
    setValue("password", pass, { shouldValidate: true });
    void handleSubmit((data) => onSubmit(data, target))();
  };

  return (
    <AuthShell title="Bon retour parmi nous" subtitle="Connectez-vous pour retrouver votre tableau de bord.">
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

        <form onSubmit={handleSubmit((data) => onSubmit(data))} className="space-y-4" noValidate>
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
                placeholder="Votre mot de passe"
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

        {/* Comptes de démonstration */}
        <div className="mt-6">
          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            <span className="h-px flex-1 bg-border" />
            ou essayez sans compte
            <span className="h-px flex-1 bg-border" />
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {DEMO_ACCOUNTS.map((demo) => (
              <button
                key={demo.email}
                type="button"
                disabled={isSubmitting}
                onClick={() => handleDemoLogin(demo.email, demo.password, demo.redirect)}
                className="group flex items-center gap-3 rounded-2xl border border-border bg-background p-3 text-left transition-colors hover:border-foreground/30 hover:bg-muted disabled:cursor-wait disabled:opacity-60"
              >
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-muted text-foreground group-hover:bg-card">
                  <demo.icon className="h-4 w-4" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-foreground">{demo.label}</span>
                  <span className="block truncate text-xs text-muted-foreground">{demo.text}</span>
                </span>
              </button>
            ))}
          </div>
        </div>

        <div className="mt-8 text-center text-sm text-muted-foreground">
          Pas encore de compte ?{" "}
          <Link
            href="/register"
            className="font-semibold text-primary hover:underline"
            data-testid="login-register-link"
          >
            Créer un compte
          </Link>
        </div>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center">
      <Suspense
        fallback={
          <Card className="mx-auto my-12 w-full max-w-md space-y-4 p-8">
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
