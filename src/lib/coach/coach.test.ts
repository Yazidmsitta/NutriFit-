import { describe, it, expect, beforeEach } from "vitest";
import {
  calculateAngle,
  ExerciseStateMachine,
  DEFAULT_EXERCISES,
  Landmark,
  POSE_LANDMARKS,
} from "./index";

// ── Helper: crée 33 landmarks par défaut ──
function createDefaultLandmarks(): Landmark[] {
  return Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.5 }));
}

// ── Helper: position debout avec bonne posture pour squat ──
// Shoulder well above hip, hip above knee, knee above ankle — nearly vertical
function createStandingLandmarks(): Landmark[] {
  const lm = createDefaultLandmarks();
  lm[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.5, y: 0.2 };
  lm[POSE_LANDMARKS.LEFT_HIP] = { x: 0.5, y: 0.45 };
  lm[POSE_LANDMARKS.LEFT_KNEE] = { x: 0.5, y: 0.65 };
  lm[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.5, y: 0.85 };
  return lm;
}

// ── Helper: position basse squat (bonne posture) ──
// Hip same height as knee (deep squat) → kneeAngle = 90° (≤95 downAngle)
// Shoulder above and behind → hipAngle = 74° (≥55, so no DOS_PENCHE)
function createSquatDownLandmarks(): Landmark[] {
  const lm = createDefaultLandmarks();
  lm[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.4, y: 0.3 };
  lm[POSE_LANDMARKS.LEFT_HIP] = { x: 0.3, y: 0.65 };
  lm[POSE_LANDMARKS.LEFT_KNEE] = { x: 0.5, y: 0.65 };
  lm[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.5, y: 0.85 };
  return lm;
}

describe("lib/coach - calculateAngle", () => {
  it("calcule un angle droit parfait de 90°", () => {
    const a: Landmark = { x: 0, y: 1 };
    const b: Landmark = { x: 0, y: 0 };
    const c: Landmark = { x: 1, y: 0 };
    expect(calculateAngle(a, b, c)).toBe(90);
  });

  it("calcule un angle plat de 180° pour 3 points alignés (sens opposé)", () => {
    const a: Landmark = { x: -1, y: 0 };
    const b: Landmark = { x: 0, y: 0 };
    const c: Landmark = { x: 1, y: 0 };
    expect(calculateAngle(a, b, c)).toBe(180);
  });

  it("calcule un angle aigu de 45°", () => {
    const a: Landmark = { x: 1, y: 1 };
    const b: Landmark = { x: 0, y: 0 };
    const c: Landmark = { x: 1, y: 0 };
    expect(calculateAngle(a, b, c)).toBe(45);
  });

  it("retourne 180° pour des points colinéaires verticaux (sens opposé)", () => {
    const a: Landmark = { x: 0, y: 2 };
    const b: Landmark = { x: 0, y: 1 };
    const c: Landmark = { x: 0, y: 0 };
    expect(calculateAngle(a, b, c)).toBe(180);
  });
});

describe("lib/coach - ExerciseStateMachine (Squats)", () => {
  let sm: ExerciseStateMachine;

  beforeEach(() => {
    sm = new ExerciseStateMachine(DEFAULT_EXERCISES.squat);
  });

  it("gère l'absence de personne ou de landmarks insuffisants", () => {
    const evalResult = sm.processFrame(null);
    expect(evalResult.isPersonVisible).toBe(false);
    expect(evalResult.feedbackType).toBe("warning");
    expect(evalResult.feedbackMessage).toContain("non visible");
  });

  it("incrémente une répétition valide après descente (DOWN) et remontée (UP)", () => {
    const standing = createStandingLandmarks();
    const down = createSquatDownLandmarks();

    // Frame 1 : position debout → stage reste UP
    const eval1 = sm.processFrame(standing);
    expect(eval1.currentStage).toBe("UP");

    // Frame 2 : position basse → transition vers DOWN
    const eval2 = sm.processFrame(down);
    expect(eval2.currentStage).toBe("DOWN");

    // Frame 3 : remontée complète → totalReps=1, validReps=1
    const eval3 = sm.processFrame(standing);
    expect(eval3.currentStage).toBe("UP");
    expect(eval3.totalReps).toBe(1);
    expect(eval3.validReps).toBe(1);
  });

  it("détecte l'erreur posturale DOS_PENCHE quand le buste est trop penché", () => {
    const down = createSquatDownLandmarks();

    // Frame 1 : aller en DOWN avec bonne posture
    const eval1 = sm.processFrame(down);
    expect(eval1.currentStage).toBe("DOWN");

    // Frame 2 : en DOWN, épaule très en avant → hipAngle < 55
    const badPosture = createSquatDownLandmarks();
    badPosture[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.7, y: 0.6 };

    const eval2 = sm.processFrame(badPosture);
    expect(eval2.feedbackType).toBe("error");
    expect(eval2.errorsCount["DOS_PENCHE"]).toBeGreaterThan(0);
  });

  it("ne valide pas une répétition si une erreur a été détectée pendant la descente", () => {
    const standing = createStandingLandmarks();
    const down = createSquatDownLandmarks();

    // Frame 1 : debout
    sm.processFrame(standing);

    // Frame 2 : descente (bonne posture)
    sm.processFrame(down);

    // Frame 3 : erreur en position basse
    const bad = createSquatDownLandmarks();
    bad[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.7, y: 0.6 };
    sm.processFrame(bad);

    // Frame 4 : remontée → totalReps=1 mais validReps=0
    const eval4 = sm.processFrame(standing);
    expect(eval4.totalReps).toBe(1);
    expect(eval4.validReps).toBe(0);
  });
});

describe("lib/coach - ExerciseStateMachine (Pompes)", () => {
  let sm: ExerciseStateMachine;

  beforeEach(() => {
    sm = new ExerciseStateMachine(DEFAULT_EXERCISES.pompes);
  });

  it("incrémente une pompe valide après descente et remontée", () => {
    // Position haute : bras tendus (~180° elbowAngle), corps aligné (~180°)
    const up = createDefaultLandmarks();
    up[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.3, y: 0.4 };
    up[POSE_LANDMARKS.LEFT_ELBOW] = { x: 0.5, y: 0.4 };
    up[POSE_LANDMARKS.LEFT_WRIST] = { x: 0.7, y: 0.4 };
    up[POSE_LANDMARKS.LEFT_HIP] = { x: 0.3, y: 0.6 };
    up[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.3, y: 0.85 };

    // Frame 1 : position haute
    sm.processFrame(up);

    // Position basse : coude fléchi (~90° elbowAngle)
    const down = createDefaultLandmarks();
    down[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.3, y: 0.5 };
    down[POSE_LANDMARKS.LEFT_ELBOW] = { x: 0.5, y: 0.5 };
    down[POSE_LANDMARKS.LEFT_WRIST] = { x: 0.5, y: 0.3 };
    down[POSE_LANDMARKS.LEFT_HIP] = { x: 0.3, y: 0.6 };
    down[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.3, y: 0.85 };

    // Frame 2 : position basse → DOWN
    const eval2 = sm.processFrame(down);
    expect(eval2.currentStage).toBe("DOWN");

    // Frame 3 : remontée → validReps=1
    const eval3 = sm.processFrame(up);
    expect(eval3.currentStage).toBe("UP");
    expect(eval3.totalReps).toBe(1);
    expect(eval3.validReps).toBe(1);
  });
});

describe("lib/coach - ExerciseStateMachine (Planche)", () => {
  let sm: ExerciseStateMachine;

  beforeEach(() => {
    sm = new ExerciseStateMachine(DEFAULT_EXERCISES.planche);
  });

  it("passe en HOLDING avec un alignement correct", () => {
    // Épaule, hanche, cheville alignés horizontalement → ~180°
    const lm = createDefaultLandmarks();
    lm[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.2, y: 0.5 };
    lm[POSE_LANDMARKS.LEFT_HIP] = { x: 0.5, y: 0.5 };
    lm[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.8, y: 0.5 };

    const eval1 = sm.processFrame(lm);
    expect(eval1.currentStage).toBe("HOLDING");
    expect(eval1.feedbackType).toBe("success");
  });

  it("détecte l'erreur BASSIN_BAS si l'alignement est trop faible", () => {
    // Bassin affaissé → angle ~100° < 145°
    const lm = createDefaultLandmarks();
    lm[POSE_LANDMARKS.LEFT_SHOULDER] = { x: 0.2, y: 0.4 };
    lm[POSE_LANDMARKS.LEFT_HIP] = { x: 0.5, y: 0.7 };
    lm[POSE_LANDMARKS.LEFT_ANKLE] = { x: 0.8, y: 0.4 };

    const eval1 = sm.processFrame(lm);
    expect(eval1.errorsCount["BASSIN_BAS"]).toBeGreaterThan(0);
    expect(eval1.feedbackType).toBe("error");
  });
});
