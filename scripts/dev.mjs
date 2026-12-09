/**
 * Environnement de développement NutriFit.
 *
 *   npm run dev          -> site + coach virtuel + détection de repas
 *   npm run dev:site     -> le site seul (sans les IA)
 *   npm run dev:coach    -> le coach virtuel seul
 *   npm run dev:repas    -> la détection de repas seule
 *
 * Tout s'affiche dans un seul terminal, chaque ligne préfixée par son service.
 * Ctrl+C arrête l'ensemble.
 */
import { existsSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import concurrently from "concurrently";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const SITE_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000";

/** Vrai si le port est déjà utilisé (ex. une ancienne session restée ouverte) */
function portBusy(port) {
  return new Promise((resolve) => {
    const server = createServer()
      .once("error", () => resolve(true))
      .once("listening", () => server.close(() => resolve(false)))
      .listen(port, "127.0.0.1");
  });
}

/** Chemin de l'interpréteur Python d'un environnement virtuel (.venv) */
function venvPython(folder) {
  return process.platform === "win32"
    ? join(folder, ".venv", "Scripts", "python.exe")
    : join(folder, ".venv", "bin", "python");
}

const SERVICES = {
  site: {
    name: "site",
    prefixColor: "green",
    cwd: join(ROOT, "FRONTEND"),
    command: "npm run dev",
    url: "http://localhost:3000",
    port: 3000,
    // Cache de compilation repart de zéro à chaque lancement : un cache abîmé
    // (pages sans JavaScript, erreurs 500) ne survit jamais à un redémarrage.
    clean: join(ROOT, "FRONTEND", ".next"),
    check: () => (existsSync(join(ROOT, "FRONTEND", "node_modules")) ? null : "dépendances absentes : lancez « npm install » à la racine"),
  },
  coach: {
    name: "coach",
    prefixColor: "magenta",
    cwd: join(ROOT, "FitMotion"),
    python: venvPython(join(ROOT, "FitMotion")),
    args: "-m uvicorn inference.main:app --host 127.0.0.1 --port 8000",
    url: "http://localhost:8000",
    port: 8000,
    env: {
      AI_ALLOW_ANONYMOUS: "1", // pas de Firebase en local
      AI_CORS_ORIGINS: SITE_ORIGINS,
      AI_PENN_SHADOW: "1",
      AI_PENN_ENABLE_PULLUP: "1",
      // Masque les messages techniques de TensorFlow / MediaPipe (les erreurs restent affichées)
      TF_CPP_MIN_LOG_LEVEL: "2",
      TF_ENABLE_ONEDNN_OPTS: "0",
      GLOG_minloglevel: "2",
      PYTHONWARNINGS: "ignore::FutureWarning",
    },
  },
  repas: {
    name: "repas",
    prefixColor: "cyan",
    cwd: join(ROOT, "DETECTION_REPAS", "SmartNutriFit_FoodSeg"),
    python: venvPython(join(ROOT, "DETECTION_REPAS", "SmartNutriFit_FoodSeg")),
    args: "-m uvicorn smartnutrifit.api:app --host 127.0.0.1 --port 8001",
    url: "http://localhost:8001",
    port: 8001,
    env: {
      SMARTNUTRIFIT_DEVICE: process.env.SMARTNUTRIFIT_DEVICE || "cpu",
      NUTRIFIT_CORS_ORIGINS: SITE_ORIGINS,
      PYTHONIOENCODING: "utf-8",
    },
  },
};

const requested = process.argv.slice(2);
const selected = requested.length ? requested : Object.keys(SERVICES);

const commands = [];
const skipped = [];
for (const key of selected) {
  const service = SERVICES[key];
  if (!service) {
    console.error(`Service inconnu : « ${key} ». Choix possibles : ${Object.keys(SERVICES).join(", ")}`);
    process.exit(1);
  }
  const problem = (await portBusy(service.port))
    ? `le port ${service.port} est déjà utilisé (un ancien lancement tourne encore ?)`
    : service.check
      ? service.check()
      : existsSync(service.python)
        ? null
        : "environnement Python absent (voir la section « Première installation » du README)";
  if (problem) {
    skipped.push(`${service.name} : ${problem}`);
    continue;
  }
  if (service.clean) rmSync(service.clean, { recursive: true, force: true });
  commands.push({
    name: service.name,
    prefixColor: service.prefixColor,
    cwd: service.cwd,
    command: service.command ?? `"${service.python}" ${service.args}`,
    env: { ...process.env, PYTHONUNBUFFERED: "1", ...(service.env ?? {}) },
  });
}

console.log("\n  NutriFit · environnement de développement\n");
for (const key of selected) {
  const s = SERVICES[key];
  const off = skipped.find((line) => line.startsWith(s.name + " "));
  console.log(`  ${s.name.padEnd(6)} ${off ? "non lancé" : s.url}`);
}
for (const line of skipped) console.warn(`\n  Attention · ${line}`);
if (!commands.length) {
  console.error("\n  Aucun service lancé.\n");
  process.exit(1);
}
console.log("\n  Ctrl+C pour tout arrêter.\n");

const { result } = concurrently(commands, {
  prefix: "[{name}]",
  killOthersOn: [], // une IA qui s'arrête ne coupe pas le reste
  restartTries: 0,
});

result.then(
  () => process.exit(0),
  () => process.exit(0) // arrêt par Ctrl+C : sortie propre, sans pile d'erreur npm
);
