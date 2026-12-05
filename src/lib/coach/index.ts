/**
 * Normalized 2D/3D Landmark from MediaPipe PoseLandmarker
 */
export interface Landmark {
  x: number;
  y: number;
  z?: number;
  visibility?: number;
}

/**
 * MediaPipe Pose Landmark Indices (33 points)
 */
export const POSE_LANDMARKS = {
  NOSE: 0,
  LEFT_EYE_INNER: 1,
  LEFT_EYE: 2,
  LEFT_EYE_OUTER: 3,
  RIGHT_EYE_INNER: 4,
  RIGHT_EYE: 5,
  RIGHT_EYE_OUTER: 6,
  LEFT_EAR: 7,
  RIGHT_EAR: 8,
  MOUTH_LEFT: 9,
  MOUTH_RIGHT: 10,
  LEFT_SHOULDER: 11,
  RIGHT_SHOULDER: 12,
  LEFT_ELBOW: 13,
  RIGHT_ELBOW: 14,
  LEFT_WRIST: 15,
  RIGHT_WRIST: 16,
  LEFT_PINKY: 17,
  RIGHT_PINKY: 18,
  LEFT_INDEX: 19,
  RIGHT_INDEX: 20,
  LEFT_THUMB: 21,
  RIGHT_THUMB: 22,
  LEFT_HIP: 23,
  RIGHT_HIP: 24,
  LEFT_KNEE: 25,
  RIGHT_KNEE: 26,
  LEFT_ANKLE: 27,
  RIGHT_ANKLE: 28,
  LEFT_HEEL: 29,
  RIGHT_HEEL: 30,
  LEFT_FOOT_INDEX: 31,
  RIGHT_FOOT_INDEX: 32,
} as const;

/**
 * Calcule l'angle en degrés (0° à 180°) formé par trois points A, B (sommet) et C.
 */
export function calculateAngle(a: Landmark, b: Landmark, c: Landmark): number {
  const radians =
    Math.atan2(c.y - b.y, c.x - b.x) - Math.atan2(a.y - b.y, a.x - b.x);
  let angle = Math.abs((radians * 180.0) / Math.PI);

  if (angle > 180.0) {
    angle = 360.0 - angle;
  }

  return Math.round(angle);
}

/**
 * Types et interfaces pour les exercices et la machine à états
 */
export type ExerciseType = "squat" | "pompes" | "planche" | "fentes";

export interface ExerciseThresholds {
  upAngle: number;
  downAngle: number;
  minKneeAngle?: number;
  maxKneeAngle?: number;
  holdTargetSeconds?: number;
}

export interface ExerciseDefinition {
  id: ExerciseType;
  name: string;
  category: "Musculation" | "Gainage" | "Cardio";
  difficulty: "Débutant" | "Intermédiaire" | "Avancé";
  targetMuscles: string;
  isHoldExercise?: boolean; // Planche
  thresholds: ExerciseThresholds;
  instructions: string[];
}

export interface DetectedError {
  type: string;
  message: string;
  timestamp: number;
}

export interface CoachEvaluation {
  currentStage: "UP" | "DOWN" | "HOLDING";
  totalReps: number;
  validReps: number;
  accuracyScore: number;
  holdSeconds: number;
  feedbackMessage: string;
  feedbackType: "success" | "warning" | "error" | "info";
  keyAngles: Record<string, number>;
  errorsCount: Record<string, number>;
  isPersonVisible: boolean;
}

/**
 * Définitions par défaut des 4 exercices
 */
export const DEFAULT_EXERCISES: Record<ExerciseType, ExerciseDefinition> = {
  squat: {
    id: "squat",
    name: "Squats",
    category: "Musculation",
    difficulty: "Intermédiaire",
    targetMuscles: "Quadriceps, fessiers, ischios, gainage",
    thresholds: {
      upAngle: 160, // position haute (genoux dépliés)
      downAngle: 95, // position basse (flexion valide)
      minKneeAngle: 80,
    },
    instructions: [
      "Pieds écartés à largeur d'épaules",
      "Poussez le bassin vers l'arrière comme pour vous asseoir",
      "Descendez jusqu'à ce que les cuisses soient parallèles au sol",
      "Gardez le buste droit et les talons au sol",
    ],
  },
  pompes: {
    id: "pompes",
    name: "Pompes",
    category: "Musculation",
    difficulty: "Intermédiaire",
    targetMuscles: "Pectoraux, triceps, deltoïdes, abdos",
    thresholds: {
      upAngle: 155, // bras tendus
      downAngle: 90, // coudes fléchis à 90°
    },
    instructions: [
      "Mains légèrement plus larges que les épaules",
      "Corps parfaitement aligné des pieds à la tête",
      "Descendez la poitrine près du sol sans cambrer",
      "Poussez fermement pour remonter",
    ],
  },
  planche: {
    id: "planche",
    name: "Planche (Gainage)",
    category: "Gainage",
    difficulty: "Débutant",
    targetMuscles: "Transverse, grand droit, lombaires",
    isHoldExercise: true,
    thresholds: {
      upAngle: 165, // alignement épaules-hanches-chevilles
      downAngle: 165,
      holdTargetSeconds: 60,
    },
    instructions: [
      "En appui sur les avant-bras et la pointe des pieds",
      "Bassin neutre, serrez les fessiers et rentrez le ventre",
      "Ne laissez pas les hanches s'affaisser ni monter",
      "Respirez calmement en maintenant la position",
    ],
  },
  fentes: {
    id: "fentes",
    name: "Fentes avant",
    category: "Musculation",
    difficulty: "Intermédiaire",
    targetMuscles: "Quadriceps, fessiers, mollets",
    thresholds: {
      upAngle: 155,
      downAngle: 95,
    },
    instructions: [
      "Faites un grand pas vers l'avant",
      "Fléchissez les deux jambes jusqu'à former 90° au genou avant",
      "Le genou arrière s'arrête juste au-dessus du sol",
      "Gardez le buste bien droit et repoussez sur le talon avant",
    ],
  },
};

/**
 * Machine à états d'évaluation d'exercice
 */
export class ExerciseStateMachine {
  private definition: ExerciseDefinition;
  private stage: "UP" | "DOWN" | "HOLDING" = "UP";
  private totalReps: number = 0;
  private validReps: number = 0;
  private holdSeconds: number = 0;
  private holdStartTime: number | null = null;
  private errorsMap: Record<string, number> = {};
  private currentFeedback: string = "Placez-vous face à la caméra";
  private feedbackType: "success" | "warning" | "error" | "info" = "info";
  private lastRepHadError: boolean = false;

  constructor(definition: ExerciseDefinition) {
    this.definition = definition;
  }

  public reset(): void {
    this.stage = "UP";
    this.totalReps = 0;
    this.validReps = 0;
    this.holdSeconds = 0;
    this.holdStartTime = null;
    this.errorsMap = {};
    this.currentFeedback = "Prêt ? Démarrez la première répétition !";
    this.feedbackType = "info";
    this.lastRepHadError = false;
  }

  public updateThresholds(thresholds: Partial<ExerciseThresholds>): void {
    this.definition.thresholds = {
      ...this.definition.thresholds,
      ...thresholds,
    };
  }

  public processFrame(landmarks: Landmark[] | null | undefined): CoachEvaluation {
    if (!landmarks || landmarks.length < 33) {
      return {
        currentStage: this.stage,
        totalReps: this.totalReps,
        validReps: this.validReps,
        accuracyScore: this.getAccuracyScore(),
        holdSeconds: this.holdSeconds,
        feedbackMessage: "Reculez : corps entier non visible",
        feedbackType: "warning",
        keyAngles: {},
        errorsCount: this.errorsMap,
        isPersonVisible: false,
      };
    }

    if (this.definition.id === "squat") {
      this.evaluateSquat(landmarks);
    } else if (this.definition.id === "pompes") {
      this.evaluatePushups(landmarks);
    } else if (this.definition.id === "planche") {
      this.evaluatePlank(landmarks);
    } else if (this.definition.id === "fentes") {
      this.evaluateLunges(landmarks);
    }

    const keyAngles = this.extractKeyAngles(landmarks);

    return {
      currentStage: this.stage,
      totalReps: this.totalReps,
      validReps: this.validReps,
      accuracyScore: this.getAccuracyScore(),
      holdSeconds: this.holdSeconds,
      feedbackMessage: this.currentFeedback,
      feedbackType: this.feedbackType,
      keyAngles,
      errorsCount: this.errorsMap,
      isPersonVisible: true,
    };
  }

  private registerError(errorKey: string, message: string): void {
    this.errorsMap[errorKey] = (this.errorsMap[errorKey] || 0) + 1;
    this.currentFeedback = message;
    this.feedbackType = "error";
    this.lastRepHadError = true;
  }

  /**
   * SQUAT LOGIC
   */
  private evaluateSquat(lm: Landmark[]): void {
    // Calcul angles genou et hanche gauche & droite
    const leftHip = lm[POSE_LANDMARKS.LEFT_HIP];
    const leftKnee = lm[POSE_LANDMARKS.LEFT_KNEE];
    const leftAnkle = lm[POSE_LANDMARKS.LEFT_ANKLE];
    const leftShoulder = lm[POSE_LANDMARKS.LEFT_SHOULDER];

    const kneeAngle = calculateAngle(leftHip, leftKnee, leftAnkle);
    const hipAngle = calculateAngle(leftShoulder, leftHip, leftKnee);

    // Contrôle genou trop en avant (Knee x > Ankle x avec marge)
    if (this.stage === "DOWN" && leftKnee.x < leftAnkle.x - 0.08) {
      this.registerError("GENOUX_AVANCES", "Genoux trop avancés : poussez le bassin vers l'arrière");
    }

    // Dos trop penché en avant (angle hanche trop fermé)
    if (this.stage === "DOWN" && hipAngle < 55) {
      this.registerError("DOS_PENCHE", "Buste trop penché : redressez la poitrine");
    }

    const { upAngle, downAngle } = this.definition.thresholds;

    // Détection de la descente
    if (kneeAngle <= downAngle) {
      if (this.stage === "UP") {
        this.stage = "DOWN";
        if (!this.lastRepHadError) {
          this.currentFeedback = "Excellente profondeur ! Remontez";
          this.feedbackType = "success";
        }
      }
    } else if (kneeAngle > 115 && kneeAngle < upAngle && this.stage === "UP") {
      this.currentFeedback = "Descendez plus bas (cuisses horizontales)";
      this.feedbackType = "info";
    }

    // Détection de la remontée complète
    if (kneeAngle >= upAngle) {
      if (this.stage === "DOWN") {
        this.totalReps += 1;
        if (!this.lastRepHadError) {
          this.validReps += 1;
          this.currentFeedback = "Répétition validée ! Parfait";
          this.feedbackType = "success";
        }
        this.stage = "UP";
        this.lastRepHadError = false;
      }
    }
  }

  /**
   * POMPES (PUSHUPS) LOGIC
   */
  private evaluatePushups(lm: Landmark[]): void {
    const leftShoulder = lm[POSE_LANDMARKS.LEFT_SHOULDER];
    const leftElbow = lm[POSE_LANDMARKS.LEFT_ELBOW];
    const leftWrist = lm[POSE_LANDMARKS.LEFT_WRIST];
    const leftHip = lm[POSE_LANDMARKS.LEFT_HIP];
    const leftAnkle = lm[POSE_LANDMARKS.LEFT_ANKLE];

    const elbowAngle = calculateAngle(leftShoulder, leftElbow, leftWrist);
    const bodyAlignment = calculateAngle(leftShoulder, leftHip, leftAnkle);

    // Vérification du gainage (corps aligné entre 150° et 180°)
    if (bodyAlignment < 145) {
      this.registerError("BASSIN_AFFAISSE", "Bassin affaissé : gainez les abdos et fessiers");
    }

    const { upAngle, downAngle } = this.definition.thresholds;

    if (elbowAngle <= downAngle) {
      if (this.stage === "UP") {
        this.stage = "DOWN";
        this.currentFeedback = "Bonne amplitude ! Poussez fermement";
        this.feedbackType = "success";
      }
    }

    if (elbowAngle >= upAngle) {
      if (this.stage === "DOWN") {
        this.totalReps += 1;
        if (!this.lastRepHadError) {
          this.validReps += 1;
          this.currentFeedback = "Pompe validée !";
          this.feedbackType = "success";
        }
        this.stage = "UP";
        this.lastRepHadError = false;
      }
    }
  }

  /**
   * PLANCHE (PLANK HOLD) LOGIC
   */
  private evaluatePlank(lm: Landmark[]): void {
    const leftShoulder = lm[POSE_LANDMARKS.LEFT_SHOULDER];
    const leftHip = lm[POSE_LANDMARKS.LEFT_HIP];
    const leftAnkle = lm[POSE_LANDMARKS.LEFT_ANKLE];

    const alignmentAngle = calculateAngle(leftShoulder, leftHip, leftAnkle);
    const now = Date.now();

    // Bonne posture : alignement entre 155° et 180°
    if (alignmentAngle >= 155) {
      if (!this.holdStartTime) {
        this.holdStartTime = now;
      }
      this.holdSeconds = Math.floor((now - this.holdStartTime) / 1000);
      this.currentFeedback = `Gainage parfait : ${this.holdSeconds}s maintenues`;
      this.feedbackType = "success";
      this.stage = "HOLDING";
    } else {
      if (alignmentAngle < 145) {
        this.registerError("BASSIN_BAS", "Bassin trop bas : remontez légèrement les hanches");
      }
      this.holdStartTime = null;
    }
  }

  /**
   * FENTES (LUNGES) LOGIC
   */
  private evaluateLunges(lm: Landmark[]): void {
    const leftHip = lm[POSE_LANDMARKS.LEFT_HIP];
    const leftKnee = lm[POSE_LANDMARKS.LEFT_KNEE];
    const leftAnkle = lm[POSE_LANDMARKS.LEFT_ANKLE];

    const kneeAngle = calculateAngle(leftHip, leftKnee, leftAnkle);
    const { upAngle, downAngle } = this.definition.thresholds;

    if (kneeAngle <= downAngle) {
      if (this.stage === "UP") {
        this.stage = "DOWN";
        this.currentFeedback = "Genou à 90°, parfait ! Repoussez";
        this.feedbackType = "success";
      }
    }

    if (kneeAngle >= upAngle) {
      if (this.stage === "DOWN") {
        this.totalReps += 1;
        if (!this.lastRepHadError) {
          this.validReps += 1;
          this.currentFeedback = "Fente validée !";
          this.feedbackType = "success";
        }
        this.stage = "UP";
        this.lastRepHadError = false;
      }
    }
  }

  private extractKeyAngles(lm: Landmark[]): Record<string, number> {
    const angles: Record<string, number> = {};
    if (this.definition.id === "squat" || this.definition.id === "fentes") {
      angles["Genou"] = calculateAngle(
        lm[POSE_LANDMARKS.LEFT_HIP],
        lm[POSE_LANDMARKS.LEFT_KNEE],
        lm[POSE_LANDMARKS.LEFT_ANKLE]
      );
      angles["Hanche"] = calculateAngle(
        lm[POSE_LANDMARKS.LEFT_SHOULDER],
        lm[POSE_LANDMARKS.LEFT_HIP],
        lm[POSE_LANDMARKS.LEFT_KNEE]
      );
    } else if (this.definition.id === "pompes") {
      angles["Coude"] = calculateAngle(
        lm[POSE_LANDMARKS.LEFT_SHOULDER],
        lm[POSE_LANDMARKS.LEFT_ELBOW],
        lm[POSE_LANDMARKS.LEFT_WRIST]
      );
      angles["Alignement"] = calculateAngle(
        lm[POSE_LANDMARKS.LEFT_SHOULDER],
        lm[POSE_LANDMARKS.LEFT_HIP],
        lm[POSE_LANDMARKS.LEFT_ANKLE]
      );
    } else if (this.definition.id === "planche") {
      angles["Corps"] = calculateAngle(
        lm[POSE_LANDMARKS.LEFT_SHOULDER],
        lm[POSE_LANDMARKS.LEFT_HIP],
        lm[POSE_LANDMARKS.LEFT_ANKLE]
      );
    }
    return angles;
  }

  private getAccuracyScore(): number {
    if (this.definition.isHoldExercise) {
      return this.holdSeconds > 0 ? 95 : 0;
    }
    if (this.totalReps === 0) return 100;
    return Math.round((this.validReps / this.totalReps) * 100);
  }
}

