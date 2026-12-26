import { apiFetch } from './http';

export type GalleryRoom = string;
export const GALLERY_CLOSET_ROOM = 'CLOSET';

export type GalleryAtmosphere =
  | 'juno_theme'
  | 'swiss_white'
  | 'museum_warm'
  | 'louvre_stone'
  | 'dark_gallery'
  | 'match_theme';

export type GalleryMarbleStyle = 'CARRARA' | 'TRAVERTINE' | 'NERO';

export type GallerySpatialMode =
  | 'ORBIT'
  | 'PINCH'
  | 'SOLID'
  | 'FAN'
  | 'WARP'
  | 'MASP'
  | 'LOUVRE'
  | 'ORANGERIE'
  | 'BARNES';

export type GalleryMidlineInches = 57 | 60;

export interface GalleryRoomInfo {
  code: string;
  name: string;
  sort_order: number;
  created_at: string;
}

export interface GallerySettings {
  atmosphere: GalleryAtmosphere;
  zen_mode: boolean;
  show_samples: boolean;
  sketch_placard_enabled: boolean;
  raytrace_enabled: boolean;
  lod_enabled: boolean;
  reflect_strength: number;
  marble_roughness: number;
  floor_visible: boolean;
  marble_style: GalleryMarbleStyle;
  midline_inches: GalleryMidlineInches;
  fabric_strength: number;
  base_fov: number;
  default_mode: GallerySpatialMode;
  room_names: Record<string, string>;
}

export interface GalleryItem {
  id: number;
  title: string;
  year: string;
  description: string;
  room: GalleryRoom;
  filename: string;
  width: number;
  height: number;
  created_at: string;
  url: string;
}

export const getGallery = (room?: GalleryRoom) => {
  const qs = room ? `?room=${encodeURIComponent(room)}` : '';
  return apiFetch<{
    items: GalleryItem[];
    rooms: GalleryRoomInfo[];
    settings: GallerySettings;
    gallery_dir: string;
  }>(`/api/gallery${qs}`);
};

export const listGalleryRooms = () =>
  apiFetch<{ rooms: GalleryRoomInfo[] }>('/api/gallery/rooms');

export const createGalleryRoom = (payload: { name: string; code?: string }) =>
  apiFetch<{ room: GalleryRoomInfo; rooms: GalleryRoomInfo[] }>('/api/gallery/rooms', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

export const renameGalleryRoom = (code: string, name: string) =>
  apiFetch<{ room: GalleryRoomInfo; rooms: GalleryRoomInfo[] }>(
    `/api/gallery/rooms/${encodeURIComponent(code)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ name })
    }
  );

export const deleteGalleryRoom = (code: string) =>
  apiFetch<{ deleted: boolean; code: string; reassigned_to_closet: number; rooms: GalleryRoomInfo[] }>(
    `/api/gallery/rooms/${encodeURIComponent(code)}`,
    { method: 'DELETE' }
  );

export async function uploadGalleryArtwork(
  file: File | Blob,
  meta: { title?: string; year?: string; description?: string; room?: GalleryRoom; filename?: string }
): Promise<{ item: GalleryItem }> {
  const form = new FormData();
  const fname = meta.filename ?? (file instanceof File ? file.name : 'artwork.png');
  form.append('file', file, fname);
  if (meta.title !== undefined) form.append('title', meta.title);
  if (meta.year !== undefined) form.append('year', meta.year);
  if (meta.description !== undefined) form.append('description', meta.description);
  form.append('room', meta.room ?? '01');

  const res = await fetch('/api/gallery', {
    method: 'POST',
    body: form
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as { item: GalleryItem };
}

export const updateGalleryArtwork = (
  id: number,
  payload: { title?: string; year?: string; description?: string; room?: GalleryRoom }
) =>
  apiFetch<{ item: GalleryItem }>(`/api/gallery/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });

export const deleteGalleryArtwork = (id: number) =>
  apiFetch<{ deleted: boolean; id: number }>(`/api/gallery/${id}`, { method: 'DELETE' });

export const updateGallerySettings = (patch: Partial<GallerySettings>) =>
  apiFetch<{ settings: GallerySettings }>('/api/gallery/settings', {
    method: 'PATCH',
    body: JSON.stringify(patch)
  });

export const resetGallerySettings = () =>
  apiFetch<{ settings: GallerySettings }>('/api/gallery/settings', {
    method: 'PATCH',
    body: JSON.stringify({ reset: true })
  });
