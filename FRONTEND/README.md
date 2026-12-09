# NutriFit — Frontend

Application web de NutriFit, en Next.js 14 (App Router) et TypeScript.

> Pour lancer **tout le projet** (site + coach virtuel + détection de repas), utilisez `npm run dev`
> **à la racine du dépôt** : voir le [README principal](../README.md). Ce document décrit le site seul.

## Comment le site communique

```text
                       ┌──────────────────────────────┐
                       │  Site Next.js  (port 3000)   │
                       └──┬─────────────┬──────────┬──┘
                          │             │          │
             images webcam│    photos   │          │ comptes, salles, profil
                          ▼             ▼          ▼
            ┌──────────────────┐ ┌──────────────┐ ┌───────────────────────┐
            │ FitMotion  :8000 │ │ Repas  :8001 │ │ Backend Spring  :8080 │
            │ coach virtuel    │ │ détection    │ │ (en cours, optionnel) │
            └──────────────────┘ └──────────────┘ └───────────────────────┘
```

- Le navigateur appelle **directement** les deux services d'IA (FastAPI), sans passer par le backend.
- Tant que le backend n'est pas lancé, le site fonctionne en **mode démo** : connexion avec les comptes de
  démonstration, journal et historique des séances gardés dans le navigateur (`localStorage`).

| Page | Rôle | Service utilisé |
|---|---|---|
| `/` | Accueil | — |
| `/login`, `/register`, `/onboarding` | Compte | Backend (ou démo) |
| `/dashboard` | Tableau de bord | Backend (ou démo) |
| `/coach` | Coach virtuel : exercice détecté automatiquement, répétitions, posture ; choix manuel en secours | FitMotion |
| `/coach/history` | Historique des séances | navigateur |
| `/nutrition/analyze` | Analyse de repas : photo → aliments → grammes → calories (Ciqual), corrections, calcul manuel, marqueur ArUco | Détection de repas |
| `/journal` | Journal alimentaire | Backend (ou navigateur) |
| `/gyms`, `/gyms/[id]` | Salles de sport et carte | Backend (ou démo) |
| `/profile`, `/admin` | Profil, administration | Backend (ou démo) |

## Technologies

- **Next.js 14** (App Router, sortie `standalone`), **TypeScript**
- **Tailwind CSS** + composants de type shadcn/ui, icônes **Lucide**
- **TanStack Query** (données serveur), **Axios** (backend, avec jeton JWT), `fetch` (services d'IA)
- **React Hook Form** + **Zod** (formulaires), **Recharts** (graphiques), **React-Leaflet** (carte OpenStreetMap)
- **next-themes** (clair / sombre), **next-pwa**

## Charte graphique « Énergie »

| Élément | Valeur |
|---|---|
| Encre (texte, fonds sombres) | `#0E1116` — classes `ink-*` |
| Citron (accent) | `#C6F432` — classes `lime-*` |
| Fond | `#F4F5F7` |
| Titres | Space Grotesk (`font-display`) |
| Texte | Inter |

Les variables du thème sont dans `src/app/globals.css` et les couleurs dans `tailwind.config.js`.

## Organisation du code

```text
src/
├── app/
│   ├── page.tsx                 # Accueil
│   ├── (public)/                # Connexion, inscription
│   ├── (app)/                   # Pages connectées (barre latérale)
│   │   ├── coach/               # Coach virtuel + historique
│   │   ├── nutrition/analyze/   # Analyse de repas
│   │   ├── dashboard/  journal/  gyms/  profile/  onboarding/
│   ├── (admin)/                 # Administration
│   └── globals.css              # Thème
├── components/
│   ├── ui/                      # Composants de base (Button, Card, StatCard…)
│   ├── layout/                  # Navbar, Footer
│   └── features/                # Composants métier (gyms, dashboard, admin)
├── services/
│   ├── fitmotion.ts             # Client du coach virtuel (FitMotion)
│   ├── meal-detection.ts        # Client de la détection de repas
│   ├── coach-history.ts         # Historique des séances (navigateur)
│   ├── nutrition.ts             # Repas du journal (backend ou navigateur)
│   └── index.ts, gyms.ts, dashboard.ts
├── lib/                         # Client Axios, session, utilitaires
├── hooks/                       # useAuth
├── types/                       # Types partagés
└── middleware.ts                # Protection des pages connectées
```

## Configuration

Copiez `.env.example` en `.env.local` si vous devez changer une adresse :

```env
NEXT_PUBLIC_API_URL=http://localhost:8080/api        # backend Spring Boot
NEXT_PUBLIC_FITMOTION_URL=http://localhost:8000      # coach virtuel
NEXT_PUBLIC_MEAL_API_URL=http://localhost:8001       # détection de repas
NEXT_PUBLIC_APP_ENV=development
```

Les variables `NEXT_PUBLIC_*` sont intégrées au code au moment du build : après un changement, relancez le
serveur de développement ou refaites le build.

## Commandes (dans ce dossier)

```powershell
npm run dev       # le site seul (sans les IA) — équivalent de « npm run dev:site » à la racine
npm run build     # build de production
npm run start     # sert le build de production
npm run lint      # vérification ESLint
npm run format    # mise en forme Prettier
```

Ne lancez pas `npm run build` pendant que `npm run dev` tourne : les deux écrivent dans le dossier `.next`.

## Docker

Le `Dockerfile` construit une image `standalone` légère. Les adresses des services se passent **au build** :

```powershell
docker build -t nutrifit-web `
  --build-arg NEXT_PUBLIC_API_URL=http://localhost:8080/api `
  --build-arg NEXT_PUBLIC_FITMOTION_URL=http://localhost:8000 `
  --build-arg NEXT_PUBLIC_MEAL_API_URL=http://localhost:8001 .
docker run -p 3000:3000 nutrifit-web
```
