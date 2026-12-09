"use client";

import React, { useState } from "react";
import Image from "next/image";
import { cn } from "@/lib/utils";

export interface GymGalleryProps {
  mainImage: string;
  images?: string[];
  name: string;
  className?: string;
}

export function GymGallery({ mainImage, images = [], name, className }: GymGalleryProps) {
  const allImages = [mainImage, ...images.filter((img) => img !== mainImage)];
  const [selectedImage, setSelectedImage] = useState(mainImage);

  return (
    <div className={cn("space-y-3", className)}>
      {/* Featured Big Image */}
      <div className="relative h-72 sm:h-96 w-full rounded-2xl overflow-hidden border border-border shadow-md bg-muted">
        <Image
          src={selectedImage}
          alt={name}
          fill
          priority
          className="object-cover transition-all duration-300"
          sizes="(max-width: 1024px) 100vw, 800px"
        />
      </div>

      {/* Thumbnails list if multiple */}
      {allImages.length > 1 && (
        <div className="flex gap-2.5 overflow-x-auto pb-1">
          {allImages.map((img, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setSelectedImage(img)}
              className={cn(
                "relative h-16 w-24 shrink-0 rounded-xl overflow-hidden border-2 transition-all",
                selectedImage === img
                  ? "border-gym ring-2 ring-gym/30 scale-105"
                  : "border-transparent opacity-70 hover:opacity-100"
              )}
            >
              <Image src={img} alt={`${name} miniature ${idx + 1}`} fill sizes="96px" loading="eager" className="object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

