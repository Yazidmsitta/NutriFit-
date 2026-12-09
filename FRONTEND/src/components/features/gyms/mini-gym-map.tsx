"use client";

import React, { useEffect } from "react";
import { MapContainer, TileLayer, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const gymIcon = L.divIcon({
  className: "",
  html: '<span style="display:block;width:32px;height:32px;border-radius:9999px 9999px 9999px 0;transform:rotate(-45deg);background:#0E1116;border:2px solid #fff;box-shadow:0 4px 12px rgba(14,17,22,.35)"><span style="position:absolute;inset:0;margin:auto;width:11px;height:11px;border-radius:9999px;background:#C6F432"></span></span>',
  iconSize: [32, 32],
  iconAnchor: [16, 32],
  popupAnchor: [0, -32],
});

function MapRecenter({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lng], 14);
  }, [lat, lng, map]);
  return null;
}

export interface MiniGymMapProps {
  lat: number;
  lng: number;
  name: string;
  address: string;
}

export default function MiniGymMap({ lat, lng, name, address }: MiniGymMapProps) {
  return (
    <div className="relative h-44 w-full rounded-xl overflow-hidden border border-border shadow-sm z-10">
      <MapContainer
        center={[lat, lng]}
        zoom={14}
        scrollWheelZoom={false}
        className="h-full w-full"
      >
        <MapRecenter lat={lat} lng={lng} />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Marker position={[lat, lng]} icon={gymIcon}>
          <Popup>
            <div className="text-xs p-1 font-semibold">
              <p className="text-slate-900">{name}</p>
              <p className="text-slate-500 font-normal">{address}</p>
            </div>
          </Popup>
        </Marker>
      </MapContainer>
    </div>
  );
}

