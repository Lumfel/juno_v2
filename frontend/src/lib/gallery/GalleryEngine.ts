/**
 * Standalone Three.js 3D Art Gallery Engine (plain TypeScript, OUTSIDE Svelte $state).
 *
 * Features:
 * - Active Theme Sync: derives scene bg, fog, floor tint, accent lights, and frame/easel
 *   tones dynamically from any of the 10 Juno themes (including `sill` light mode) when
 *   `atmosphere === 'juno_theme'`, plus curated museum atmosphere presets.
 * - 9 Spatial Layouts:
 *   - 5 classic fabric/architectural modes: ORBIT, PINCH, SOLID, FAN, WARP
 *   - 4 museum layouts: MASP (Lina Bo Bardi glass easels in 75/100/150/210cm tiers + concrete
 *     plinths), LOUVRE (Grand Gallery corridor walls), ORANGERIE (elliptical oval room),
 *     BARNES (symmetrical visual-weight ensemble columns).
 * - Curatorial placement math: 57" / 60" eye-level midline, natural aspect ratio preservation,
 *   anchor-outward visual-weight balance, and uniform edge-to-edge gap spacing.
 * - Excludes `room === 'CLOSET'` items from the 3D scene completely.
 * - Zero floating 3D labels on artworks.
 * - Single-pass default rendering: `reflectRT` is NOT allocated until `raytrace_enabled` is
 *   toggled ON, and is cleanly `.dispose()`d when toggled OFF.
 * - 3-tier THREE.LOD per artwork (LOD 0 near/focused, LOD 1 mid-range, LOD 2 far proxy quad),
 *   shared pooled geometries/materials, frustum culling, 1.5x pixel-ratio cap, 2048px mipmapped
 *   textures with capped anisotropy, and full GPU disposal + `pause()`/`resume()` (0% GPU idle).
 */

import * as THREE from 'three';
import {
  GALLERY_CLOSET_ROOM,
  type GalleryAtmosphere,
  type GalleryItem,
  type GalleryMarbleStyle,
  type GalleryRoom,
  type GallerySettings,
  type GallerySpatialMode
} from '../bridge';
import { deriveGalleryThemePalette, type GalleryThemePalette, type JunoTheme } from '../themes';
import { SWISS_STARTER_ARTWORKS } from './swissArtworks';

export type GalleryFilter = 'ALL' | GalleryRoom;
export type MaspWidthTierCm = 75 | 100 | 150 | 210;

export interface GalleryDisplayArtwork {
  key: string;
  code: string;
  title: string;
  year: string;
  description: string;
  room: GalleryRoom;
  isUser: boolean;
  dbId?: number;
  url?: string;
  width: number;
  height: number;
  tierCm: MaspWidthTierCm;
  draw?: (g: CanvasRenderingContext2D, w: number, h: number) => void;
}

export interface GalleryHudSnapshot {
  artworks: GalleryDisplayArtwork[];
  activeIdx: number;
  focusedIdx: number;
  hoveredIdx: number;
  labelIdx: number;
  mode: GallerySpatialMode;
  filter: GalleryFilter;
}

interface CuratorialSlot {
  pos: THREE.Vector3;
  rot: THREE.Euler;
  scale: number;
  normal: THREE.Vector3;
  hidden: boolean;
}

interface ArtworkPanel {
  idx: number;
  art: GalleryDisplayArtwork;
  panelW: number;
  panelH: number;
  tierCm: MaspWidthTierCm;
  group: THREE.Group;
  lod: THREE.LOD;
  // LOD 0 (Near / Focused)
  lod0Group: THREE.Group;
  lod0CanvasMesh: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshStandardMaterial>;
  lod0SolidBacking: THREE.Mesh;
  lod0FrameGroup: THREE.Group;
  lod0MaspGroup: THREE.Group;
  lod0GlassPane: THREE.Mesh;
  lod0GlassEdges: THREE.LineSegments;
  lod0Plinth: THREE.Mesh;
  lod0ClampL: THREE.Mesh;
  lod0ClampR: THREE.Mesh;
  // LOD 1 (Mid-range: simplified frame/plinth, no wireframes/sub-bevels)
  lod1Group: THREE.Group;
  lod1CanvasMesh: THREE.Mesh;
  lod1SimpleFrame: THREE.Mesh;
  lod1MaspGlass: THREE.Mesh;
  lod1MaspPlinth: THREE.Mesh;
  // LOD 2 (Far: single low-poly textured quad proxy only)
  lod2Group: THREE.Group;
  lod2ProxyMesh: THREE.Mesh;
  // Per-panel owned GPU resources (disposed on rebuild/unmount)
  clothGeo: THREE.PlaneGeometry;
  canvasMat: THREE.MeshStandardMaterial;
  proxyMat: THREE.MeshBasicMaterial;
  texture: THREE.Texture;
  basePos: Float32Array;
  // Motion & cloth state
  activeLodLevel: 0 | 1 | 2;
  targetPos: THREE.Vector3;
  targetRot: THREE.Euler;
  targetScale: number;
  currentScale: number;
  slotNormal: THREE.Vector3;
  rippleX: number;
  rippleY: number;
  rippleAmp: number;
  ripplePhase: number;
  unfurlWave: number;
}

const FLOOR_Y = -1.62;
const INCH_TO_METERS = 0.0254;
const PLANE_W = 1.65;
const PLANE_H = 2.2;
const SEG_X = 20;
const SEG_Y = 28;
const SOLID_DEPTH = 0.075;
const MAX_UPLOAD_TEX = 2048;
const LOD1_DISTANCE = 8.5;
const LOD2_DISTANCE = 18.0;
const UNIFORM_GAP = 0.82;
const MASP_PLINTH_H = 0.38;

const MUSEUM_MODES: ReadonlySet<GallerySpatialMode> = new Set([
  'MASP',
  'LOUVRE',
  'ORANGERIE',
  'BARNES'
]);

const RIGID_MODES: ReadonlySet<GallerySpatialMode> = new Set([
  'SOLID',
  'MASP',
  'LOUVRE',
  'ORANGERIE',
  'BARNES'
]);

export function resolveMaspTierCm(imgW: number, imgH: number): MaspWidthTierCm {
  const aspect = imgW / Math.max(1, imgH);
  if (aspect >= 1.6) return 210;
  if (aspect >= 1.12) return 150;
  if (aspect >= 0.72) return 100;
  return 75;
}

export function computePanelDimensions(
  imgW: number,
  imgH: number,
  mode?: GallerySpatialMode
): { w: number; h: number } {
  const aspect = imgW / Math.max(1, imgH);

  if (mode === 'MASP') {
    const tierM = resolveMaspTierCm(imgW, imgH) / 100;
    const maxW = tierM * 0.94;
    const maxH = 1.98;
    let w = maxW;
    let h = w / aspect;
    if (h > maxH) {
      h = maxH;
      w = h * aspect;
    }
    return { w, h };
  }

  const maxW = 2.65;
  const maxH = 2.28;
  let w: number;
  let h: number;
  if (aspect >= 1) {
    w = Math.min(maxW, 2.05 * Math.sqrt(aspect));
    h = w / aspect;
    if (h > maxH) {
      h = maxH;
      w = h * aspect;
    }
  } else {
    h = Math.min(maxH, 2.05 / Math.pow(aspect, 0.18));
    w = h * aspect;
    if (w > maxW) {
      w = maxW;
      h = w / aspect;
    }
  }
  return { w, h };
}

/**
 * Anchor-outward visual-weight sorting: places the heaviest works in the center
 * and alternates lighter pieces symmetrically outward [..., L2, L1, ANCHOR, R1, R2, ...].
 */
function orderAnchorOutward<T>(items: T[], getWeight: (item: T) => number): T[] {
  if (items.length <= 2) return [...items];
  const sorted = [...items].sort((a, b) => getWeight(b) - getWeight(a));
  const left: T[] = [];
  const right: T[] = [];
  const center = sorted[0];
  for (let i = 1; i < sorted.length; i++) {
    if (i % 2 === 1) {
      right.push(sorted[i]);
    } else {
      left.unshift(sorted[i]);
    }
  }
  return [...left, center, ...right];
}

const PRESET_PALETTES: Record<Exclude<GalleryAtmosphere, 'juno_theme' | 'match_theme'>, GalleryThemePalette> = {
  swiss_white: {
    bg: '#FAFAFA',
    fog: '#FAFAFA',
    floorTint: '#F5F5F2',
    floorTintMix: 0.0,
    ambientColor: '#FFFFFF',
    ambientIntensity: 0.92,
    keyColor: '#FFFDF8',
    keyIntensity: 0.48,
    rimColor: '#EEF2F8',
    rimIntensity: 0.24,
    frameColor: '#1E1F22',
    backingColor: '#EAEAE5',
    plinthColor: '#B8B6AE',
    glassTint: '#D8ECEC',
    glassEdge: '#8CA8AA',
    wallColor: '#F3F3EF',
    isDark: false
  },
  museum_warm: {
    bg: '#F2ECE1',
    fog: '#F2ECE1',
    floorTint: '#E9E1D2',
    floorTintMix: 0.42,
    ambientColor: '#FFF8ED',
    ambientIntensity: 0.9,
    keyColor: '#FFF1D6',
    keyIntensity: 0.56,
    rimColor: '#DEC9AA',
    rimIntensity: 0.28,
    frameColor: '#3B2F24',
    backingColor: '#DFD6C7',
    plinthColor: '#AEA391',
    glassTint: '#DCE8E2',
    glassEdge: '#A39A88',
    wallColor: '#ECE4D6',
    isDark: false
  },
  louvre_stone: {
    bg: '#E4DFD5',
    fog: '#E4DFD5',
    floorTint: '#D9D3C7',
    floorTintMix: 0.46,
    ambientColor: '#FAF7F0',
    ambientIntensity: 0.88,
    keyColor: '#FFF8EA',
    keyIntensity: 0.54,
    rimColor: '#D6D0C2',
    rimIntensity: 0.26,
    frameColor: '#4A3D28',
    backingColor: '#D4CEC2',
    plinthColor: '#9E978B',
    glassTint: '#D6E4E2',
    glassEdge: '#8E887B',
    wallColor: '#DFD9CE',
    isDark: false
  },
  dark_gallery: {
    bg: '#0E0F12',
    fog: '#0E0F12',
    floorTint: '#16171C',
    floorTintMix: 0.78,
    ambientColor: '#E8ECF2',
    ambientIntensity: 0.82,
    keyColor: '#FFFDF5',
    keyIntensity: 0.62,
    rimColor: '#7B8CA6',
    rimIntensity: 0.34,
    frameColor: '#262830',
    backingColor: '#191B20',
    plinthColor: '#2F323A',
    glassTint: '#A9C8CE',
    glassEdge: '#6E8594',
    wallColor: '#14161B',
    isDark: true
  }
};

export interface GalleryEngineOptions {
  container: HTMLElement;
  initialSettings: GallerySettings;
  initialTheme: JunoTheme;
  onHudChange: (snapshot: GalleryHudSnapshot) => void;
  onInteract?: () => void;
}

export class GalleryEngine {
  private container: HTMLElement;
  private onHudChange: (snapshot: GalleryHudSnapshot) => void;
  private onInteract?: () => void;

  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private renderer: THREE.WebGLRenderer;
  private ambientLight: THREE.AmbientLight;
  private keyLight: THREE.DirectionalLight;
  private rimLight: THREE.DirectionalLight;

  // Planar reflection target is lazily allocated ONLY when raytrace_enabled is true
  private reflectRT: THREE.WebGLRenderTarget | null = null;
  private dummyReflectTex: THREE.DataTexture;
  private reflectCamera: THREE.PerspectiveCamera;
  private textureMatrix = new THREE.Matrix4();
  private biasMatrix = new THREE.Matrix4().set(
    0.5, 0.0, 0.0, 0.5,
    0.0, 0.5, 0.0, 0.5,
    0.0, 0.0, 0.5, 0.5,
    0.0, 0.0, 0.0, 1.0
  );

  private marbleTexture: THREE.CanvasTexture;
  private floorGeo: THREE.PlaneGeometry;
  private floorMaterial: THREE.ShaderMaterial;
  private floorMesh: THREE.Mesh;
  private floorUniforms: {
    uMarbleMap: { value: THREE.Texture };
    uReflectMap: { value: THREE.Texture };
    uTextureMatrix: { value: THREE.Matrix4 };
    uCamPos: { value: THREE.Vector3 };
    uReflectStrength: { value: number };
    uRoughness: { value: number };
    uRaytraceEnabled: { value: number };
    uFloorTint: { value: THREE.Color };
    uFloorTintMix: { value: number };
    uFogColor: { value: THREE.Color };
    uFogNear: { value: number };
    uFogFar: { value: number };
  };

  // Shared pooled geometries (reused across every panel & architectural element)
  private sharedUnitBoxGeo: THREE.BoxGeometry;
  private sharedUnitBoxEdgesGeo: THREE.EdgesGeometry;
  private sharedLowPolyQuadGeo: THREE.PlaneGeometry;

  // Shared pooled materials (full + dimmed buckets for zero per-panel frame/plinth allocation)
  private sharedFrameMat: THREE.MeshStandardMaterial;
  private sharedFrameMatDim: THREE.MeshStandardMaterial;
  private sharedBackingMat: THREE.MeshStandardMaterial;
  private sharedBackingMatDim: THREE.MeshStandardMaterial;
  private sharedPlinthMat: THREE.MeshStandardMaterial;
  private sharedPlinthMatDim: THREE.MeshStandardMaterial;
  private sharedGlassMat: THREE.MeshStandardMaterial;
  private sharedGlassMatDim: THREE.MeshStandardMaterial;
  private sharedGlassEdgeMat: THREE.LineBasicMaterial;
  private sharedGlassEdgeMatDim: THREE.LineBasicMaterial;
  private sharedWallMat: THREE.MeshStandardMaterial;

  private galleryGroup: THREE.Group;
  private architectureGroup: THREE.Group;
  private architectureDisposables: THREE.BufferGeometry[] = [];
  private panels: ArtworkPanel[] = [];
  private artworks: GalleryDisplayArtwork[] = [];
  private museumSlots: CuratorialSlot[] = [];
  private museumBounds = { minWalk: 0, maxWalk: 12, ellipseRx: 7.2, ellipseRz: 5.0 };

  private settings: GallerySettings;
  private junoTheme: JunoTheme;
  private currentPalette: GalleryThemePalette;
  private currentMarbleStyle: GalleryMarbleStyle;
  private modalOpen = false;
  private destroyed = false;
  private externalPaused = false;
  private windowBlurred =
    typeof document !== 'undefined' && typeof document.hasFocus === 'function' ? !document.hasFocus() : false;
  private rafId = 0;
  private lastTime = performance.now();
  private lastDrawTime = 0;
  private readonly IDLE_FRAME_INTERVAL_MS = 33; // ~30 FPS cap when idle
  private viewW = 1;
  private viewH = 1;

  private raycaster = new THREE.Raycaster();
  private mouseNDC = new THREE.Vector2();
  private desiredCamPos = new THREE.Vector3();
  private desiredCamLook = new THREE.Vector3();
  private resizeObserver: ResizeObserver;

  private state = {
    mode: 'ORBIT' as GallerySpatialMode,
    filter: 'ALL' as GalleryFilter,
    focusedIdx: -1,
    hoveredIdx: -1,
    activeTickIdx: 0,
    lastLabelIdx: -2,
    time: 0,
    orbitAngle: 0,
    targetOrbitAngle: 0,
    orbitVel: 0,
    fanAngle: 0,
    targetFanAngle: 0,
    fanVel: 0,
    walkZ: 0,
    targetWalkZ: 0,
    walkVel: 0,
    pinchIntensity: 0,
    solidYaw: 0,
    targetSolidYaw: 0,
    warpTwist: 0.28,
    targetWarpTwist: 0.28,
    pointerNormX: 0,
    pointerNormY: 0,
    parallaxX: 0,
    parallaxY: 0,
    camPos: new THREE.Vector3(0, 0, 0),
    camLook: new THREE.Vector3(0, 0, -5),
    dragging: false,
    dragMoved: false,
    lastX: 0,
    lastY: 0
  };

  constructor(opts: GalleryEngineOptions) {
    this.container = opts.container;
    this.onHudChange = opts.onHudChange;
    this.onInteract = opts.onInteract;
    this.settings = { ...opts.initialSettings, room_names: { ...opts.initialSettings.room_names } };
    this.junoTheme = opts.initialTheme;
    this.state.mode = this.settings.default_mode || 'ORBIT';
    this.currentMarbleStyle = this.settings.marble_style;
    this.currentPalette = this.resolvePalette();

    const rect = this.container.getBoundingClientRect();
    this.viewW = Math.max(300, Math.floor(rect.width || window.innerWidth));
    this.viewH = Math.max(240, Math.floor(rect.height || window.innerHeight));

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(this.currentPalette.bg);
    this.scene.fog = new THREE.Fog(this.currentPalette.fog, 15, 38);

    this.camera = new THREE.PerspectiveCamera(this.settings.base_fov, this.viewW / this.viewH, 0.1, 120);
    this.camera.position.set(0, 0, 0);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.setSize(this.viewW, this.viewH);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.domElement.style.display = 'block';
    this.renderer.domElement.style.width = '100%';
    this.renderer.domElement.style.height = '100%';
    this.container.appendChild(this.renderer.domElement);

    this.ambientLight = new THREE.AmbientLight(
      this.currentPalette.ambientColor,
      this.currentPalette.ambientIntensity
    );
    this.scene.add(this.ambientLight);
    this.keyLight = new THREE.DirectionalLight(
      this.currentPalette.keyColor,
      this.currentPalette.keyIntensity
    );
    this.keyLight.position.set(5, 9, 7);
    this.scene.add(this.keyLight);
    this.rimLight = new THREE.DirectionalLight(
      this.currentPalette.rimColor,
      this.currentPalette.rimIntensity
    );
    this.rimLight.position.set(-6, 2, -6);
    this.scene.add(this.rimLight);

    this.dummyReflectTex = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, THREE.RGBAFormat);
    this.dummyReflectTex.needsUpdate = true;
    this.reflectCamera = new THREE.PerspectiveCamera(
      this.settings.base_fov,
      this.viewW / this.viewH,
      0.1,
      120
    );

    this.marbleTexture = this.createMarbleTexture(this.currentMarbleStyle);

    this.floorUniforms = {
      uMarbleMap: { value: this.marbleTexture },
      uReflectMap: { value: this.dummyReflectTex },
      uTextureMatrix: { value: this.textureMatrix },
      uCamPos: { value: new THREE.Vector3() },
      uReflectStrength: { value: this.settings.reflect_strength / 100 },
      uRoughness: { value: this.settings.marble_roughness / 100 },
      uRaytraceEnabled: { value: this.settings.raytrace_enabled ? 1.0 : 0.0 },
      uFloorTint: { value: new THREE.Color(this.currentPalette.floorTint) },
      uFloorTintMix: { value: this.currentPalette.floorTintMix },
      uFogColor: { value: new THREE.Color(this.currentPalette.fog) },
      uFogNear: { value: 14.0 },
      uFogFar: { value: 37.0 }
    };

    if (this.settings.raytrace_enabled) {
      this.ensureReflectRT();
    }

    this.floorMaterial = new THREE.ShaderMaterial({
      uniforms: this.floorUniforms,
      vertexShader: `
        uniform mat4 uTextureMatrix;
        varying vec2 vUv;
        varying vec3 vWorldPos;
        varying vec4 vReflectClip;

        void main() {
          vUv = uv * 18.0;
          vec4 worldPos = modelMatrix * vec4(position, 1.0);
          vWorldPos = worldPos.xyz;
          vReflectClip = uTextureMatrix * worldPos;
          gl_Position = projectionMatrix * viewMatrix * worldPos;
        }
      `,
      fragmentShader: `
        uniform sampler2D uMarbleMap;
        uniform sampler2D uReflectMap;
        uniform vec3 uCamPos;
        uniform float uReflectStrength;
        uniform float uRoughness;
        uniform float uRaytraceEnabled;
        uniform vec3 uFloorTint;
        uniform float uFloorTintMix;
        uniform vec3 uFogColor;
        uniform float uFogNear;
        uniform float uFogFar;

        varying vec2 vUv;
        varying vec3 vWorldPos;
        varying vec4 vReflectClip;

        void main() {
          vec3 rawMarble = texture2D(uMarbleMap, vUv).rgb;
          float lum = dot(rawMarble, vec3(0.299, 0.587, 0.114));
          // Preserve subtle marble veining when synced to Juno theme or museum stone
          vec3 tintedMarble = uFloorTint * (0.86 + lum * 0.28);
          vec3 marble = mix(rawMarble, tintedMarble, uFloorTintMix);

          float lumX = dot(texture2D(uMarbleMap, vUv + vec2(0.004, 0.0)).rgb, vec3(0.299, 0.587, 0.114));
          float lumY = dot(texture2D(uMarbleMap, vUv + vec2(0.0, 0.004)).rgb, vec3(0.299, 0.587, 0.114));
          vec2 veinPerturb = vec2(lum - lumX, lum - lumY) * (0.012 + uRoughness * 0.018);

          vec3 V = normalize(uCamPos - vWorldPos);
          vec3 N = normalize(vec3(veinPerturb.x * 2.5, 1.0, veinPerturb.y * 2.5));
          float NdotV = clamp(dot(N, V), 0.0, 1.0);
          float fresnel = 0.16 + 0.84 * pow(1.0 - NdotV, 3.4);

          vec3 finalColor = marble;

          if (uRaytraceEnabled > 0.5) {
            vec2 projUV = vReflectClip.xy / max(0.0001, vReflectClip.w);
            projUV += veinPerturb;

            float blur = uRoughness * 0.011;
            vec3 refl = texture2D(uReflectMap, clamp(projUV, 0.002, 0.998)).rgb * 0.28;
            refl += texture2D(uReflectMap, clamp(projUV + vec2( blur,  blur), 0.002, 0.998)).rgb * 0.11;
            refl += texture2D(uReflectMap, clamp(projUV + vec2(-blur,  blur), 0.002, 0.998)).rgb * 0.11;
            refl += texture2D(uReflectMap, clamp(projUV + vec2( blur, -blur), 0.002, 0.998)).rgb * 0.11;
            refl += texture2D(uReflectMap, clamp(projUV + vec2(-blur, -blur), 0.002, 0.998)).rgb * 0.11;
            refl += texture2D(uReflectMap, clamp(projUV + vec2( blur * 1.4, 0.0), 0.002, 0.998)).rgb * 0.07;
            refl += texture2D(uReflectMap, clamp(projUV + vec2(-blur * 1.4, 0.0), 0.002, 0.998)).rgb * 0.07;
            refl += texture2D(uReflectMap, clamp(projUV + vec2(0.0,  blur * 1.4), 0.002, 0.998)).rgb * 0.07;
            refl += texture2D(uReflectMap, clamp(projUV + vec2(0.0, -blur * 1.4), 0.002, 0.998)).rgb * 0.07;

            refl = pow(max(refl, vec3(0.0)), vec3(1.0 / 2.05));
            float blendAmt = clamp(fresnel * uReflectStrength * 1.25, 0.0, 0.92);
            finalColor = mix(marble, refl, blendAmt);
          }

          vec3 L = normalize(vec3(5.0, 9.0, 7.0));
          vec3 H = normalize(L + V);
          float specPow = mix(96.0, 14.0, uRoughness);
          float spec = pow(max(dot(N, H), 0.0), specPow) * (0.14 * (1.0 - uRoughness * 0.65));
          finalColor += vec3(spec);

          float dist = length(uCamPos - vWorldPos);
          float fogFactor = smoothstep(uFogNear, uFogFar, dist);
          finalColor = mix(finalColor, uFogColor, fogFactor);

          gl_FragColor = vec4(finalColor, 1.0);
        }
      `
    });

    this.floorGeo = new THREE.PlaneGeometry(140, 140);
    this.floorMesh = new THREE.Mesh(this.floorGeo, this.floorMaterial);
    this.floorMesh.rotation.x = -Math.PI * 0.5;
    this.floorMesh.position.y = FLOOR_Y;
    this.floorMesh.visible = this.settings.floor_visible;
    this.floorMesh.frustumCulled = true;
    this.scene.add(this.floorMesh);

    // Initialize shared pooled geometries & materials
    this.sharedUnitBoxGeo = new THREE.BoxGeometry(1, 1, 1);
    this.sharedUnitBoxEdgesGeo = new THREE.EdgesGeometry(this.sharedUnitBoxGeo);
    this.sharedLowPolyQuadGeo = new THREE.PlaneGeometry(1, 1, 1, 1);

    this.sharedFrameMat = new THREE.MeshStandardMaterial({
      color: this.currentPalette.frameColor,
      roughness: 0.62,
      metalness: 0.14
    });
    this.sharedFrameMatDim = new THREE.MeshStandardMaterial({
      color: this.currentPalette.frameColor,
      roughness: 0.62,
      metalness: 0.14,
      transparent: true,
      opacity: 0.28
    });
    this.sharedBackingMat = new THREE.MeshStandardMaterial({
      color: this.currentPalette.backingColor,
      roughness: 0.88,
      metalness: 0.02
    });
    this.sharedBackingMatDim = new THREE.MeshStandardMaterial({
      color: this.currentPalette.backingColor,
      roughness: 0.88,
      metalness: 0.02,
      transparent: true,
      opacity: 0.25
    });
    this.sharedPlinthMat = new THREE.MeshStandardMaterial({
      color: this.currentPalette.plinthColor,
      roughness: 0.92,
      metalness: 0.04
    });
    this.sharedPlinthMatDim = new THREE.MeshStandardMaterial({
      color: this.currentPalette.plinthColor,
      roughness: 0.92,
      metalness: 0.04,
      transparent: true,
      opacity: 0.3
    });
    this.sharedGlassMat = new THREE.MeshStandardMaterial({
      color: this.currentPalette.glassTint,
      roughness: 0.12,
      metalness: 0.12,
      transparent: true,
      opacity: 0.24,
      depthWrite: false
    });
    this.sharedGlassMatDim = new THREE.MeshStandardMaterial({
      color: this.currentPalette.glassTint,
      roughness: 0.12,
      metalness: 0.12,
      transparent: true,
      opacity: 0.09,
      depthWrite: false
    });
    this.sharedGlassEdgeMat = new THREE.LineBasicMaterial({
      color: this.currentPalette.glassEdge,
      transparent: true,
      opacity: 0.55
    });
    this.sharedGlassEdgeMatDim = new THREE.LineBasicMaterial({
      color: this.currentPalette.glassEdge,
      transparent: true,
      opacity: 0.16
    });
    this.sharedWallMat = new THREE.MeshStandardMaterial({
      color: this.currentPalette.wallColor,
      roughness: 0.94,
      metalness: 0.01,
      side: THREE.DoubleSide
    });

    this.architectureGroup = new THREE.Group();
    this.scene.add(this.architectureGroup);

    this.galleryGroup = new THREE.Group();
    this.scene.add(this.galleryGroup);

    this.bindEvents();
    this.resizeObserver = new ResizeObserver(() => this.handleResize());
    this.resizeObserver.observe(this.container);
    this.startLoop();
  }

  /**
   * Deprecated no-op: floating 3D labels on artworks are permanently disabled
   * to keep canvases/frames clean. Artwork details appear in the focused placard UI.
   */
  setFloatingLabelEl(_el: HTMLElement | null): void {
    // Intentionally empty — zero floating 3D labels.
  }

  setModalOpen(open: boolean): void {
    this.modalOpen = open;
  }

  private resolvePalette(): GalleryThemePalette {
    const atm = this.settings.atmosphere;
    if (atm === 'juno_theme' || atm === 'match_theme') {
      return deriveGalleryThemePalette(this.junoTheme);
    }
    return PRESET_PALETTES[atm] ?? deriveGalleryThemePalette(this.junoTheme);
  }

  private getMidlineY(): number {
    const inches = this.settings.midline_inches === 60 ? 60 : 57;
    return FLOOR_Y + inches * INCH_TO_METERS;
  }

  private getSafeCenterY(panelH: number, isMasp: boolean): number {
    const midlineY = this.getMidlineY();
    const minBottom = FLOOR_Y + (isMasp ? MASP_PLINTH_H + 0.14 : 0.24);
    return Math.max(midlineY, minBottom + panelH * 0.5);
  }

  private getReflectRTSize(): { w: number; h: number } {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    return {
      w: Math.max(256, Math.floor(this.viewW * dpr * 0.55)),
      h: Math.max(256, Math.floor(this.viewH * dpr * 0.55))
    };
  }

  private ensureReflectRT(): void {
    if (this.reflectRT || this.destroyed) return;
    const rtSize = this.getReflectRTSize();
    this.reflectRT = new THREE.WebGLRenderTarget(rtSize.w, rtSize.h, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      format: THREE.RGBAFormat
    });
    this.floorUniforms.uReflectMap.value = this.reflectRT.texture;
  }

  private releaseReflectRT(): void {
    if (!this.reflectRT) return;
    this.floorUniforms.uReflectMap.value = this.dummyReflectTex;
    this.reflectRT.dispose();
    this.reflectRT = null;
  }

  private createMarbleTexture(style: GalleryMarbleStyle): THREE.CanvasTexture {
    const size = 1024;
    const c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    const g = c.getContext('2d')!;

    const palettes: Record<
      GalleryMarbleStyle,
      { base: string; cloud: string; veinPrimary: string; veinFine: string; gold: string; seam: string }
    > = {
      CARRARA: {
        base: '#F5F5F2',
        cloud: 'rgba(225, 224, 218, 0.35)',
        veinPrimary: 'rgba(130, 132, 136, 0.22)',
        veinFine: 'rgba(95, 98, 102, 0.14)',
        gold: 'rgba(196, 154, 108, 0.08)',
        seam: 'rgba(17, 17, 17, 0.045)'
      },
      TRAVERTINE: {
        base: '#EDEAE2',
        cloud: 'rgba(208, 200, 186, 0.38)',
        veinPrimary: 'rgba(154, 138, 114, 0.22)',
        veinFine: 'rgba(122, 106, 86, 0.15)',
        gold: 'rgba(196, 154, 108, 0.12)',
        seam: 'rgba(60, 50, 38, 0.055)'
      },
      NERO: {
        base: '#191A1C',
        cloud: 'rgba(42, 44, 48, 0.45)',
        veinPrimary: 'rgba(232, 230, 224, 0.24)',
        veinFine: 'rgba(255, 255, 255, 0.14)',
        gold: 'rgba(196, 154, 108, 0.16)',
        seam: 'rgba(255, 255, 255, 0.05)'
      }
    };

    const pal = palettes[style] || palettes.CARRARA;
    g.fillStyle = pal.base;
    g.fillRect(0, 0, size, size);

    let seed = style === 'NERO' ? 91 : style === 'TRAVERTINE' ? 47 : 19;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    for (let i = 0; i < 28; i++) {
      const cx = rand() * size;
      const cy = rand() * size;
      const rad = 120 + rand() * 280;
      const grad = g.createRadialGradient(cx, cy, 8, cx, cy, rad);
      grad.addColorStop(0, pal.cloud);
      grad.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = grad;
      g.fillRect(0, 0, size, size);
    }

    const drawVein = (color: string, width: number, count: number) => {
      g.strokeStyle = color;
      g.lineCap = 'round';
      for (let v = 0; v < count; v++) {
        g.lineWidth = width * (0.45 + rand() * 1.15);
        let x = rand() * size;
        let y = rand() * size;
        let angle = (rand() - 0.5) * 0.9 + 0.55;
        g.beginPath();
        g.moveTo(x, y);
        for (let s = 0; s < 42; s++) {
          angle += (rand() - 0.5) * 0.42;
          x += Math.cos(angle) * 26;
          y += Math.sin(angle) * 26;
          g.lineTo(x, y);
        }
        g.stroke();
      }
    };

    drawVein(pal.veinPrimary, 6.5, 16);
    drawVein(pal.veinFine, 1.8, 34);
    drawVein(pal.gold, 2.2, 10);

    g.strokeStyle = pal.seam;
    g.lineWidth = 1.5;
    g.beginPath();
    g.moveTo(size * 0.5, 0);
    g.lineTo(size * 0.5, size);
    g.moveTo(0, size * 0.5);
    g.lineTo(size, size * 0.5);
    g.stroke();

    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(18, 18);
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.anisotropy = Math.min(4, this.renderer.capabilities.getMaxAnisotropy());
    tex.needsUpdate = true;
    return tex;
  }

  private createProceduralTexture(
    drawFn: (g: CanvasRenderingContext2D, w: number, h: number) => void
  ): THREE.CanvasTexture {
    const c = document.createElement('canvas');
    c.width = 768;
    c.height = 1024;
    const g = c.getContext('2d')!;
    drawFn(g, c.width, c.height);

    const tex = new THREE.CanvasTexture(c);
    tex.generateMipmaps = true;
    tex.anisotropy = Math.min(4, this.renderer.capabilities.getMaxAnisotropy());
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  }

  private createImageTexture(img: HTMLImageElement): THREE.CanvasTexture {
    const maxTex = Math.min(MAX_UPLOAD_TEX, this.renderer.capabilities.maxTextureSize || MAX_UPLOAD_TEX);
    let tw = img.naturalWidth || 1024;
    let th = img.naturalHeight || 1024;
    if (tw > maxTex || th > maxTex) {
      const scale = maxTex / Math.max(tw, th);
      tw = Math.max(1, Math.round(tw * scale));
      th = Math.max(1, Math.round(th * scale));
    }

    const c = document.createElement('canvas');
    c.width = tw;
    c.height = th;
    const g = c.getContext('2d')!;
    g.imageSmoothingEnabled = true;
    g.imageSmoothingQuality = 'high';
    g.drawImage(img, 0, 0, tw, th);

    const tex = new THREE.CanvasTexture(c);
    tex.generateMipmaps = true;
    tex.anisotropy = Math.min(4, this.renderer.capabilities.getMaxAnisotropy());
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  }

  private createPlaceholderTexture(title: string): THREE.CanvasTexture {
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 256;
    const g = c.getContext('2d')!;
    g.fillStyle = '#EAEAE4';
    g.fillRect(0, 0, 256, 256);
    g.fillStyle = '#888888';
    g.font = '600 12px system-ui, sans-serif';
    g.textAlign = 'center';
    g.fillText(title.slice(0, 18), 128, 128);
    const tex = new THREE.CanvasTexture(c);
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  private disposePanel(panel: ArtworkPanel): void {
    this.galleryGroup.remove(panel.group);
    panel.clothGeo.dispose();
    panel.canvasMat.dispose();
    panel.proxyMat.dispose();
    panel.texture.dispose();
  }

  private disposeArchitecture(): void {
    while (this.architectureGroup.children.length > 0) {
      this.architectureGroup.remove(this.architectureGroup.children[0]);
    }
    for (const geo of this.architectureDisposables) {
      geo.dispose();
    }
    this.architectureDisposables = [];
  }

  /**
   * Build a 3-tier THREE.LOD artwork node sharing pooled frame/plinth/glass geometries & materials:
   * - LOD 0 (Near / Focused): full framed canvas, MASP glass pane + edge wireframe + concrete plinth + clamps.
   * - LOD 1 (Mid-range): simplified flat canvas + single-box frame / simplified glass+plinth (no wireframes/bevels).
   * - LOD 2 (Far): single low-poly textured quad proxy ONLY (zero frame/glass/plinth sub-meshes).
   */
  private buildPanel(
    art: GalleryDisplayArtwork,
    idx: number,
    texture: THREE.Texture,
    panelW: number,
    panelH: number
  ): ArtworkPanel {
    const group = new THREE.Group();
    group.frustumCulled = true;

    const lod = new THREE.LOD();
    lod.autoUpdate = false;
    lod.frustumCulled = true;

    const clothGeo = new THREE.PlaneGeometry(panelW, panelH, SEG_X, SEG_Y);
    const basePos = new Float32Array(clothGeo.attributes.position.array);

    const canvasMat = new THREE.MeshStandardMaterial({
      map: texture,
      side: THREE.DoubleSide,
      roughness: 0.78,
      metalness: 0.02,
      transparent: true,
      opacity: 1
    });

    const proxyMat = new THREE.MeshBasicMaterial({
      map: texture,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 1
    });

    // ---- LOD 0: Near / Focused ----
    const lod0Group = new THREE.Group();
    lod0Group.frustumCulled = true;

    const lod0CanvasMesh = new THREE.Mesh(clothGeo, canvasMat);
    lod0CanvasMesh.userData.panelIndex = idx;
    lod0CanvasMesh.frustumCulled = true;
    lod0Group.add(lod0CanvasMesh);

    // SOLID mode backing slab (uses shared unit box)
    const lod0SolidBacking = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedBackingMat);
    lod0SolidBacking.scale.set(panelW, panelH, SOLID_DEPTH);
    lod0SolidBacking.position.set(0, 0, -SOLID_DEPTH * 0.5 - 0.004);
    lod0SolidBacking.visible = false;
    lod0SolidBacking.userData.panelIndex = idx;
    lod0SolidBacking.frustumCulled = true;
    lod0Group.add(lod0SolidBacking);

    // Architectural 4-rail museum frame + recessed backing (LOUVRE / ORANGERIE / BARNES)
    const lod0FrameGroup = new THREE.Group();
    lod0FrameGroup.visible = false;
    lod0FrameGroup.frustumCulled = true;
    const frameThick = 0.048;
    const frameDepth = 0.068;

    const fTop = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    fTop.scale.set(panelW + frameThick * 2, frameThick, frameDepth);
    fTop.position.set(0, panelH * 0.5 + frameThick * 0.5, -frameDepth * 0.35);
    fTop.frustumCulled = true;

    const fBot = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    fBot.scale.set(panelW + frameThick * 2, frameThick, frameDepth);
    fBot.position.set(0, -panelH * 0.5 - frameThick * 0.5, -frameDepth * 0.35);
    fBot.frustumCulled = true;

    const fLeft = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    fLeft.scale.set(frameThick, panelH, frameDepth);
    fLeft.position.set(-panelW * 0.5 - frameThick * 0.5, 0, -frameDepth * 0.35);
    fLeft.frustumCulled = true;

    const fRight = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    fRight.scale.set(frameThick, panelH, frameDepth);
    fRight.position.set(panelW * 0.5 + frameThick * 0.5, 0, -frameDepth * 0.35);
    fRight.frustumCulled = true;

    const fBack = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedBackingMat);
    fBack.scale.set(panelW + frameThick, panelH + frameThick, 0.028);
    fBack.position.set(0, 0, -0.022);
    fBack.frustumCulled = true;

    lod0FrameGroup.add(fTop, fBot, fLeft, fRight, fBack);
    lod0Group.add(lod0FrameGroup);

    // MASP Lina Bo Bardi glass easel + edge wireframe + chamfered concrete plinth + steel clamps
    const lod0MaspGroup = new THREE.Group();
    lod0MaspGroup.visible = false;
    lod0MaspGroup.frustumCulled = true;

    const lod0GlassPane = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedGlassMat);
    lod0GlassPane.frustumCulled = true;

    const lod0GlassEdges = new THREE.LineSegments(this.sharedUnitBoxEdgesGeo, this.sharedGlassEdgeMat);
    lod0GlassEdges.frustumCulled = true;

    const lod0Plinth = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedPlinthMat);
    lod0Plinth.frustumCulled = true;

    const lod0ClampL = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    lod0ClampL.frustumCulled = true;

    const lod0ClampR = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    lod0ClampR.frustumCulled = true;

    lod0MaspGroup.add(lod0GlassPane, lod0GlassEdges, lod0Plinth, lod0ClampL, lod0ClampR);
    lod0Group.add(lod0MaspGroup);

    // ---- LOD 1: Mid-range (simplified frame / plinth, no glass edges or sub-bevels) ----
    const lod1Group = new THREE.Group();
    lod1Group.frustumCulled = true;

    const lod1CanvasMesh = new THREE.Mesh(this.sharedLowPolyQuadGeo, canvasMat);
    lod1CanvasMesh.scale.set(panelW, panelH, 1);
    lod1CanvasMesh.userData.panelIndex = idx;
    lod1CanvasMesh.frustumCulled = true;
    lod1Group.add(lod1CanvasMesh);

    const lod1SimpleFrame = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedFrameMat);
    lod1SimpleFrame.scale.set(panelW + 0.06, panelH + 0.06, 0.045);
    lod1SimpleFrame.position.set(0, 0, -0.028);
    lod1SimpleFrame.visible = false;
    lod1SimpleFrame.frustumCulled = true;
    lod1Group.add(lod1SimpleFrame);

    const lod1MaspGlass = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedGlassMat);
    lod1MaspGlass.visible = false;
    lod1MaspGlass.frustumCulled = true;
    lod1Group.add(lod1MaspGlass);

    const lod1MaspPlinth = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedPlinthMat);
    lod1MaspPlinth.visible = false;
    lod1MaspPlinth.frustumCulled = true;
    lod1Group.add(lod1MaspPlinth);

    // ---- LOD 2: Far (single low-poly textured quad proxy ONLY) ----
    const lod2Group = new THREE.Group();
    lod2Group.frustumCulled = true;

    const lod2ProxyMesh = new THREE.Mesh(this.sharedLowPolyQuadGeo, proxyMat);
    lod2ProxyMesh.scale.set(panelW, panelH, 1);
    lod2ProxyMesh.userData.panelIndex = idx;
    lod2ProxyMesh.frustumCulled = true;
    lod2Group.add(lod2ProxyMesh);

    lod.addLevel(lod0Group, 0);
    lod.addLevel(lod1Group, LOD1_DISTANCE);
    lod.addLevel(lod2Group, LOD2_DISTANCE);

    group.add(lod);
    this.galleryGroup.add(group);

    const panel: ArtworkPanel = {
      idx,
      art,
      panelW,
      panelH,
      tierCm: art.tierCm,
      group,
      lod,
      lod0Group,
      lod0CanvasMesh,
      lod0SolidBacking,
      lod0FrameGroup,
      lod0MaspGroup,
      lod0GlassPane,
      lod0GlassEdges,
      lod0Plinth,
      lod0ClampL,
      lod0ClampR,
      lod1Group,
      lod1CanvasMesh,
      lod1SimpleFrame,
      lod1MaspGlass,
      lod1MaspPlinth,
      lod2Group,
      lod2ProxyMesh,
      clothGeo,
      canvasMat,
      proxyMat,
      texture,
      basePos,
      activeLodLevel: 0,
      targetPos: new THREE.Vector3(),
      targetRot: new THREE.Euler(),
      targetScale: 1,
      currentScale: 1,
      slotNormal: new THREE.Vector3(0, 0, 1),
      rippleX: 0,
      rippleY: 0,
      rippleAmp: 0,
      ripplePhase: 0,
      unfurlWave: 0
    };

    this.configureMaspEaselGeometry(panel, this.getSafeCenterY(panelH, true));
    this.applyPanelModeVisuals(panel);
    return panel;
  }

  /**
   * Position the MASP glass pane, edge wireframe, clamps, and concrete plinth block
   * accurately relative to the artwork's center height so the concrete block always
   * rests flush on `FLOOR_Y`.
   */
  private configureMaspEaselGeometry(
    panel: ArtworkPanel,
    panelCenterY: number,
    panelScale = 1
  ): void {
    const inv = 1 / Math.max(0.1, panelScale);
    const tierWorldW = (panel.tierCm / 100) * 1.32;
    const glassW = Math.max(panel.panelW + 0.14 * inv, tierWorldW * inv);
    const plinthW = Math.max(0.56, Math.min(1.26, tierWorldW * 0.56)) * inv;
    const plinthD = 0.44 * inv;
    const plinthH = MASP_PLINTH_H * inv;

    const floorLocalY = (FLOOR_Y - panelCenterY) * inv;
    const plinthCenterLocalY = floorLocalY + plinthH * 0.5;
    const glassBottomLocalY = floorLocalY + plinthH * 0.72;
    const glassTopLocalY = Math.max(panel.panelH * 0.5 + 0.22 * inv, floorLocalY + 2.48 * inv);
    const glassH = Math.max(1.4 * inv, glassTopLocalY - glassBottomLocalY);
    const glassCenterLocalY = (glassBottomLocalY + glassTopLocalY) * 0.5;
    const zBack = -0.026 * inv;

    // LOD 0: full glass pane + edge wireframe + plinth + steel mount clamps
    panel.lod0GlassPane.scale.set(glassW, glassH, 0.022 * inv);
    panel.lod0GlassPane.position.set(0, glassCenterLocalY, zBack);

    panel.lod0GlassEdges.scale.set(glassW, glassH, 0.024 * inv);
    panel.lod0GlassEdges.position.set(0, glassCenterLocalY, zBack);

    panel.lod0Plinth.scale.set(plinthW, plinthH, plinthD);
    panel.lod0Plinth.position.set(0, plinthCenterLocalY, zBack);

    const clampOffsetX = Math.min(glassW * 0.32, plinthW * 0.36);
    const clampY = floorLocalY + plinthH + 0.035 * inv;
    panel.lod0ClampL.scale.set(0.08 * inv, 0.07 * inv, 0.075 * inv);
    panel.lod0ClampL.position.set(-clampOffsetX, clampY, zBack);
    panel.lod0ClampR.scale.set(0.08 * inv, 0.07 * inv, 0.075 * inv);
    panel.lod0ClampR.position.set(clampOffsetX, clampY, zBack);

    // LOD 1: simplified glass + plinth (omits edge wireframe & steel clamps)
    panel.lod1MaspGlass.scale.set(glassW, glassH, 0.022 * inv);
    panel.lod1MaspGlass.position.set(0, glassCenterLocalY, zBack);

    panel.lod1MaspPlinth.scale.set(plinthW, plinthH, plinthD);
    panel.lod1MaspPlinth.position.set(0, plinthCenterLocalY, zBack);
  }

  private applyPanelModeVisuals(panel: ArtworkPanel): void {
    const mode = this.state.mode;
    const isSolid = mode === 'SOLID';
    const isMasp = mode === 'MASP';
    const isFramedMuseum = mode === 'LOUVRE' || mode === 'ORANGERIE' || mode === 'BARNES';

    panel.lod0SolidBacking.visible = isSolid;
    panel.lod0FrameGroup.visible = isFramedMuseum;
    panel.lod0MaspGroup.visible = isMasp;

    panel.lod1SimpleFrame.visible = isSolid || isFramedMuseum;
    panel.lod1MaspGlass.visible = isMasp;
    panel.lod1MaspPlinth.visible = isMasp;
  }

  private setPanelDimmedMaterials(panel: ArtworkPanel, dimmed: boolean): void {
    const frameMat = dimmed ? this.sharedFrameMatDim : this.sharedFrameMat;
    const backingMat = dimmed ? this.sharedBackingMatDim : this.sharedBackingMat;
    const plinthMat = dimmed ? this.sharedPlinthMatDim : this.sharedPlinthMat;
    const glassMat = dimmed ? this.sharedGlassMatDim : this.sharedGlassMat;
    const edgeMat = dimmed ? this.sharedGlassEdgeMatDim : this.sharedGlassEdgeMat;

    panel.lod0SolidBacking.material = backingMat;
    for (let i = 0; i < 4; i++) {
      (panel.lod0FrameGroup.children[i] as THREE.Mesh).material = frameMat;
    }
    (panel.lod0FrameGroup.children[4] as THREE.Mesh).material = backingMat;

    panel.lod0GlassPane.material = glassMat;
    panel.lod0GlassEdges.material = edgeMat;
    panel.lod0Plinth.material = plinthMat;
    panel.lod0ClampL.material = frameMat;
    panel.lod0ClampR.material = frameMat;

    panel.lod1SimpleFrame.material = frameMat;
    panel.lod1MaspGlass.material = glassMat;
    panel.lod1MaspPlinth.material = plinthMat;
  }

  /**
   * Recompute curatorial placement slots and architectural walls for the 4 museum layouts
   * (MASP, LOUVRE, ORANGERIE, BARNES), preserving 57"/60" midline, visual-weight balance,
   * and uniform gap spacing.
   */
  private rebuildMuseumLayout(): void {
    this.disposeArchitecture();
    const mode = this.state.mode;
    const count = this.panels.length;
    this.museumSlots = new Array<CuratorialSlot>(count);

    for (let i = 0; i < count; i++) {
      this.applyPanelModeVisuals(this.panels[i]);
      this.museumSlots[i] = {
        pos: new THREE.Vector3(0, this.getMidlineY(), -6),
        rot: new THREE.Euler(0, 0, 0),
        scale: 1,
        normal: new THREE.Vector3(0, 0, 1),
        hidden: false
      };
    }

    if (!MUSEUM_MODES.has(mode) || count === 0) return;

    const visiblePanels = this.panels.filter(
      (p) => this.state.filter === 'ALL' || p.art.room === this.state.filter
    );
    const hiddenPanels = this.panels.filter(
      (p) => this.state.filter !== 'ALL' && p.art.room !== this.state.filter
    );

    for (const hp of hiddenPanels) {
      this.museumSlots[hp.idx] = {
        pos: new THREE.Vector3(0, -14, -40),
        rot: new THREE.Euler(0, 0, 0),
        scale: 0.01,
        normal: new THREE.Vector3(0, 0, 1),
        hidden: true
      };
    }

    if (visiblePanels.length === 0) return;

    const getWeight = (p: ArtworkPanel) => p.panelW * p.panelH;

    if (mode === 'MASP') {
      // Lina Bo Bardi open-plan "crystal forest": staggered architectural easel rows
      const colsPerRow = visiblePanels.length <= 4 ? visiblePanels.length : Math.min(4, Math.max(2, Math.ceil(Math.sqrt(visiblePanels.length))));
      const rowSpacing = 4.6;
      const easelGap = 1.05;
      const ordered = orderAnchorOutward(visiblePanels, getWeight);

      const rows: ArtworkPanel[][] = [];
      for (let i = 0; i < ordered.length; i += colsPerRow) {
        rows.push(ordered.slice(i, i + colsPerRow));
      }

      let maxDepth = 4;
      rows.forEach((rowPanels, rIdx) => {
        const balancedRow = orderAnchorOutward(rowPanels, getWeight);
        const easelWidths = balancedRow.map((p) => (p.tierCm / 100) * 1.32);
        const totalW =
          easelWidths.reduce((sum, w) => sum + w, 0) + easelGap * Math.max(0, balancedRow.length - 1);
        const staggerX = rIdx % 2 === 1 ? 0.55 : 0;
        let cursorX = -totalW * 0.5 + staggerX;
        const z = -4.2 - rIdx * rowSpacing;
        maxDepth = Math.max(maxDepth, -z);

        balancedRow.forEach((p, cIdx) => {
          const ew = easelWidths[cIdx];
          const cx = cursorX + ew * 0.5;
          cursorX += ew + easelGap;
          const fitScale = Math.min(1, (ew - 0.16) / Math.max(0.1, p.panelW), 1.98 / Math.max(0.1, p.panelH));
          const cy = this.getSafeCenterY(p.panelH * fitScale, true);
          this.configureMaspEaselGeometry(p, cy, fitScale);
          this.museumSlots[p.idx] = {
            pos: new THREE.Vector3(cx, cy, z),
            rot: new THREE.Euler(0, 0, 0),
            scale: fitScale,
            normal: new THREE.Vector3(0, 0, 1),
            hidden: false
          };
        });
      });

      this.museumBounds = {
        minWalk: -1.5,
        maxWalk: Math.max(4, maxDepth - 1.5),
        ellipseRx: 7.2,
        ellipseRz: 5.0
      };
      return;
    }

    if (mode === 'LOUVRE') {
      // Grand Gallery bilateral corridor walls with uniform edge-to-edge gap & anchor-outward balance
      const wallX = 3.55;
      const leftRaw: ArtworkPanel[] = [];
      const rightRaw: ArtworkPanel[] = [];
      const byWeight = [...visiblePanels].sort((a, b) => getWeight(b) - getWeight(a));
      byWeight.forEach((p, i) => {
        if (i % 2 === 0) leftRaw.push(p);
        else rightRaw.push(p);
      });

      const leftOrdered = orderAnchorOutward(leftRaw, getWeight);
      const rightOrdered = orderAnchorOutward(rightRaw, getWeight);

      const placeWall = (wallPanels: ArtworkPanel[], side: -1 | 1): number => {
        let cursorZ = -3.0;
        for (const p of wallPanels) {
          const z = cursorZ - p.panelW * 0.5;
          cursorZ -= p.panelW + UNIFORM_GAP;
          const cy = this.getSafeCenterY(p.panelH, false);
          this.museumSlots[p.idx] = {
            pos: new THREE.Vector3(side * (wallX - 0.08), cy, z),
            rot: new THREE.Euler(0, -side * Math.PI * 0.5, 0),
            scale: 1,
            normal: new THREE.Vector3(-side, 0, 0),
            hidden: false
          };
        }
        return Math.abs(cursorZ);
      };

      const leftLen = placeWall(leftOrdered, -1);
      const rightLen = placeWall(rightOrdered, 1);
      const corridorLen = Math.max(14, leftLen, rightLen) + 6;

      // Build clean Louvre corridor walls & baseboards (pooled box geometry)
      const wallH = 4.6;
      const wallCenterY = FLOOR_Y + wallH * 0.5;
      const wallCenterZ = -corridorLen * 0.5 + 1.5;

      for (const side of [-1, 1] as const) {
        const wall = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedWallMat);
        wall.scale.set(0.14, wallH, corridorLen);
        wall.position.set(side * (wallX + 0.07), wallCenterY, wallCenterZ);
        wall.frustumCulled = true;
        this.architectureGroup.add(wall);

        const dado = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedPlinthMat);
        dado.scale.set(0.18, 0.22, corridorLen);
        dado.position.set(side * (wallX + 0.04), FLOOR_Y + 0.11, wallCenterZ);
        dado.frustumCulled = true;
        this.architectureGroup.add(dado);
      }

      this.museumBounds = {
        minWalk: -1.0,
        maxWalk: Math.max(4, Math.max(leftLen, rightLen) - 2.0),
        ellipseRx: 7.2,
        ellipseRz: 5.0
      };
      return;
    }

    if (mode === 'ORANGERIE') {
      // Elliptical oval gallery room with uniform arc gap spacing and inward-facing normals
      const ordered = orderAnchorOutward(visiblePanels, getWeight);
      const totalPerimeter = ordered.reduce((acc, p) => acc + p.panelW + UNIFORM_GAP, 0);
      const minPerimeter = 36;
      const targetPerimeter = Math.max(minPerimeter, totalPerimeter * 1.08);

      // Ramanujan ellipse perimeter approximation for aspect ratio rx : rz = 1.38 : 1
      const ratio = 1.38;
      const rz = Math.max(4.8, targetPerimeter / (Math.PI * (3 * (ratio + 1) - Math.sqrt((3 * ratio + 1) * (ratio + 3)))));
      const rx = rz * ratio;
      this.museumBounds = { minWalk: 0, maxWalk: 0, ellipseRx: rx, ellipseRz: rz };

      // Sample cumulative arc length around ellipse starting at front focal axis (theta = 0 -> (0, -rz))
      const SAMPLES = 360;
      const arcCum = new Float32Array(SAMPLES + 1);
      let prevX = 0;
      let prevZ = -rz;
      for (let s = 1; s <= SAMPLES; s++) {
        const th = (s / SAMPLES) * Math.PI * 2;
        const x = Math.sin(th) * rx;
        const z = -Math.cos(th) * rz;
        arcCum[s] = arcCum[s - 1] + Math.hypot(x - prevX, z - prevZ);
        prevX = x;
        prevZ = z;
      }
      const exactPerim = arcCum[SAMPLES];

      const thetaAtArc = (dist: number): number => {
        const wrapped = ((dist % exactPerim) + exactPerim) % exactPerim;
        let lo = 0;
        let hi = SAMPLES;
        while (lo < hi) {
          const mid = (lo + hi) >> 1;
          if (arcCum[mid] < wrapped) lo = mid + 1;
          else hi = mid;
        }
        const i = Math.max(1, lo);
        const segLen = Math.max(1e-5, arcCum[i] - arcCum[i - 1]);
        const frac = (wrapped - arcCum[i - 1]) / segLen;
        return ((i - 1 + frac) / SAMPLES) * Math.PI * 2;
      };

      const totalWidths = ordered.reduce((acc, p) => acc + p.panelW, 0);
      const uniformArcGap = Math.max(UNIFORM_GAP, (exactPerim - totalWidths) / Math.max(1, ordered.length));
      // Start so the central anchor artwork sits dead-center at theta = 0
      const centerIdx = Math.floor(ordered.length / 2);
      let offsetToCenter = 0;
      for (let i = 0; i < centerIdx; i++) {
        offsetToCenter += ordered[i].panelW * 0.5 + uniformArcGap + ordered[i + 1].panelW * 0.5;
      }

      let curArc = -offsetToCenter;
      ordered.forEach((p, idx) => {
        if (idx > 0) {
          curArc += ordered[idx - 1].panelW * 0.5 + uniformArcGap + p.panelW * 0.5;
        }
        const th = thetaAtArc(curArc);
        const inset = 0.22;
        const x = Math.sin(th) * (rx - inset);
        const z = -Math.cos(th) * (rz - inset);
        // True inward normal of ellipse (x^2/rx^2 + z^2/rz^2 = 1)
        const nx = -Math.sin(th) / rx;
        const nz = Math.cos(th) / rz;
        const nLen = Math.hypot(nx, nz) || 1;
        const normX = nx / nLen;
        const normZ = nz / nLen;
        const yaw = Math.atan2(normX, normZ);
        const cy = this.getSafeCenterY(p.panelH, false);

        this.museumSlots[p.idx] = {
          pos: new THREE.Vector3(x, cy, z),
          rot: new THREE.Euler(0, yaw, 0),
          scale: 1,
          normal: new THREE.Vector3(normX, 0, normZ),
          hidden: false
        };
      });

      // Architectural curved oval wall around the room
      const wallH = 4.4;
      const ovalWallGeo = new THREE.CylinderGeometry(1, 1, wallH, 72, 1, true);
      ovalWallGeo.scale(rx + 0.14, 1, rz + 0.14);
      this.architectureDisposables.push(ovalWallGeo);
      const ovalWall = new THREE.Mesh(ovalWallGeo, this.sharedWallMat);
      ovalWall.position.set(0, FLOOR_Y + wallH * 0.5, 0);
      ovalWall.frustumCulled = true;
      this.architectureGroup.add(ovalWall);
      return;
    }

    if (mode === 'BARNES') {
      // Symmetrical visual-weight ensemble columns grouped into balanced architectural wall bays
      const baySize = 5; // 1 center anchor + 2 left stacked + 2 right stacked per ensemble bay
      const colGap = 0.44;
      const rowGap = 0.34;
      const bayGap = 1.65;
      const wallZ = -5.2;

      const byWeight = [...visiblePanels].sort((a, b) => getWeight(b) - getWeight(a));
      const bayCount = Math.max(1, Math.ceil(byWeight.length / baySize));
      const bays: ArtworkPanel[][] = Array.from({ length: bayCount }, () => []);
      byWeight.forEach((p, i) => {
        bays[i % bayCount].push(p);
      });

      const bayWidths: number[] = [];
      const bayLayouts: Array<Array<{ panel: ArtworkPanel; localX: number; localY: number }>> = [];

      for (const bay of bays) {
        const sorted = [...bay].sort((a, b) => getWeight(b) - getWeight(a));
        const anchor = sorted[0];
        const rest = sorted.slice(1);
        const leftCol: ArtworkPanel[] = [];
        const rightCol: ArtworkPanel[] = [];
        rest.forEach((p, idx) => {
          if (idx % 2 === 0) leftCol.push(p);
          else rightCol.push(p);
        });

        const midY = this.getMidlineY();
        const entries: Array<{ panel: ArtworkPanel; localX: number; localY: number }> = [
          { panel: anchor, localX: 0, localY: this.getSafeCenterY(anchor.panelH, false) }
        ];

        const leftW = leftCol.reduce((m, p) => Math.max(m, p.panelW), 0);
        const rightW = rightCol.reduce((m, p) => Math.max(m, p.panelW), 0);
        const flankHalfW = Math.max(leftW, rightW);

        const placeColumn = (col: ArtworkPanel[], side: -1 | 1) => {
          if (col.length === 0) return;
          const cx = side * (anchor.panelW * 0.5 + colGap + flankHalfW * 0.5);
          if (col.length === 1) {
            entries.push({
              panel: col[0],
              localX: cx,
              localY: this.getSafeCenterY(col[0].panelH, false)
            });
          } else {
            // Stack upper & lower pieces symmetrically around eye-level midline
            const top = col[0];
            const bot = col[1];
            const totalH = top.panelH + rowGap + bot.panelH;
            const minBottom = FLOOR_Y + 0.24;
            const baseCenterY = Math.max(midY, minBottom + totalH * 0.5);
            const botY = baseCenterY - totalH * 0.5 + bot.panelH * 0.5;
            const topY = botY + bot.panelH * 0.5 + rowGap + top.panelH * 0.5;
            entries.push({ panel: top, localX: cx, localY: topY });
            entries.push({ panel: bot, localX: cx, localY: botY });
            // Any overflow pieces go cleanly to an outer wing column
            for (let k = 2; k < col.length; k++) {
              const extra = col[k];
              entries.push({
                panel: extra,
                localX: cx + side * (flankHalfW + colGap),
                localY: this.getSafeCenterY(extra.panelH, false)
              });
            }
          }
        };

        placeColumn(leftCol, -1);
        placeColumn(rightCol, 1);

        const minX = entries.reduce((m, e) => Math.min(m, e.localX - e.panel.panelW * 0.5), 0);
        const maxX = entries.reduce((m, e) => Math.max(m, e.localX + e.panel.panelW * 0.5), 0);
        bayWidths.push(Math.max(anchor.panelW, maxX - minX));
        bayLayouts.push(entries);
      }

      const totalWallW =
        bayWidths.reduce((s, w) => s + w, 0) + bayGap * Math.max(0, bayWidths.length - 1);
      let cursorX = -totalWallW * 0.5;

      bayLayouts.forEach((entries, bIdx) => {
        const bw = bayWidths[bIdx];
        const bayCenterX = cursorX + bw * 0.5;
        cursorX += bw + bayGap;
        for (const e of entries) {
          this.museumSlots[e.panel.idx] = {
            pos: new THREE.Vector3(bayCenterX + e.localX, e.localY, wallZ),
            rot: new THREE.Euler(0, 0, 0),
            scale: 1,
            normal: new THREE.Vector3(0, 0, 1),
            hidden: false
          };
        }
      });

      // Architectural Barnes exhibition wall behind ensemble bays
      const wallH = 5.2;
      const wallSpan = Math.max(14, totalWallW + 5.0);
      const wall = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedWallMat);
      wall.scale.set(wallSpan, wallH, 0.16);
      wall.position.set(0, FLOOR_Y + wallH * 0.5, wallZ - 0.12);
      wall.frustumCulled = true;
      this.architectureGroup.add(wall);

      const baseRail = new THREE.Mesh(this.sharedUnitBoxGeo, this.sharedPlinthMat);
      baseRail.scale.set(wallSpan, 0.22, 0.22);
      baseRail.position.set(0, FLOOR_Y + 0.11, wallZ - 0.08);
      baseRail.frustumCulled = true;
      this.architectureGroup.add(baseRail);

      const halfPan = Math.max(0, totalWallW * 0.5 - 2.0);
      this.museumBounds = {
        minWalk: -halfPan,
        maxWalk: halfPan,
        ellipseRx: 7.2,
        ellipseRz: 5.0
      };
    }
  }

  /**
   * Synchronize the 3D scene with the current user items + `show_samples` flag.
   * Excludes artworks with `room === 'CLOSET'` completely from the 3D scene.
   * Reuses existing textures where possible and disposes removed GPU resources immediately.
   */
  syncCollection(userItems: GalleryItem[], showSamples: boolean, focusUserDbId?: number): void {
    const desired: GalleryDisplayArtwork[] = [];

    if (showSamples) {
      for (const s of SWISS_STARTER_ARTWORKS) {
        desired.push({
          key: `sample-${s.code}`,
          code: s.code,
          title: s.title,
          year: s.year,
          description: '',
          room: s.room,
          isUser: false,
          width: 768,
          height: 1024,
          tierCm: resolveMaspTierCm(768, 1024),
          draw: s.draw
        });
      }
    }

    // Strictly exclude CLOSET artworks from 3D scene allocation & rendering
    const visibleUserItems = userItems.filter(
      (u) => (u.room || '').trim().toUpperCase() !== GALLERY_CLOSET_ROOM
    );

    visibleUserItems.forEach((u, i) => {
      const code = String((showSamples ? SWISS_STARTER_ARTWORKS.length : 0) + i + 1).padStart(2, '0');
      desired.push({
        key: `user-${u.id}`,
        code,
        title: u.title,
        year: u.year,
        description: u.description || '',
        room: u.room,
        isUser: true,
        dbId: u.id,
        url: u.url,
        width: u.width,
        height: u.height,
        tierCm: resolveMaspTierCm(u.width, u.height)
      });
    });

    const existingByKey = new Map<string, ArtworkPanel>();
    for (const p of this.panels) {
      existingByKey.set(p.art.key, p);
    }

    const nextPanels: ArtworkPanel[] = [];
    const keptKeys = new Set<string>();

    desired.forEach((art, idx) => {
      const prev = existingByKey.get(art.key);
      if (prev) {
        keptKeys.add(art.key);
        prev.idx = idx;
        prev.art = art;
        prev.lod0CanvasMesh.userData.panelIndex = idx;
        prev.lod0SolidBacking.userData.panelIndex = idx;
        prev.lod1CanvasMesh.userData.panelIndex = idx;
        prev.lod2ProxyMesh.userData.panelIndex = idx;
        nextPanels.push(prev);
        return;
      }

      const dims = art.isUser
        ? computePanelDimensions(art.width, art.height, this.state.mode)
        : { w: PLANE_W, h: PLANE_H };
      const initialTex = art.draw
        ? this.createProceduralTexture(art.draw)
        : this.createPlaceholderTexture(art.title);
      const panel = this.buildPanel(art, idx, initialTex, dims.w, dims.h);
      if (art.isUser) {
        panel.unfurlWave = RIGID_MODES.has(this.state.mode) ? 0 : 0.85;
      }
      nextPanels.push(panel);

      if (art.isUser && art.url) {
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = () => {
          if (this.destroyed || !this.panels.includes(panel)) return;
          const realTex = this.createImageTexture(img);
          const oldTex = panel.texture;
          panel.texture = realTex;
          panel.canvasMat.map = realTex;
          panel.canvasMat.needsUpdate = true;
          panel.proxyMat.map = realTex;
          panel.proxyMat.needsUpdate = true;
          oldTex.dispose();
        };
        img.src = art.url;
      }
    });

    for (const [k, p] of existingByKey) {
      if (!keptKeys.has(k)) {
        this.disposePanel(p);
      }
    }

    this.panels = nextPanels;
    this.artworks = desired;
    this.rebuildMuseumLayout();

    if (this.state.focusedIdx >= this.panels.length) this.state.focusedIdx = -1;
    if (this.state.activeTickIdx >= this.panels.length) {
      this.state.activeTickIdx = Math.max(0, this.panels.length - 1);
    }

    if (focusUserDbId !== undefined) {
      const targetIdx = this.panels.findIndex((p) => p.art.dbId === focusUserDbId);
      if (targetIdx !== -1) {
        const artRoom = this.panels[targetIdx].art.room;
        if (this.state.filter !== 'ALL' && this.state.filter !== artRoom) {
          this.state.filter = artRoom;
          this.rebuildMuseumLayout();
        }
        this.navigateToPanel(targetIdx);
        return;
      }
    }

    this.emitHud();
  }

  applySettings(nextSettings: GallerySettings, nextTheme: JunoTheme): void {
    const prevMidline = this.settings.midline_inches;
    this.settings = { ...nextSettings, room_names: { ...nextSettings.room_names } };
    this.junoTheme = nextTheme;
    this.currentPalette = this.resolvePalette();

    // Sync scene, fog, lights, floor tint, and pooled architectural materials
    this.scene.background = new THREE.Color(this.currentPalette.bg);
    if (this.scene.fog instanceof THREE.Fog) {
      this.scene.fog.color.set(this.currentPalette.fog);
    }

    this.ambientLight.color.set(this.currentPalette.ambientColor);
    this.ambientLight.intensity = this.currentPalette.ambientIntensity;
    this.keyLight.color.set(this.currentPalette.keyColor);
    this.keyLight.intensity = this.currentPalette.keyIntensity;
    this.rimLight.color.set(this.currentPalette.rimColor);
    this.rimLight.intensity = this.currentPalette.rimIntensity;

    this.sharedFrameMat.color.set(this.currentPalette.frameColor);
    this.sharedFrameMatDim.color.set(this.currentPalette.frameColor);
    this.sharedBackingMat.color.set(this.currentPalette.backingColor);
    this.sharedBackingMatDim.color.set(this.currentPalette.backingColor);
    this.sharedPlinthMat.color.set(this.currentPalette.plinthColor);
    this.sharedPlinthMatDim.color.set(this.currentPalette.plinthColor);
    this.sharedGlassMat.color.set(this.currentPalette.glassTint);
    this.sharedGlassMatDim.color.set(this.currentPalette.glassTint);
    this.sharedGlassEdgeMat.color.set(this.currentPalette.glassEdge);
    this.sharedGlassEdgeMatDim.color.set(this.currentPalette.glassEdge);
    this.sharedWallMat.color.set(this.currentPalette.wallColor);

    this.floorUniforms.uFogColor.value.set(this.currentPalette.fog);
    this.floorUniforms.uFloorTint.value.set(this.currentPalette.floorTint);
    this.floorUniforms.uFloorTintMix.value = this.currentPalette.floorTintMix;

    // Single-pass default: allocate reflectRT only when enabled, dispose immediately when disabled
    if (this.settings.raytrace_enabled) {
      this.ensureReflectRT();
    } else {
      this.releaseReflectRT();
    }
    this.floorUniforms.uRaytraceEnabled.value = this.settings.raytrace_enabled ? 1.0 : 0.0;
    this.floorUniforms.uReflectStrength.value = this.settings.reflect_strength / 100;
    this.floorUniforms.uRoughness.value = this.settings.marble_roughness / 100;
    this.floorMesh.visible = this.settings.floor_visible;

    if (this.settings.marble_style !== this.currentMarbleStyle) {
      this.currentMarbleStyle = this.settings.marble_style;
      const oldMarble = this.marbleTexture;
      this.marbleTexture = this.createMarbleTexture(this.currentMarbleStyle);
      this.floorUniforms.uMarbleMap.value = this.marbleTexture;
      oldMarble.dispose();
    }

    if (prevMidline !== this.settings.midline_inches && MUSEUM_MODES.has(this.state.mode)) {
      this.rebuildMuseumLayout();
    }
  }

  setMode(newMode: GallerySpatialMode): void {
    if (this.state.mode === newMode) return;
    this.state.mode = newMode;
    this.state.focusedIdx = -1;
    this.state.targetSolidYaw = 0;
    this.state.targetWalkZ = 0;
    this.state.walkZ = 0;
    this.rebuildMuseumLayout();
    this.emitHud();
  }

  setFilter(roomCode: GalleryFilter): void {
    this.state.filter = roomCode;
    this.state.focusedIdx = -1;
    this.state.targetWalkZ = 0;
    this.rebuildMuseumLayout();
    this.emitHud();
  }

  clearFocus(): void {
    if (this.state.focusedIdx !== -1) {
      this.state.focusedIdx = -1;
      this.emitHud();
    }
  }

  navigateStep(dir: 1 | -1): void {
    const count = this.panels.length;
    if (count === 0) return;
    const base = this.state.focusedIdx !== -1 ? this.state.focusedIdx : this.state.activeTickIdx;
    for (let step = 1; step <= count; step++) {
      const next = (base + dir * step + count) % count;
      if (this.state.filter === 'ALL' || this.artworks[next].room === this.state.filter) {
        this.navigateToPanel(next);
        break;
      }
    }
  }

  navigateToPanel(idx: number): void {
    const count = this.panels.length;
    if (idx < 0 || idx >= count) return;
    const step = (Math.PI * 2) / count;

    if (this.state.mode === 'ORBIT') {
      this.state.targetOrbitAngle = -idx * step;
    } else if (this.state.mode === 'FAN') {
      this.state.targetFanAngle = -idx * step;
    } else if (this.state.mode === 'ORANGERIE') {
      const slot = this.museumSlots[idx];
      if (slot && !slot.hidden) {
        this.state.targetOrbitAngle = Math.atan2(slot.pos.x, -slot.pos.z);
      }
    } else if (this.state.mode === 'BARNES') {
      const slot = this.museumSlots[idx];
      if (slot && !slot.hidden) {
        this.state.targetWalkZ = slot.pos.x;
      }
    } else if (this.state.mode === 'MASP' || this.state.mode === 'LOUVRE') {
      const slot = this.museumSlots[idx];
      if (slot && !slot.hidden) {
        this.state.targetWalkZ = Math.max(0, -slot.pos.z - 2.6);
      }
    } else {
      this.state.targetWalkZ = idx * 2.55;
    }

    this.state.focusedIdx = idx;
    this.state.activeTickIdx = idx;
    if (!RIGID_MODES.has(this.state.mode)) {
      this.panels[idx].unfurlWave = 0.85;
    }
    this.emitHud();
  }

  private emitHud(): void {
    const labelIdx =
      this.state.focusedIdx !== -1
        ? this.state.focusedIdx
        : this.state.hoveredIdx !== -1
          ? this.state.hoveredIdx
          : this.state.activeTickIdx;
    this.state.lastLabelIdx = labelIdx;
    this.onHudChange({
      artworks: this.artworks,
      activeIdx: this.state.activeTickIdx,
      focusedIdx: this.state.focusedIdx,
      hoveredIdx: this.state.hoveredIdx,
      labelIdx,
      mode: this.state.mode,
      filter: this.state.filter
    });
  }

  private triggerClothRipple(panel: ArtworkPanel, uv: THREE.Vector2 | undefined, strength: number): void {
    if (!uv || RIGID_MODES.has(this.state.mode)) return;
    panel.rippleX = (uv.x - 0.5) * panel.panelW;
    panel.rippleY = (uv.y - 0.5) * panel.panelH;
    panel.rippleAmp = Math.min(0.32, Math.max(panel.rippleAmp, strength));
    panel.ripplePhase = 0;
  }

  private raycastPanels(clientX: number, clientY: number): THREE.Intersection | null {
    const rect = this.container.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    this.mouseNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    this.mouseNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.mouseNDC, this.camera);

    const activeMeshes: THREE.Object3D[] = [];
    for (const p of this.panels) {
      if (!p.group.visible) continue;
      if (p.activeLodLevel === 0) activeMeshes.push(p.lod0CanvasMesh);
      else if (p.activeLodLevel === 1) activeMeshes.push(p.lod1CanvasMesh);
      else activeMeshes.push(p.lod2ProxyMesh);
    }

    const hits = this.raycaster.intersectObjects(activeMeshes, false);
    for (let i = 0; i < hits.length; i++) {
      const idx = hits[i].object.userData.panelIndex as number;
      const art = this.artworks[idx];
      if (!art) continue;
      if (this.state.filter === 'ALL' || art.room === this.state.filter) {
        return hits[i];
      }
    }
    return null;
  }

  private onPointerDown = (e: PointerEvent) => {
    if (this.modalOpen) return;
    this.state.dragging = true;
    this.state.dragMoved = false;
    this.state.lastX = e.clientX;
    this.state.lastY = e.clientY;
    this.container.setPointerCapture(e.pointerId);
    this.onInteract?.();
  };

  private onPointerMove = (e: PointerEvent) => {
    if (this.modalOpen) return;
    const rect = this.container.getBoundingClientRect();
    this.state.pointerNormX = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 2 - 1;
    this.state.pointerNormY = ((e.clientY - rect.top) / Math.max(1, rect.height)) * 2 - 1;

    const dx = e.clientX - this.state.lastX;
    const dy = e.clientY - this.state.lastY;

    if (this.state.dragging) {
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) this.state.dragMoved = true;
      const mode = this.state.mode;
      if (mode === 'ORBIT' || mode === 'ORANGERIE') {
        this.state.targetOrbitAngle -= dx * 0.0052;
      } else if (mode === 'FAN') {
        this.state.targetFanAngle += dx * 0.006;
      } else if (mode === 'PINCH') {
        this.state.targetWalkZ -= dy * 0.022;
        this.state.targetWalkZ -= dx * 0.01;
      } else if (mode === 'SOLID' || mode === 'LOUVRE' || mode === 'MASP') {
        this.state.targetSolidYaw = Math.max(
          -Math.PI * 0.48,
          Math.min(Math.PI * 0.48, this.state.targetSolidYaw + dx * 0.005)
        );
        this.state.targetWalkZ -= dy * 0.024;
        if (mode === 'LOUVRE' || mode === 'MASP') {
          this.state.targetWalkZ = Math.max(
            this.museumBounds.minWalk,
            Math.min(this.museumBounds.maxWalk, this.state.targetWalkZ)
          );
        }
      } else if (mode === 'BARNES') {
        this.state.targetWalkZ = Math.max(
          this.museumBounds.minWalk,
          Math.min(this.museumBounds.maxWalk, this.state.targetWalkZ - dx * 0.018)
        );
      } else if (mode === 'WARP') {
        this.state.targetWarpTwist = Math.max(-1.1, Math.min(1.1, this.state.targetWarpTwist + dx * 0.004));
        this.state.targetWalkZ -= dy * 0.022;
      }
    } else {
      const hit = this.raycastPanels(e.clientX, e.clientY);
      const prevHover = this.state.hoveredIdx;
      if (hit) {
        const idx = hit.object.userData.panelIndex as number;
        this.state.hoveredIdx = idx;
        this.triggerClothRipple(this.panels[idx], hit.uv, 0.14);
        this.container.style.cursor = 'pointer';
      } else {
        this.state.hoveredIdx = -1;
        this.container.style.cursor = 'grab';
      }
      if (prevHover !== this.state.hoveredIdx) {
        this.emitHud();
      }
    }

    this.state.lastX = e.clientX;
    this.state.lastY = e.clientY;
  };

  private onPointerUp = (e: PointerEvent) => {
    if (!this.state.dragMoved && !this.modalOpen) {
      const hit = this.raycastPanels(e.clientX, e.clientY);
      if (hit) {
        const idx = hit.object.userData.panelIndex as number;
        if (this.state.focusedIdx === idx) {
          this.state.focusedIdx = -1;
          this.emitHud();
        } else {
          this.navigateToPanel(idx);
          this.triggerClothRipple(this.panels[idx], hit.uv, 0.24);
        }
      } else if (this.state.focusedIdx !== -1) {
        this.state.focusedIdx = -1;
        this.emitHud();
      }
    }
    this.state.dragging = false;
  };

  private onPointerCancel = () => {
    this.state.dragging = false;
  };

  private onWheel = (e: WheelEvent) => {
    if (this.modalOpen) return;
    e.preventDefault();
    this.onInteract?.();
    const delta = e.deltaY + e.deltaX;
    const mode = this.state.mode;
    if (mode === 'ORBIT' || mode === 'ORANGERIE') {
      this.state.targetOrbitAngle += delta * 0.0018;
    } else if (mode === 'FAN') {
      this.state.targetFanAngle += delta * 0.0022;
    } else if (mode === 'BARNES') {
      this.state.targetWalkZ = Math.max(
        this.museumBounds.minWalk,
        Math.min(this.museumBounds.maxWalk, this.state.targetWalkZ + delta * 0.008)
      );
    } else {
      this.state.targetWalkZ += delta * 0.009;
      if (mode === 'MASP' || mode === 'LOUVRE') {
        this.state.targetWalkZ = Math.max(
          this.museumBounds.minWalk,
          Math.min(this.museumBounds.maxWalk, this.state.targetWalkZ)
        );
      }
    }
  };

  private onKeyDown = (e: KeyboardEvent) => {
    if (this.modalOpen) return;
    const tag = (document.activeElement?.tagName || '').toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (e.key === 'Escape' && this.state.focusedIdx !== -1) {
      this.state.focusedIdx = -1;
      this.emitHud();
    } else if (e.key === 'ArrowRight') {
      this.navigateStep(1);
    } else if (e.key === 'ArrowLeft') {
      this.navigateStep(-1);
    }
  };

  private onVisibilityChange = () => {
    if (document.hidden) {
      if (this.rafId) {
        cancelAnimationFrame(this.rafId);
        this.rafId = 0;
      }
    } else {
      this.startLoop();
    }
  };

  private onWindowBlur = () => {
    this.windowBlurred = true;
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
  };

  private onWindowFocus = () => {
    this.windowBlurred = false;
    this.startLoop();
  };

  private handleResize(): void {
    if (this.destroyed) return;
    const rect = this.container.getBoundingClientRect();
    const w = Math.max(300, Math.floor(rect.width));
    const h = Math.max(240, Math.floor(rect.height));
    if (w === this.viewW && h === this.viewH) return;
    this.viewW = w;
    this.viewH = h;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.setSize(w, h);
    if (this.reflectRT) {
      const rtSize = this.getReflectRTSize();
      this.reflectRT.setSize(rtSize.w, rtSize.h);
    }
  }

  private onContextLost = (e: Event) => {
    e.preventDefault();
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
  };

  private onContextRestored = () => {
    if (!this.destroyed && !this.externalPaused && !document.hidden && !this.windowBlurred) {
      this.startLoop();
    }
  };

  private bindEvents(): void {
    this.container.addEventListener('pointerdown', this.onPointerDown);
    this.container.addEventListener('pointermove', this.onPointerMove);
    this.container.addEventListener('pointerup', this.onPointerUp);
    this.container.addEventListener('pointercancel', this.onPointerCancel);
    this.container.addEventListener('wheel', this.onWheel, { passive: false });
    window.addEventListener('keydown', this.onKeyDown);
    window.addEventListener('blur', this.onWindowBlur);
    window.addEventListener('focus', this.onWindowFocus);
    document.addEventListener('visibilitychange', this.onVisibilityChange);
    this.renderer.domElement.addEventListener('webglcontextlost', this.onContextLost);
    this.renderer.domElement.addEventListener('webglcontextrestored', this.onContextRestored);
  }

  private getInspectDistance(panel: ArtworkPanel, scale: number): number {
    const vFovRad = THREE.MathUtils.degToRad(this.camera.fov);
    const tanHalfV = Math.tan(vFovRad * 0.5);
    const tanHalfH = tanHalfV * Math.max(0.5, this.camera.aspect);
    const h = panel.panelH * scale;
    const w = panel.panelW * scale;
    const distV = (h * 0.5) / (tanHalfV * 0.56);
    const distH = (w * 0.5) / (tanHalfH * 0.66);
    return Math.max(3.6, distV, distH);
  }

  private updatePanelGeometry(
    panel: ArtworkPanel,
    dt: number,
    aeroDrag: number,
    pinchFactor: number
  ): void {
    // Only deform vertices at LOD 0; LOD 1/2 use static low-poly quads for zero CPU overhead
    if (panel.activeLodLevel !== 0) return;

    const pos = panel.clothGeo.attributes.position as THREE.BufferAttribute;
    const arr = pos.array as Float32Array;
    const base = panel.basePos;

    if (RIGID_MODES.has(this.state.mode)) {
      let dirty = false;
      for (let i = 0; i < pos.count; i++) {
        const i3 = i * 3;
        if (Math.abs(arr[i3] - base[i3]) > 0.0005 || Math.abs(arr[i3 + 2]) > 0.0005) {
          arr[i3] += (base[i3] - arr[i3]) * 0.22;
          arr[i3 + 1] += (base[i3 + 1] - arr[i3 + 1]) * 0.22;
          arr[i3 + 2] *= 0.78;
          dirty = true;
        }
      }
      if (dirty) {
        pos.needsUpdate = true;
        panel.clothGeo.computeVertexNormals();
      }
      return;
    }

    panel.rippleAmp *= Math.pow(0.06, dt);
    panel.ripplePhase += dt * 11;
    panel.unfurlWave *= Math.pow(0.08, dt);

    const t = this.state.time;
    const idxPhase = panel.idx * 0.73;
    const rAmp = panel.rippleAmp;
    const rx = panel.rippleX;
    const ry = panel.rippleY;
    const rPhase = panel.ripplePhase;
    const uWave = panel.unfurlWave;
    const isPinch = this.state.mode === 'PINCH';
    const halfW = panel.panelW * 0.5;
    const halfH = panel.panelH * 0.5;
    const fabScale = this.settings.fabric_strength / 100;

    for (let i = 0; i < pos.count; i++) {
      const i3 = i * 3;
      const bx = base[i3];
      const by = base[i3 + 1];

      const u = bx / halfW;
      const vNorm = by / halfH;
      const v = 0.5 - by / panel.panelH;

      let z =
        Math.sin(t * 1.35 + idxPhase + u * 1.4 + v * 2.1) * 0.032 * (0.35 + v * 0.65) * fabScale;
      z += aeroDrag * (u * u * 0.25 + v * 0.35) * Math.sin(u * 1.8 + t * 4) * fabScale;

      if (rAmp > 0.001) {
        const dx = bx - rx;
        const dy = by - ry;
        const dist = Math.sqrt(dx * dx + dy * dy);
        z += Math.sin(dist * 9.5 - rPhase) * Math.exp(-dist * 2.1) * rAmp * fabScale;
      }

      if (uWave > 0.002) {
        z += Math.sin(v * Math.PI * 1.5 - t * 9) * uWave * 0.14 * fabScale;
      }

      let xOut = bx;
      if (isPinch && pinchFactor > 0.002) {
        const waist = Math.cos(vNorm * Math.PI * 0.5);
        xOut = bx * (1 - pinchFactor * 0.24 * waist);
        z += pinchFactor * 0.18 * waist * (1 - u * u);
      }

      arr[i3] = xOut;
      arr[i3 + 1] = by;
      arr[i3 + 2] = z;
    }

    pos.needsUpdate = true;
    panel.clothGeo.computeVertexNormals();
  }

  private updatePanelLod(panel: ArtworkPanel, isFocused: boolean): void {
    if (!this.settings.lod_enabled || isFocused) {
      panel.lod0Group.visible = true;
      panel.lod1Group.visible = false;
      panel.lod2Group.visible = false;
      panel.activeLodLevel = 0;
      return;
    }

    panel.lod.update(this.camera);
    const level = panel.lod.getCurrentLevel();
    panel.activeLodLevel = level === 0 ? 0 : level === 1 ? 1 : 2;
  }

  private renderReflectionPass(): void {
    if (!this.settings.floor_visible || !this.settings.raytrace_enabled || !this.reflectRT) {
      return;
    }

    this.reflectCamera.fov = this.camera.fov;
    this.reflectCamera.aspect = this.camera.aspect;
    this.reflectCamera.near = this.camera.near;
    this.reflectCamera.far = this.camera.far;
    this.reflectCamera.updateProjectionMatrix();

    this.reflectCamera.position.set(
      this.camera.position.x,
      2 * FLOOR_Y - this.camera.position.y,
      this.camera.position.z
    );
    this.reflectCamera.up.set(0, 1, 0);
    this.reflectCamera.lookAt(
      this.state.camLook.x,
      2 * FLOOR_Y - this.state.camLook.y,
      this.state.camLook.z
    );
    this.reflectCamera.updateMatrixWorld();

    this.textureMatrix.copy(this.biasMatrix);
    this.textureMatrix.multiply(this.reflectCamera.projectionMatrix);
    this.textureMatrix.multiply(this.reflectCamera.matrixWorldInverse);

    this.floorMesh.visible = false;
    this.renderer.setRenderTarget(this.reflectRT);
    this.renderer.clear();
    this.renderer.render(this.scene, this.reflectCamera);
    this.renderer.setRenderTarget(null);
    this.floorMesh.visible = true;
  }

  private animate = (now: number) => {
    if (this.destroyed || this.externalPaused || document.hidden || this.windowBlurred) {
      this.rafId = 0;
      return;
    }

    const isActivelyMoving =
      this.state.dragging ||
      Math.abs(this.state.targetOrbitAngle - this.state.orbitAngle) > 0.002 ||
      Math.abs(this.state.targetFanAngle - this.state.fanAngle) > 0.002 ||
      Math.abs(this.state.targetWalkZ - this.state.walkZ) > 0.005 ||
      Math.abs(this.state.targetSolidYaw - this.state.solidYaw) > 0.002;
    if (
      !isActivelyMoving &&
      this.lastDrawTime > 0 &&
      now - this.lastDrawTime < this.IDLE_FRAME_INTERVAL_MS
    ) {
      this.rafId = requestAnimationFrame(this.animate);
      return;
    }
    this.lastDrawTime = now;

    const dt = Math.min(0.05, Math.max(0.001, (now - this.lastTime) / 1000));
    this.lastTime = now;
    this.state.time += dt;

    const prevOrbit = this.state.orbitAngle;
    this.state.orbitAngle += (this.state.targetOrbitAngle - this.state.orbitAngle) * 0.1;
    this.state.orbitVel = (this.state.orbitAngle - prevOrbit) / dt;

    const prevFan = this.state.fanAngle;
    this.state.fanAngle += (this.state.targetFanAngle - this.state.fanAngle) * 0.1;
    this.state.fanVel = (this.state.fanAngle - prevFan) / dt;

    const prevWalk = this.state.walkZ;
    this.state.walkZ += (this.state.targetWalkZ - this.state.walkZ) * 0.1;
    this.state.walkVel = (this.state.walkZ - prevWalk) / dt;

    this.state.solidYaw += (this.state.targetSolidYaw - this.state.solidYaw) * 0.1;
    this.state.warpTwist += (this.state.targetWarpTwist - this.state.warpTwist) * 0.09;

    const targetPinch =
      this.state.mode === 'PINCH' ? Math.min(1, Math.abs(this.state.walkVel) * 0.085) : 0;
    this.state.pinchIntensity += (targetPinch - this.state.pinchIntensity) * 0.12;

    const targetFov =
      this.settings.base_fov + (this.state.mode === 'PINCH' ? this.state.pinchIntensity * 5.5 : 0);
    if (Math.abs(this.camera.fov - targetFov) > 0.02) {
      this.camera.fov += (targetFov - this.camera.fov) * 0.1;
      this.camera.updateProjectionMatrix();
    }

    this.state.parallaxX += (this.state.pointerNormX - this.state.parallaxX) * 0.06;
    this.state.parallaxY += (this.state.pointerNormY - this.state.parallaxY) * 0.06;

    const mode = this.state.mode;
    const eyeY = this.getMidlineY() + 0.06;
    const focusedPanel =
      this.state.focusedIdx !== -1 && this.panels[this.state.focusedIdx]
        ? this.panels[this.state.focusedIdx]
        : null;

    if (mode === 'ORBIT') {
      this.desiredCamPos.set(0, 0, 0);
      this.desiredCamLook.set(this.state.parallaxX * 0.55, -this.state.parallaxY * 0.28, -5);
    } else if (mode === 'FAN') {
      this.desiredCamPos.set(this.state.parallaxX * 0.45, 0.35 - this.state.parallaxY * 0.25, 11.4);
      this.desiredCamLook.set(0, 0, 0);
    } else if (mode === 'PINCH') {
      this.desiredCamPos.set(this.state.parallaxX * 0.22, -this.state.parallaxY * 0.14, 2.4);
      this.desiredCamLook.set(0, 0, -14);
    } else if (mode === 'SOLID') {
      if (focusedPanel) {
        const side = focusedPanel.idx % 2 === 0 ? -1 : 1;
        const inspectDist = this.getInspectDistance(focusedPanel, 0.96);
        this.desiredCamPos.set(
          focusedPanel.targetPos.x - side * inspectDist,
          0.04,
          focusedPanel.targetPos.z
        );
        this.desiredCamLook.set(focusedPanel.targetPos.x, 0.04, focusedPanel.targetPos.z);
      } else {
        this.desiredCamPos.set(0, 0, 2.0);
        this.desiredCamLook.set(
          Math.sin(this.state.solidYaw) * 8,
          -this.state.parallaxY * 0.2,
          2.0 - Math.cos(this.state.solidYaw) * 8
        );
      }
    } else if (mode === 'WARP') {
      this.desiredCamPos.set(this.state.parallaxX * 0.35, -this.state.parallaxY * 0.2, 2.4);
      this.desiredCamLook.set(Math.sin(this.state.warpTwist) * 2.2, 0, -12);
    } else if (mode === 'MASP' || mode === 'LOUVRE') {
      if (focusedPanel && this.museumSlots[focusedPanel.idx] && !this.museumSlots[focusedPanel.idx].hidden) {
        const slot = this.museumSlots[focusedPanel.idx];
        const inspectDist = this.getInspectDistance(focusedPanel, 1.0);
        this.desiredCamPos
          .copy(slot.pos)
          .addScaledVector(slot.normal, inspectDist);
        this.desiredCamPos.y = Math.max(FLOOR_Y + 0.85, slot.pos.y);
        this.desiredCamLook.copy(slot.pos);
      } else {
        const camZ = 1.6 - this.state.walkZ;
        this.desiredCamPos.set(this.state.parallaxX * 0.32, eyeY, camZ);
        this.desiredCamLook.set(
          Math.sin(this.state.solidYaw) * 8.5,
          eyeY - this.state.parallaxY * 0.18,
          camZ - Math.cos(this.state.solidYaw) * 8.5
        );
      }
    } else if (mode === 'ORANGERIE') {
      if (focusedPanel && this.museumSlots[focusedPanel.idx] && !this.museumSlots[focusedPanel.idx].hidden) {
        const slot = this.museumSlots[focusedPanel.idx];
        const inspectDist = this.getInspectDistance(focusedPanel, 1.0);
        this.desiredCamPos.copy(slot.pos).addScaledVector(slot.normal, inspectDist);
        this.desiredCamPos.y = Math.max(FLOOR_Y + 0.85, slot.pos.y);
        this.desiredCamLook.copy(slot.pos);
      } else {
        const lookDist = Math.min(this.museumBounds.ellipseRx, this.museumBounds.ellipseRz) * 0.85;
        this.desiredCamPos.set(this.state.parallaxX * 0.28, eyeY, this.state.parallaxY * 0.18);
        this.desiredCamLook.set(
          Math.sin(this.state.orbitAngle) * lookDist,
          eyeY - this.state.parallaxY * 0.22,
          -Math.cos(this.state.orbitAngle) * lookDist
        );
      }
    } else if (mode === 'BARNES') {
      if (focusedPanel && this.museumSlots[focusedPanel.idx] && !this.museumSlots[focusedPanel.idx].hidden) {
        const slot = this.museumSlots[focusedPanel.idx];
        const inspectDist = this.getInspectDistance(focusedPanel, 1.0);
        this.desiredCamPos.copy(slot.pos).addScaledVector(slot.normal, inspectDist);
        this.desiredCamPos.y = Math.max(FLOOR_Y + 0.85, slot.pos.y);
        this.desiredCamLook.copy(slot.pos);
      } else {
        const panX = this.state.walkZ;
        this.desiredCamPos.set(panX + this.state.parallaxX * 0.3, eyeY, 2.2);
        this.desiredCamLook.set(panX, eyeY - this.state.parallaxY * 0.18, -5.2);
      }
    }

    this.state.camPos.lerp(this.desiredCamPos, 0.09);
    this.state.camLook.lerp(this.desiredCamLook, 0.1);
    this.camera.position.copy(this.state.camPos);
    this.camera.lookAt(this.state.camLook);
    this.floorUniforms.uCamPos.value.copy(this.camera.position);

    const count = this.panels.length;
    const stepAngle = (Math.PI * 2) / Math.max(1, count);
    const loopSpacing = 2.55;
    const totalLoopLen = Math.max(loopSpacing, count * loopSpacing);
    const isSolid = mode === 'SOLID';
    const isMuseum = MUSEUM_MODES.has(mode);
    const isRigid = RIGID_MODES.has(mode);

    let aeroDrag = 0;
    if (mode === 'ORBIT') aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.orbitVel * 0.14));
    else if (mode === 'FAN') aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.fanVel * 0.14));
    else if (!isRigid) aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.walkVel * 0.045));

    let closestFrontIdx = -1;
    let closestFrontScore = Infinity;

    for (let i = 0; i < count; i++) {
      const panel = this.panels[i];
      const matchesFilter = this.state.filter === 'ALL' || panel.art.room === this.state.filter;
      const isFocused = this.state.focusedIdx === i;

      if (isMuseum) {
        const slot = this.museumSlots[i];
        if (!slot || slot.hidden) {
          panel.group.visible = false;
          continue;
        }
        panel.group.visible = true;
        panel.targetPos.copy(slot.pos);
        panel.targetRot.copy(slot.rot);
        panel.targetScale = slot.scale;
        panel.slotNormal.copy(slot.normal);

        const score = panel.group.position.distanceTo(this.state.camLook);
        if (matchesFilter && score < closestFrontScore) {
          closestFrontScore = score;
          closestFrontIdx = i;
        }
      } else {
        panel.group.visible = true;
        const midlineY = this.getSafeCenterY(panel.panelH, false);

        if (mode === 'ORBIT') {
          const r = Math.max(7.0, count * 0.36);
          const theta = i * stepAngle + this.state.orbitAngle;
          const x = Math.sin(theta) * r;
          const z = -Math.cos(theta) * r;
          if (isFocused) {
            const inspectDist = this.getInspectDistance(panel, 1.0);
            panel.targetPos.set(0, 0.04, -inspectDist);
            panel.targetRot.set(0, 0, 0);
            panel.targetScale = 1.0;
          } else {
            const push = this.state.focusedIdx !== -1 ? 1.18 : 1.0;
            panel.targetPos.set(x * push, midlineY * 0.25, z * push);
            panel.targetRot.set(0, -theta, 0);
            panel.targetScale = matchesFilter ? 0.94 : 0.72;
          }
          const frontDist = Math.abs(Math.atan2(Math.sin(theta), Math.cos(theta)));
          if (matchesFilter && frontDist < closestFrontScore) {
            closestFrontScore = frontDist;
            closestFrontIdx = i;
          }
        } else if (mode === 'FAN') {
          const r = Math.max(4.0, count * 0.22);
          const theta = i * stepAngle + this.state.fanAngle;
          const x = Math.sin(theta) * r;
          const z = Math.cos(theta) * r;
          if (isFocused) {
            const inspectDist = this.getInspectDistance(panel, 1.0);
            panel.targetPos.set(0, 0.06, 11.4 - inspectDist);
            panel.targetRot.set(0, 0, 0);
            panel.targetScale = 1.0;
          } else {
            panel.targetPos.set(x, midlineY * 0.25, z);
            panel.targetRot.set(0, theta + Math.PI * 0.38, 0);
            panel.targetScale = matchesFilter ? 0.92 : 0.68;
          }
          const frontDist = Math.abs(Math.atan2(Math.sin(theta), Math.cos(theta)));
          if (matchesFilter && frontDist < closestFrontScore) {
            closestFrontScore = frontDist;
            closestFrontIdx = i;
          }
        } else if (mode === 'PINCH') {
          let relZ =
            (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
          if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
          const z = -relZ;
          const depthNorm = Math.max(0, Math.min(1, -z / 26));
          const side = i % 2 === 0 ? -1 : 1;
          const taper = Math.max(
            0.55,
            2.85 * (1 - depthNorm * 0.78) - this.state.pinchIntensity * 0.45
          );
          if (isFocused) {
            const inspectDist = this.getInspectDistance(panel, 1.0);
            panel.targetPos.set(0, 0.04, 2.4 - inspectDist);
            panel.targetRot.set(0, 0, 0);
            panel.targetScale = 1.0;
          } else {
            panel.targetPos.set(side * taper, midlineY * 0.25, z);
            panel.targetRot.set(0, -side * (Math.PI * 0.44 - depthNorm * 0.12), 0);
            panel.targetScale = (matchesFilter ? 1 : 0.72) * (1 - depthNorm * 0.28);
          }
          const score = Math.abs(z + 3.8);
          if (matchesFilter && z < 0.2 && score < closestFrontScore) {
            closestFrontScore = score;
            closestFrontIdx = i;
          }
        } else if (mode === 'SOLID') {
          let relZ =
            (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
          if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
          const z = -relZ;
          const side = i % 2 === 0 ? -1 : 1;
          panel.targetPos.set(side * 2.85, midlineY * 0.25, z);
          panel.targetRot.set(0, -side * Math.PI * 0.5, 0);
          panel.targetScale = matchesFilter ? 0.96 : 0.72;
          const score = Math.abs(z + 2.4);
          if (matchesFilter && z < 0.8 && score < closestFrontScore) {
            closestFrontScore = score;
            closestFrontIdx = i;
          }
        } else {
          // WARP
          let relZ =
            (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
          if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
          const z = -relZ;
          const side = i % 2 === 0 ? -1 : 1;
          const bendX = Math.sin(-z * 0.14) * this.state.warpTwist * 2.4;
          const twistRoll = -z * 0.055 * this.state.warpTwist;
          if (isFocused) {
            const inspectDist = this.getInspectDistance(panel, 1.0);
            panel.targetPos.set(0, 0.04, 2.4 - inspectDist);
            panel.targetRot.set(0, 0, 0);
            panel.targetScale = 1.0;
          } else {
            panel.targetPos.set(bendX + side * 2.55, Math.sin(-z * 0.18) * 0.22, z);
            panel.targetRot.set(0, -side * Math.PI * 0.42, twistRoll);
            panel.targetScale = matchesFilter ? 0.95 : 0.7;
          }
          const score = Math.abs(z + 3.6);
          if (matchesFilter && z < 0.4 && score < closestFrontScore) {
            closestFrontScore = score;
            closestFrontIdx = i;
          }
        }
      }

      panel.group.position.lerp(panel.targetPos, 0.11);
      panel.group.rotation.x += (panel.targetRot.x - panel.group.rotation.x) * 0.11;
      panel.group.rotation.y += (panel.targetRot.y - panel.group.rotation.y) * 0.11;
      panel.group.rotation.z += (panel.targetRot.z - panel.group.rotation.z) * 0.11;
      panel.currentScale += (panel.targetScale - panel.currentScale) * 0.11;
      panel.group.scale.setScalar(panel.currentScale);

      // Update 3-tier LOD switching before geometry updates
      this.updatePanelLod(panel, isFocused);

      const targetOpacity = matchesFilter
        ? this.state.focusedIdx !== -1 && !isFocused
          ? isSolid || isMuseum
            ? 0.28
            : 0.34
          : 1
        : 0.12;
      panel.canvasMat.opacity += (targetOpacity - panel.canvasMat.opacity) * 0.12;
      panel.proxyMat.opacity = panel.canvasMat.opacity;
      this.setPanelDimmedMaterials(panel, targetOpacity < 0.95);

      this.updatePanelGeometry(panel, dt, aeroDrag, this.state.pinchIntensity);
    }

    if (
      closestFrontIdx !== -1 &&
      this.state.focusedIdx === -1 &&
      closestFrontIdx !== this.state.activeTickIdx
    ) {
      this.state.activeTickIdx = closestFrontIdx;
    }

    const labelIdx =
      this.state.focusedIdx !== -1
        ? this.state.focusedIdx
        : this.state.hoveredIdx !== -1
          ? this.state.hoveredIdx
          : this.state.activeTickIdx;

    if (labelIdx !== this.state.lastLabelIdx) {
      this.emitHud();
    }

    // Only executes reflection pass when raytrace_enabled === true and reflectRT is allocated
    this.renderReflectionPass();
    this.renderer.render(this.scene, this.camera);

    this.rafId = requestAnimationFrame(this.animate);
  };

  private startLoop(): void {
    if (
      !this.destroyed &&
      !this.externalPaused &&
      !document.hidden &&
      !this.windowBlurred &&
      !this.rafId
    ) {
      this.lastTime = performance.now();
      this.lastDrawTime = 0;
      this.rafId = requestAnimationFrame(this.animate);
    }
  }

  /** Stop the requestAnimationFrame loop completely (0% GPU usage when Closet tab is active). */
  pause(): void {
    this.setPaused(true);
  }

  /** Restart the requestAnimationFrame loop when returning to 3D Gallery. */
  resume(): void {
    this.setPaused(false);
  }

  setPaused(paused: boolean): void {
    this.externalPaused = paused;
    if (paused) {
      if (this.rafId) {
        cancelAnimationFrame(this.rafId);
        this.rafId = 0;
      }
    } else {
      this.startLoop();
    }
  }

  /**
   * Full WebGL & GPU VRAM cleanup — releases every buffer, pooled geometry, material,
   * texture, render target, architecture mesh, and WebGL context.
   */
  dispose(): void {
    this.destroyed = true;
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
    this.resizeObserver.disconnect();
    this.container.removeEventListener('pointerdown', this.onPointerDown);
    this.container.removeEventListener('pointermove', this.onPointerMove);
    this.container.removeEventListener('pointerup', this.onPointerUp);
    this.container.removeEventListener('pointercancel', this.onPointerCancel);
    this.container.removeEventListener('wheel', this.onWheel);
    window.removeEventListener('keydown', this.onKeyDown);
    window.removeEventListener('blur', this.onWindowBlur);
    window.removeEventListener('focus', this.onWindowFocus);
    document.removeEventListener('visibilitychange', this.onVisibilityChange);
    this.renderer.domElement.removeEventListener('webglcontextlost', this.onContextLost);
    this.renderer.domElement.removeEventListener('webglcontextrestored', this.onContextRestored);

    for (const p of this.panels) {
      this.disposePanel(p);
    }
    this.panels = [];
    this.artworks = [];
    this.museumSlots = [];
    this.disposeArchitecture();

    this.sharedUnitBoxGeo.dispose();
    this.sharedUnitBoxEdgesGeo.dispose();
    this.sharedLowPolyQuadGeo.dispose();

    this.sharedFrameMat.dispose();
    this.sharedFrameMatDim.dispose();
    this.sharedBackingMat.dispose();
    this.sharedBackingMatDim.dispose();
    this.sharedPlinthMat.dispose();
    this.sharedPlinthMatDim.dispose();
    this.sharedGlassMat.dispose();
    this.sharedGlassMatDim.dispose();
    this.sharedGlassEdgeMat.dispose();
    this.sharedGlassEdgeMatDim.dispose();
    this.sharedWallMat.dispose();

    this.marbleTexture.dispose();
    this.floorGeo.dispose();
    this.floorMaterial.dispose();
    this.releaseReflectRT();
    this.dummyReflectTex.dispose();

    this.renderer.forceContextLoss();
    this.renderer.dispose();
    this.renderer.domElement.width = 0;
    this.renderer.domElement.height = 0;
    if (this.renderer.domElement.parentNode === this.container) {
      this.container.removeChild(this.renderer.domElement);
    }
  }
}
