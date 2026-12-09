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

// Résolution des icônes Leaflet manquantes dans Next.js Webpack
const defaultIcon = L.icon({
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

// Icône personnalisée pour le marqueur sélectionné ou en surbrillance
const selectedIcon = L.icon({
  iconUrl: "https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-blue.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [30, 48],
  iconAnchor: [15, 48],
  popupAnchor: [1, -40],
  shadowSize: [48, 48],
});

// Icône de géolocalisation utilisateur
const userIcon = L.icon({
  iconUrl: "https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-green.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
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
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributeurs'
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

