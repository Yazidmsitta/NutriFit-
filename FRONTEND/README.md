# Smart NutriFit — Web Frontend

Frontend Next.js 14+ (App Router) avec TypeScript pour la plateforme **Smart NutriFit**.

Le frontend communique avec :
- **Backend Spring Boot** : Gestion utilisateurs, authentification JWT, gestion des salles de sport, abonnements, journalisation.
- **Microservices IA FastAPI** : Détection et analyse de repas par vision par ordinateur, modèles MediaPipe / Pose Estimation.
- **Nginx Reverse Gateway** : Routage unifié vers Spring Boot (`/api/...`) et FastAPI (`/api/ai/...`).

---

## 🛠️ Stack Technique

- **Framework** : [Next.js 14+](https://nextjs.org/) (App Router, mode standalone)
- **Langage & Typage** : [TypeScript](https://www.typescriptlang.org/)
- **Design & Styles** : [Tailwind CSS](https://tailwindcss.com/), [shadcn/ui](https://ui.shadcn.com/), Lucide React, Design Tokens Stitch
- **Gestion d'état serveur** : [TanStack Query v5](https://tanstack.com/query)
- **Client HTTP** : [Axios](https://axios-http.com/) avec intercepteurs typés (injection JWT `Bearer` & redirection automatique sur `401 Unauthorized`)
- **Formulaires & Validation** : [React Hook Form](https://react-hook-form.com/) + [Zod](https://zod.dev/)
- **Cartographie** : [React-Leaflet](https://react-leaflet.js.org/) + [Leaflet](https://leafletjs.com/) (OpenStreetMap)
- **Graphiques & Données** : [Recharts](https://recharts.org/)
- **Vision par Ordinateur IA** : [@mediapipe/tasks-vision](https://developers.google.com/mediapipe/solutions/vision)
- **Thème** : [next-themes](https://github.com/pacocoursey/next-themes) (Mode clair / sombre)
- **PWA** : `next-pwa` avec support `manifest.json`
- **Qualité de code** : ESLint + Prettier avec plugin Tailwind CSS

---

## 📁 Architecture des dossiers

```text
src/
├── app/                        # Next.js 14 App Router (routes & pages)
│   ├── globals.css             # Styles globaux + variables design system Stitch
│   ├── layout.tsx              # Layout racine (Providers, Navbar, Footer)
│   └── page.tsx                # Page d'accueil Smart NutriFit
├── components/
│   ├── ui/                     # Composants réutilisables shadcn/ui (Button, Card, Input...)
│   ├── layout/                 # Éléments globaux (Navbar, Footer, Sidebar)
│   ├── features/               # Modules métier spécifiques
│   │   ├── gyms/               # Salles de sport, carte OSM, fiches détaillées
│   │   ├── nutrition/          # Analyse de repas, journal alimentaire, scanners
│   │   ├── coach/              # Coach virtuel, vision MediaPipe en temps réel
│   │   ├── dashboard/          # Tableaux de bord et métriques santé/sport
│   │   └── admin/              # Espace administration et gestion
│   └── providers.tsx           # React Query + next-themes Provider wrapper
├── lib/
│   ├── api.ts                  # Instance Axios typée avec intercepteurs JWT & 401
│   ├── auth.ts                 # Gestion stockage tokens & helpers session
│   └── utils.ts                # Utilitaires (cn, tailwind-merge)
├── hooks/
│   └── useAuth.ts              # Hook personnalisé d'authentification TanStack Query
├── types/
│   └── index.ts                # Types TypeScript globaux (User, Gym, MealLog, Coach...)
└── services/
    └── index.ts                # Appels API modulaires (authService, gymService, nutritionService...)
```

---

## ⚙️ Configuration (.env)

Copiez le fichier `.env.example` vers `.env.local` :

```bash
cp .env.example .env.local
```

Variables disponibles :

```env
# URL de l'API Gateway Nginx (routage vers Spring Boot)
NEXT_PUBLIC_API_URL=http://localhost:8080/api

# URL des services IA FastAPI
NEXT_PUBLIC_AI_API_URL=http://localhost:8000/api/ai

# Environnement
NEXT_PUBLIC_APP_ENV=development
```

---

## 🚀 Commandes d'exécution

### 1. Développement local

```bash
# Installation des dépendances
npm install --legacy-peer-deps

# Démarrer le serveur de développement
npm run dev
```

L'application sera accessible sur [http://localhost:3000](http://localhost:3000).

### 2. Vérification & Formatage

```bash
# Linter
npm run lint

# Formater le code avec Prettier
npm run format
```

### 3. Build de production

```bash
npm run build
npm run start
```

---

## 🐳 Déploiement avec Docker (Multi-stage Standalone)

Le projet inclut un `Dockerfile` multi-étapes optimisé pour Next.js en mode `standalone` :

### Construire l'image Docker :

```bash
docker build -t smart-nutrifit-web .
```

### Lancer le conteneur :

```bash
docker run -p 3000:3000 -e NEXT_PUBLIC_API_URL=http://localhost:8080/api smart-nutrifit-web
```

