"""API JSON de la détection de repas, utilisée par le frontend NutriFit.

Elle reprend la logique de `photo_nutrition.py` (segmentation YOLO, poids FoodCNN,
répartition par surface, repère ArUco facultatif, calcul Ciqual), mais répond en JSON
au lieu de pages HTML.

Lancement (depuis DETECTION_REPAS/SmartNutriFit_FoodSeg) :
    python -m uvicorn smartnutrifit.api:app --host 127.0.0.1 --port 8001

Variables d'environnement :
    SMARTNUTRIFIT_DEVICE       cpu (défaut) ou cuda:0
    SMARTNUTRIFIT_RECOGNITION  trained | legacy (défaut : trained si best.pt existe, sinon legacy)
    SMARTNUTRIFIT_MULTISCALE   1 (défaut) ou 0 pour accélérer sur CPU
    NUTRIFIT_CORS_ORIGINS      origines autorisées, séparées par des virgules
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Dict, List, Optional
from uuid import uuid4

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from smartnutrifit.food_mass import allocate
from smartnutrifit.nutrition import NUTRIENTS, calculate
from smartnutrifit.photo_nutrition import (
    CIQUAL_ASSUMPTIONS,
    assess_reliability,
    french_name,
    print_marker,
    resolve_duplicate_pair,
)
from smartnutrifit.service_context import service_context
from smartnutrifit.weight import SIDE_CM, build_profiles, detect_scale, union_area

ROOT = Path(__file__).resolve().parents[1]
FOODCNN_DIR = ROOT.parent / "FoodCNN-main"
JOBS = ROOT / "results" / "nutrition" / "api"
JOB_TTL_SECONDS = 6 * 3600
MAX_UPLOAD = 20_000_000

# Correspondances classe YOLO -> fiche Ciqual (identiques à analyse_nutrition.py)
SUGGESTIONS = {
    "rice": "9104", "broccoli": "20351", "carrot": "20307", "kiwi": "13021", "strawberry": "13014",
    "blueberry": "13028", "shrimp": "10007", "pasta": "9811", "noodles": "9811", "pizza": "25516",
    "cauliflower": "20017", "corn": "20066", "sausage": "30011", "egg": "22505", "bread": "7110",
    "avocado": "13004", "french beans": "20030", "green beans": "20030", "potato": "4048",
    "steak": "6200", "tomato": "20385", "lettuce": "20031", "pineapple": "13002", "watermelon": "13036",
}

REQUIRED_WEIGHTS = {
    "yolo": ROOT / "models/yolov8_foodseg/yolov8_foodseg103.pt",
    "vit": ROOT / "models/dish_vit_food101/pytorch_model.bin",
}
TRAINED_WEIGHT = ROOT / "training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt"
FOODCNN_WEIGHT = FOODCNN_DIR / "best_finetuned_combined_model.pth"

DEVICE = os.environ.get("SMARTNUTRIFIT_DEVICE", "cpu")
if "SMARTNUTRIFIT_RECOGNITION" not in os.environ:
    os.environ["SMARTNUTRIFIT_RECOGNITION"] = "trained" if TRAINED_WEIGHT.is_file() else "legacy"

CATALOG = json.loads((ROOT / "ciqual_nutrition.json").read_text(encoding="utf-8"))
SETTINGS = json.loads((ROOT / "portion_calibration.json").read_bytes())
PROFILES = build_profiles(SETTINGS["samples"])
APPROVED = {(p["class_id"], p["preparation"]): p["max_mae_g"] for p in SETTINGS["approved_profiles"]}
CALIBRATION_IMAGES = {s["image_sha256"] for s in SETTINGS["samples"] if s["split"] == "calibration"}

_lock = Lock()
_pipeline = None
_food_mass = None
_food_mass_error: Optional[str] = None
_class_names: Optional[Dict[int, str]] = None

app = FastAPI(title="NutriFit · Détection de repas", version="1.0")
_origins = os.environ.get(
    "NUTRIFIT_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _origins if o.strip()],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


# --------------------------------------------------------------------------- #
# Chargement des modèles
# --------------------------------------------------------------------------- #

def missing_weights() -> List[str]:
    missing = [str(path.relative_to(ROOT.parent)) for path in REQUIRED_WEIGHTS.values() if not path.is_file()]
    if os.environ["SMARTNUTRIFIT_RECOGNITION"] == "trained" and not TRAINED_WEIGHT.is_file():
        missing.append(str(TRAINED_WEIGHT.relative_to(ROOT.parent)))
    return missing


def get_pipeline():
    global _pipeline
    if _pipeline is None:
        missing = missing_weights()
        if missing:
            raise HTTPException(
                503,
                detail="Modèles de détection manquants : " + ", ".join(missing)
                + ". Copiez-les puis relancez le service (voir CHECKPOINTS.md).",
            )
        from smartnutrifit.recognition import RecognitionPipeline

        _pipeline = RecognitionPipeline(device=DEVICE, root=ROOT)
    return _pipeline


def get_food_mass():
    """FoodCNN est facultatif : sans lui, l'utilisateur saisit les grammes."""
    global _food_mass, _food_mass_error
    if _food_mass is None and _food_mass_error is None:
        try:
            from smartnutrifit.food_mass import FoodMass

            _food_mass = FoodMass(FOODCNN_DIR, DEVICE)
        except (OSError, RuntimeError, ValueError, ImportError) as error:
            _food_mass_error = f"FoodCNN indisponible ({error.__class__.__name__})."
    return _food_mass


def class_names() -> Dict[int, str]:
    global _class_names
    if _class_names is None:
        manifest = ROOT / "config" / "foodseg_trained.json"
        _class_names = {int(k): v for k, v in json.loads(manifest.read_bytes())["names"].items()}
    return _class_names


def cleanup_jobs() -> None:
    if not JOBS.is_dir():
        return
    limit = time.time() - JOB_TTL_SECONDS
    for job in JOBS.iterdir():
        if job.is_dir() and job.stat().st_mtime < limit:
            shutil.rmtree(job, ignore_errors=True)


def job_dir(job_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", job_id):
        raise HTTPException(404, detail="Analyse introuvable.")
    job = JOBS / job_id
    if not (job / "prediction" / "predictions.json").is_file():
        raise HTTPException(404, detail="Analyse introuvable ou expirée.")
    return job


# --------------------------------------------------------------------------- #
# Calcul (port fidèle de photo_nutrition.process, sans le HTML)
# --------------------------------------------------------------------------- #

def evaluate(job: Path, form: Dict[str, str]) -> dict:
    prediction = job / "prediction"
    payload = json.loads((prediction / "predictions.json").read_bytes())
    image = cv2.imread(str(job / "photo.png"))
    try:
        transform, marker = detect_scale(image)
        calibration = f"Repère détecté · côté de référence {SIDE_CM:g} cm"
    except ValueError as error:
        transform, marker, calibration = None, None, str(error)
    data = payload["visible_ingredients"]
    mass_path = job / "meal_mass.json"
    meal_mass = json.loads(mass_path.read_bytes()) if mass_path.is_file() else {}
    global_weight = meal_mass.get("grams")
    names = {int(i): name for i, name in data["class_names"].items()}
    alternatives = data.get("alternatives", {})
    portions = data["portions"]

    single_instances = [data["instances"][p["region_indices"][0]] for p in portions if len(p["region_indices"]) == 1]
    instance_masks = {r["id"]: cv2.imread(str(prediction / r["mask_file"]), 0) > 0 for r in data["instances"]}
    decisions = []
    for index, first in enumerate(single_instances):
        for second in single_instances[index + 1:]:
            decision = resolve_duplicate_pair(first, second, instance_masks)
            if decision:
                decisions.append(decision)
    ignored = {d["ignored_class"] for d in decisions if d["ignored_class"] is not None}
    if len(decisions) != 1:
        ignored.clear()
    if data.get("postprocessing", {}).get("mode") == "combined-crossclass":
        ignored.clear()

    uncertain = {p["id"] for p in portions if all(
        data["instances"][i]["score"] < .5 and not data["instances"][i].get("composite")
        and data["instances"][i].get("resolution", 640) == 640 for i in p["region_indices"])}
    scores = {p["id"]: max(data["instances"][i]["score"] for i in p["region_indices"]) for p in portions}
    inputs = [(p["id"], p["class_id"], p["region_indices"]) for p in portions]
    manual_count = int(form.get("manual_count", "0"))
    if not 0 <= manual_count <= 30:
        raise HTTPException(400, detail="Nombre de lignes manuelles invalide.")
    inputs += [(f"manual-{i}", "", []) for i in range(manual_count)]

    grouped: Dict[tuple, dict] = {}
    for key, original, indices in inputs:
        cid = form.get("class-" + key, "" if original in ignored else str(original))
        prep = form.get("prep-" + key, "").strip()
        grams = form.get("grams-" + key, "")
        code = form.get("food-" + key, "")
        if not cid:
            continue
        if not cid.isdigit() or int(cid) not in names or int(cid) == 0:
            raise HTTPException(400, detail="Classe d'aliment invalide.")
        name = names[int(cid)]
        corrected = str(original) != cid
        if corrected and original != "" and code == SUGGESTIONS.get(names[original].lower()):
            code = ""
        if ("food-" + key not in form or corrected and not code) and (
                corrected or key not in uncertain or name in ("steak", "lettuce")):
            code = SUGGESTIONS.get(name.lower(), "")
        group = grouped.setdefault((int(cid), prep), dict(
            id=key, name=name, indices=[], manual=False, grams="", code="", origins=[],
            uncertain=False, keys=[], score=None))
        group["uncertain"] |= key in uncertain and not corrected
        group["indices"].extend(indices)
        group["manual"] |= not indices
        group["keys"].append(key)
        group["origins"].append(names.get(original) if indices else None)
        if key in scores:
            group["score"] = max(group["score"] or 0, scores[key])
        for field, value in (("grams", grams), ("code", code)):
            if value:
                if group[field] and (field != "code" or group[field] != value):
                    raise HTTPException(400, detail="Pour une portion regroupée, saisissez un seul poids et une seule fiche.")
                group[field] = value

    unions = {}
    for group in grouped.values():
        if group["indices"]:
            masks = [cv2.imread(str(prediction / data["instances"][i]["mask_file"]), 0) for i in group["indices"]]
            unions[group["id"]] = np.logical_or.reduce(masks)
    overlaps = []
    visible = [(g["name"], g["id"]) for g in grouped.values() if g["id"] in unions]
    for index, (first, first_id) in enumerate(visible):
        for second, second_id in visible[index + 1:]:
            if first == second:
                continue
            a, b = unions[first_id], unions[second_id]
            overlap = np.count_nonzero(a & b) / max(1, np.count_nonzero(a | b))
            if overlap >= .9:
                overlaps.append(dict(first=first, second=second, iou=overlap))
    context = service_context(image, unions)
    allocations = allocate(global_weight, unions) if global_weight is not None else {}

    rows, entries, metrics, groups = [], {}, [], []
    for (cid, prep), group in grouped.items():
        key = group["id"]
        area = None
        if transform is not None and group["indices"]:
            try:
                area = union_area([unions[key]], transform)
            except ValueError:
                pass
        profile = PROFILES.get((cid, prep))
        estimate = allocations.get(key)
        source = "foodcnn_area_share"
        if (profile and area is not None and not group["manual"]
                and (cid, prep) in APPROVED and profile["mae_g"] <= APPROVED[cid, prep]
                and payload["image"]["sha256"] not in CALIBRATION_IMAGES
                and form.get("geometry") == "yes"
                and profile["min_cm2"] <= area <= profile["max_cm2"]):
            estimate = round(area * profile["g_per_cm2"], 2)
            source = "estimated"
        rows.append(dict(id=key, corrected_name=group["name"],
                         original_name=", ".join(n for n in group["origins"] if n) or None))
        entries[key] = dict(food_code=group["code"], grams=group["grams"] or (str(estimate) if estimate is not None else ""),
                            weight_source="user_entered" if group["grams"] else source)
        metrics.append(dict(service_context=context.get(key, {"status": "served"}), needs_class_review=group["uncertain"],
                            class_id=cid, area_cm2=area))
        groups.append(group)

    try:
        result = calculate(rows, entries, CATALOG)
    except ValueError as error:
        raise HTTPException(400, detail=str(error)) from error
    served = [row for row, metric in zip(rows, metrics) if metric["service_context"]["status"] == "served"]
    if len(served) < len(rows):
        result["subtotal"] = calculate(served, entries, CATALOG)["subtotal"]
        result["meal_totals"] = None
        result["complete"] = False
    status, warnings = assess_reliability(result, metrics, global_weight, allocations, overlaps)
    if status == "uncertain":
        result.update(complete=False, meal_totals=None)
    for item in overlaps:
        warnings.append(f"Doublon probable : {french_name(item['first'])} et {french_name(item['second'])}. "
                        "Retirez la détection en trop.")
    for decision in decisions:
        cid = decision["ignored_class"]
        if cid in ignored and not form.get(f"class-portion-{cid}"):
            warnings.append(f"{french_name(names[cid])} écarté automatiquement comme doublon probable.")

    out_portions = []
    for row, metric, group in zip(result["rows"], metrics, groups):
        hypothesis = CIQUAL_ASSUMPTIONS.get(row["food_code"] or "", "")
        choices = [dict(class_id=alt["class_id"], name=alt["name"], name_fr=french_name(alt["name"]),
                        score=round(float(alt["score"]), 4))
                   for alt in alternatives.get(row["ingredient_id"], []) if alt["class_id"] != metric["class_id"]]
        out_portions.append(dict(
            key=row["ingredient_id"],
            keys=group["keys"],
            manual=group["manual"],
            class_id=metric["class_id"],
            name=row["validated_name"],
            name_fr=french_name(row["validated_name"]),
            origin_name=row["original_name"],
            score=round(float(group["score"]), 4) if group["score"] is not None else None,
            needs_review=metric["needs_class_review"],
            served=metric["service_context"]["status"] == "served",
            food_code=row["food_code"],
            reference_label=row["reference"]["label"] if row["reference"] else None,
            grams=row["weight_g"],
            weight_source=row["weight_source"],
            status=row["status"],
            nutrients=row["nutrients"],
            hypothesis=hypothesis or None,
            area_cm2=metric["area_cm2"],
            alternatives=choices,
        ))

    return dict(
        job_id=job.name,
        status=status,
        complete=result["complete"],
        totals=result["subtotal"],
        warnings=warnings,
        mass=meal_mass,
        calibration=calibration,
        marker_detected=marker is not None,
        recognition_profile=os.environ["SMARTNUTRIFIT_RECOGNITION"],
        device=payload.get("execution", {}).get("yolo_device"),
        preview_url=f"/api/analyses/{job.name}/preview",
        portions=out_portions,
    )


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #

class PortionCorrection(BaseModel):
    key: str = Field(..., max_length=40)
    class_id: Optional[int] = Field(default=None, description="null = retirer cette détection")
    food_code: Optional[str] = Field(default=None, max_length=12)
    grams: Optional[float] = Field(default=None, ge=0, le=100000)


class ManualPortion(BaseModel):
    class_id: int
    food_code: Optional[str] = Field(default=None, max_length=12)
    grams: Optional[float] = Field(default=None, ge=0, le=100000)


class Corrections(BaseModel):
    portions: List[PortionCorrection] = Field(default_factory=list, max_length=60)
    manual: List[ManualPortion] = Field(default_factory=list, max_length=30)
    use_marker: bool = False


class ManualEntry(BaseModel):
    name: str = Field(..., max_length=80)
    food_code: Optional[str] = Field(default=None, max_length=12)
    grams: Optional[float] = Field(default=None, ge=0, le=100000)


class ManualRequest(BaseModel):
    entries: List[ManualEntry] = Field(..., min_length=1, max_length=40)


def _fmt(value: Optional[float]) -> str:
    return "" if value is None else repr(float(value))


@app.get("/api/health")
def health():
    missing = missing_weights()
    return dict(
        status="ok" if not missing else "degraded",
        ready=not missing,
        missing_weights=missing,
        foodcnn_available=FOODCNN_WEIGHT.is_file(),
        device=DEVICE,
        recognition_profile=os.environ["SMARTNUTRIFIT_RECOGNITION"],
    )


@app.get("/api/catalog")
def catalog():
    foods = [dict(code=code, label=food["label"], per_100g=food["per_100g"]) for code, food in CATALOG["foods"].items()]
    classes = [dict(id=i, name=n, name_fr=french_name(n), suggested_food=SUGGESTIONS.get(n.lower()))
               for i, n in class_names().items() if i]
    return dict(source=CATALOG.get("source"), doi=CATALOG.get("doi"), foods=foods, classes=classes)


@app.post("/api/analyses")
async def analyse(image: UploadFile = File(...)):
    raw = await image.read(MAX_UPLOAD + 1)
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(400, detail="La photo doit faire moins de 20 Mo.")
    try:
        with Image.open(BytesIO(raw)) as picture:
            if picture.format not in ("PNG", "JPEG") or picture.width * picture.height > 16_000_000:
                raise HTTPException(400, detail="Utilisez un JPEG ou PNG de 16 mégapixels maximum.")
            picture = ImageOps.exif_transpose(picture).convert("RGB")
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(400, detail="Image illisible.") from error

    cleanup_jobs()
    with _lock:
        pipeline = get_pipeline()
        job = JOBS / uuid4().hex
        job.mkdir(parents=True)
        picture.save(job / "photo.png")
        pipeline.predict(job / "photo.png", job / "prediction", find_alternatives=True, compose_pizza=True,
                         multiscale=os.environ.get("SMARTNUTRIFIT_MULTISCALE", "1") != "0")
        food_mass = get_food_mass()
        if food_mass is None:
            meal_mass = {"error": _food_mass_error or "FoodCNN indisponible. Saisissez les poids."}
        else:
            try:
                meal_mass = food_mass.predict(picture)
            except (RuntimeError, ValueError) as error:
                meal_mass = {"error": f"Poids global inexploitable ({error}). Saisissez les poids."}
        (job / "meal_mass.json").write_text(json.dumps(meal_mass), encoding="utf-8")
    return evaluate(job, {})


@app.post("/api/analyses/{job_id}/recalculate")
def recalculate(job_id: str, corrections: Corrections):
    job = job_dir(job_id)
    form: Dict[str, str] = {}
    for item in corrections.portions:
        form["class-" + item.key] = "" if item.class_id is None else str(item.class_id)
        form["food-" + item.key] = item.food_code or ""
        form["grams-" + item.key] = _fmt(item.grams)
    for index, item in enumerate(corrections.manual):
        key = f"manual-{index}"
        form["class-" + key] = str(item.class_id)
        form["food-" + key] = item.food_code or ""
        form["grams-" + key] = _fmt(item.grams)
    form["manual_count"] = str(len(corrections.manual))
    if corrections.use_marker:
        form["geometry"] = "yes"
    return evaluate(job, form)


@app.get("/api/analyses/{job_id}/preview")
def preview(job_id: str):
    job = job_dir(job_id)
    prediction = job / "prediction"
    data = json.loads((prediction / "predictions.json").read_bytes())["visible_ingredients"]
    image = cv2.imread(str(job / "photo.png"))
    palette = [(50, 244, 198), (22, 17, 14), (107, 158, 46), (36, 165, 245), (180, 92, 255), (60, 60, 230)]
    for index, portion in enumerate(data["portions"]):
        masks = [cv2.imread(str(prediction / data["instances"][i]["mask_file"]), 0) for i in portion["region_indices"]]
        union = np.logical_or.reduce(masks).astype(np.uint8)
        contours, _ = cv2.findContours(union, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        color = palette[index % len(palette)]
        overlay = image.copy()
        cv2.drawContours(overlay, contours, -1, color, -1)
        image = cv2.addWeighted(overlay, .22, image, .78, 0)
        cv2.drawContours(image, contours, -1, color, 3)
    try:
        _, marker = detect_scale(cv2.imread(str(job / "photo.png")))
        cv2.polylines(image, [np.rint(marker).astype(np.int32)], True, (0, 255, 255), 3)
    except ValueError:
        pass
    return Response(cv2.imencode(".png", image)[1].tobytes(), media_type="image/png",
                    headers={"Cache-Control": "no-store"})


@app.post("/api/manual")
def manual(request: ManualRequest):
    rows = [dict(id=f"m{i}", corrected_name=e.name, original_name=None) for i, e in enumerate(request.entries)]
    entries = {f"m{i}": dict(food_code=e.food_code or "", grams=_fmt(e.grams)) for i, e in enumerate(request.entries)}
    try:
        result = calculate(rows, entries, CATALOG)
    except ValueError as error:
        raise HTTPException(400, detail=str(error)) from error
    return dict(
        complete=result["complete"],
        totals=result["subtotal"],
        rows=[dict(name=r["validated_name"], food_code=r["food_code"],
                   reference_label=r["reference"]["label"] if r["reference"] else None,
                   grams=r["weight_g"], status=r["status"], nutrients=r["nutrients"]) for r in result["rows"]],
    )


@app.get("/api/marker", response_class=HTMLResponse)
def marker():
    return HTMLResponse(print_marker())


__all__ = ["app", "NUTRIENTS"]
