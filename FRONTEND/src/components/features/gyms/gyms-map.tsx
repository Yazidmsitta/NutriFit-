"use client";

import React, { useEffect } from "react";
import { MapContainer, TileLayer, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Gym } from "@/types";
import { Rating } from "@/components/ui/rating";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { LocateFixed } from "lucide-react";

// Repères aux couleurs de la marque (dessinés en HTML, aucune image externe)
function pin(fill: string, dot: string, size: number) {
  return L.divIcon({
    className: "",
    html: `<span style="display:block;width:${size}px;height:${size}px;border-radius:9999px 9999px 9999px 0;transform:rotate(-45deg);background:${fill};border:2px solid #fff;box-shadow:0 4px 12px rgba(14,17,22,.35)"><span style="position:absolute;inset:0;margin:auto;width:${size / 3}px;height:${size / 3}px;border-radius:9999px;background:${dot}"></span></span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size],
    popupAnchor: [0, -size],
  });
}

const defaultIcon = pin("#0E1116", "#C6F432", 30);
const selectedIcon = pin("#C6F432", "#0E1116", 38);
const userIcon = L.divIcon({
  className: "",
  html: '<span style="display:block;width:18px;height:18px;border-radius:9999px;background:#C6F432;border:3px solid #0E1116;box-shadow:0 0 0 6px rgba(198,244,50,.35)"></span>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

interface ChangeViewProps {
  center: [number, number];
  zoom?: number;
}

function ChangeView({ center, zoom = 13 }: ChangeViewProps) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom);
  }, [center, zoom, map]);
  return null;
}

export interface GymsMapProps {
  gyms: Gym[];
  selectedGymId?: string | null;
  onSelectGym?: (gym: Gym) => void;
  userLocation?: { lat: number; lng: number } | null;
}

export default function GymsMap({
  gyms,
  selectedGymId,
  onSelectGym,
  userLocation,
}: GymsMapProps) {

  // Coordonnées par défaut : Paris ou premier point disponible
  const selectedGym = gyms.find((g) => g.id === selectedGymId);
  const defaultCenter: [number, number] = userLocation
    ? [userLocation.lat, userLocation.lng]
    : selectedGym
    ? [selectedGym.latitude, selectedGym.longitude]
    : gyms.length > 0
    ? [gyms[0].latitude, gyms[0].longitude]
    : [48.8566, 2.3522];

  return (
    <div className="relative h-full w-full rounded-2xl overflow-hidden border border-border shadow-sm">
      <MapContainer
        center={defaultCenter}
        zoom={12}
        scrollWheelZoom={true}
        className="h-full w-full min-h-[350px] z-10"
      >
        <ChangeView center={defaultCenter} zoom={selectedGym ? 14 : 12} />

        {/* Cartographie OpenStreetMap standard */}
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {/* Marqueur de l'utilisateur si géolocalisé */}
        {userLocation && (
          <Marker position={[userLocation.lat, userLocation.lng]} icon={userIcon}>
            <Popup>
              <div className="flex items-center gap-1.5 p-1 text-xs font-medium">
                <LocateFixed className="h-3.5 w-3.5 shrink-0" />
                Votre position actuelle
              </div>
            </Popup>
          </Marker>
        )}

        {/* Marqueurs des salles de sport */}
        {gyms.map((gym) => {
          const isSelected = gym.id === selectedGymId;

          return (
            <Marker
              key={gym.id}
              position={[gym.latitude, gym.longitude]}
              icon={isSelected ? selectedIcon : defaultIcon}
              eventHandlers={{
                click: () => {
                  if (onSelectGym) onSelectGym(gym);
                },
              }}
            >
              <Popup>
                <div className="p-1 space-y-2 min-w-[180px]">
                  <div>
                    <h4 className="font-bold text-sm text-slate-900">{gym.name}</h4>
                    <p className="text-[11px] text-slate-500">{gym.address}</p>
                  </div>
                  <div className="flex items-center justify-between">
                    <Rating value={gym.rating} size="sm" showNumber />
                    <span className="font-bold text-xs text-slate-900">
                      {gym.pricingPerMonth}€/mois
                    </span>
                  </div>
                  <div className="pt-1">
                    <Link href={`/gyms/${gym.id}`}>
                      <Button size="sm" variant="gym" className="w-full text-xs h-7">
                        Voir la salle
                      </Button>
                    </Link>
                  </div>
                </div>
              </Popup>
            </Marker>
          );
        })}
      </MapContainer>
    </div>
  );
}

