"use client";

import React, { useRef, useState } from "react";
import Image from "next/image";
import { UploadCloud, Camera, AlertCircle, RefreshCw, Sparkles, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface MealCaptureStepProps {
  onImageSelected: (file: File, previewUrl: string) => void;
  className?: string;
}

export function MealCaptureStep({ onImageSelected, className }: MealCaptureStepProps) {
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);

  const validateAndProcessFile = (file: File) => {
    setError(null);

    // Vérification du format (JPG, PNG, WEBP)
    const validTypes = ["image/jpeg", "image/png", "image/jpg", "image/webp"];
    if (!validTypes.includes(file.type)) {
      setError("Format invalide. Seules les images JPG, PNG et WEBP sont acceptées.");
      return;
    }

    // Vérification de la taille (≤ 5 Mo)
    const maxSize = 5 * 1024 * 1024;
    if (file.size > maxSize) {
      setError("Image trop volumineuse. La taille maximale est de 5 Mo.");
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    setPreview(objectUrl);
    setSelectedFile(file);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndProcessFile(e.dataTransfer.files[0]);
    }
  };

  const handleConfirm = () => {
    if (selectedFile && preview) {
      onImageSelected(selectedFile, preview);
    }
  };

  const handleReset = () => {
    if (preview) URL.revokeObjectURL(preview);
    setPreview(null);
    setSelectedFile(null);
    setError(null);
  };

  return (
    <div className={cn("max-w-xl mx-auto space-y-6", className)}>
      {error && (
        <div
          className="flex items-center gap-2.5 rounded-xl border border-destructive/30 bg-destructive/10 p-3.5 text-xs text-destructive"
          role="alert"
          data-testid="meal-capture-error-alert"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Zone de prévisualisation si fichier sélectionné */}
      {preview ? (
        <div className="space-y-4 animate-in fade-in-50 duration-200">
          <div className="relative h-72 sm:h-84 w-full rounded-2xl overflow-hidden border-2 border-nutrition shadow-md bg-black/5">
            <Image
              src={preview}
              alt="Aperçu du repas"
              fill
              className="object-cover"
              sizes="(max-width: 640px) 100vw, 600px"
            />
            <div className="absolute top-3 right-3">
              <Button
                variant="outline"
                size="sm"
                onClick={handleReset}
                className="bg-background/90 backdrop-blur-sm gap-1.5 text-xs"
                data-testid="meal-capture-reset-button"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Changer</span>
              </Button>
            </div>
          </div>

          <Button
            variant="nutrition"
            size="lg"
            onClick={handleConfirm}
            className="w-full gap-2 text-sm font-bold shadow-lg"
            data-testid="meal-capture-analyze-button"
          >
            <Sparkles className="h-4 w-4" />
            <span>Lancer l&apos;analyse IA du repas</span>
          </Button>
        </div>
      ) : (
        /* Zone de drag & drop et inputs de capture */
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          className={cn(
            "relative flex flex-col items-center justify-center min-h-[320px] rounded-2xl border-2 border-dashed p-8 text-center transition-all",
            dragOver
              ? "border-nutrition bg-nutrition/5 scale-[1.01]"
              : "border-border hover:border-nutrition/50 bg-card hover:bg-muted/30"
          )}
          data-testid="meal-dropzone"
        >
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-nutrition/10 text-nutrition mb-4 shadow-sm">
            <UploadCloud className="h-8 w-8" />
          </div>

          <h3 className="text-base font-bold text-foreground">
            Glissez-déposez la photo de votre plat
          </h3>
          <p className="mt-1.5 text-xs text-muted-foreground max-w-sm">
            Prenez en photo votre assiette de dessus ou importez une image (JPG, PNG, max 5 Mo).
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            {/* Input Fichier classique */}
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png, image/jpeg, image/jpg, image/webp"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  validateAndProcessFile(e.target.files[0]);
                }
              }}
              className="hidden"
              data-testid="meal-file-input"
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
              className="gap-2 text-xs"
              data-testid="meal-select-file-button"
            >
              <span>Parcourir mes fichiers</span>
            </Button>

            {/* Input Caméra directe Smartphone */}
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  validateAndProcessFile(e.target.files[0]);
                }
              }}
              className="hidden"
              data-testid="meal-camera-input"
            />
            <Button
              type="button"
              variant="nutrition"
              size="sm"
              onClick={() => cameraInputRef.current?.click()}
              className="gap-2 text-xs"
              data-testid="meal-take-photo-button"
            >
              <Camera className="h-4 w-4" />
              <span>Prendre une photo</span>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

