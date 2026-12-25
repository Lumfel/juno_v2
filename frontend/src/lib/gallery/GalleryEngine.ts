/**
 * Standalone Three.js 3D Fabric Swiss Art Gallery Engine (plain TypeScript, OUTSIDE Svelte $state).
 *
 * Reference: `kunsthalle_3d_fabric_swiss_art_gallery.html`
 * Guardrails (rules.md):
 * - 100% offline local `three` bundle (modern THREE.SRGBColorSpace, zero deprecated sRGBEncoding).
 * - Caps uploaded textures at 2048px and devicePixelRatio at 1.5.
 * - Pauses requestAnimationFrame whenever document.hidden is true.
 * - Complete .dispose() teardown (geometries, materials, textures, reflectRT, renderer) on unmount
 *   so 0% GPU/VRAM is held while Ollama runs.
 */

import * as THREE from 'three';
import type {
  GalleryItem,
  GalleryMarbleStyle,
  GalleryRoom,
  GallerySettings,
  GallerySpatialMode
} from '../bridge';
import type { JunoTheme } from '../themes';
import { SWISS_STARTER_ARTWORKS } from './swissArtworks';

export type GalleryFilter = 'ALL' | GalleryRoom;

export interface GalleryDisplayArtwork {
  key: string;
  code: string;
  title: string;
  year: string;
  room: GalleryRoom;
  isUser: boolean;
  dbId?: number;
  url?: string;
  width: number;
  height: number;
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

interface ArtworkPanel {
  idx: number;
  art: GalleryDisplayArtwork;
  panelW: number;
  panelH: number;
  group: THREE.Group;
  mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshStandardMaterial>;
  backingMesh: THREE.Mesh<THREE.BoxGeometry, THREE.MeshStandardMaterial>;
  backingGeo: THREE.BoxGeometry;
  backingMat: THREE.MeshStandardMaterial;
  geo: THREE.PlaneGeometry;
  mat: THREE.MeshStandardMaterial;
  texture: THREE.Texture;
  basePos: Float32Array;
  targetPos: THREE.Vector3;
  targetRot: THREE.Euler;
  targetScale: number;
  currentScale: number;
  rippleX: number;
  rippleY: number;
  rippleAmp: number;
  ripplePhase: number;
  unfurlWave: number;
}

const FLOOR_Y = -1.62;
const PLANE_W = 1.65;
const PLANE_H = 2.2;
const SEG_X = 20;
const SEG_Y = 28;
const SOLID_DEPTH = 0.075;
const MAX_UPLOAD_TEX = 2048;

export function computePanelDimensions(imgW: number, imgH: number): { w: number; h: number } {
  const aspect = imgW / Math.max(1, imgH);
  const maxW = 2.85;
  const maxH = 2.55;
  let w: number;
  let h: number;
  if (aspect >= 1) {
    w = Math.min(maxW, 2.2 * Math.sqrt(aspect));
    h = w / aspect;
    if (h > maxH) {
      h = maxH;
      w = h * aspect;
    }
  } else {
    h = Math.min(maxH, 2.2 / Math.pow(aspect, 0.2));
    w = h * aspect;
    if (w > maxW) {
      w = maxW;
      h = w / aspect;
    }
  }
  return { w, h };
}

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
  private floatingLabelEl: HTMLElement | null = null;

  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private renderer: THREE.WebGLRenderer;
  private ambientLight: THREE.AmbientLight;
  private keyLight: THREE.DirectionalLight;
  private rimLight: THREE.DirectionalLight;

  private reflectRT: THREE.WebGLRenderTarget;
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
    uFogColor: { value: THREE.Color };
    uFogNear: { value: number };
    uFogFar: { value: number };
  };

  private galleryGroup: THREE.Group;
  private backingMatBase: THREE.MeshStandardMaterial;
  private panels: ArtworkPanel[] = [];
  private artworks: GalleryDisplayArtwork[] = [];

  private settings: GallerySettings;
  private junoTheme: JunoTheme;
  private currentMarbleStyle: GalleryMarbleStyle;
  private modalOpen = false;
  private destroyed = false;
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
  private projVec = new THREE.Vector3();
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

    const rect = this.container.getBoundingClientRect();
    this.viewW = Math.max(300, Math.floor(rect.width || window.innerWidth));
    this.viewH = Math.max(240, Math.floor(rect.height || window.innerHeight));

    this.scene = new THREE.Scene();
    const bgHex = this.resolveBgColor();
    this.scene.background = new THREE.Color(bgHex);
    this.scene.fog = new THREE.Fog(bgHex, 14, 34);

    this.camera = new THREE.PerspectiveCamera(this.settings.base_fov, this.viewW / this.viewH, 0.1, 100);
    this.camera.position.set(0, 0, 0);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.setSize(this.viewW, this.viewH);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.domElement.style.display = 'block';
    this.renderer.domElement.style.width = '100%';
    this.renderer.domElement.style.height = '100%';
    this.container.appendChild(this.renderer.domElement);

    this.ambientLight = new THREE.AmbientLight(0xffffff, 0.9);
    this.scene.add(this.ambientLight);
    this.keyLight = new THREE.DirectionalLight(0xfffdf8, 0.45);
    this.keyLight.position.set(5, 9, 7);
    this.scene.add(this.keyLight);
    this.rimLight = new THREE.DirectionalLight(0xeef2f8, 0.22);
    this.rimLight.position.set(-6, -3, -5);
    this.scene.add(this.rimLight);

    const rtSize = this.getReflectRTSize();
    this.reflectRT = new THREE.WebGLRenderTarget(rtSize.w, rtSize.h, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      format: THREE.RGBAFormat
    });
    this.reflectCamera = new THREE.PerspectiveCamera(this.settings.base_fov, this.viewW / this.viewH, 0.1, 100);

    this.marbleTexture = this.createMarbleTexture(this.currentMarbleStyle);

    this.floorUniforms = {
      uMarbleMap: { value: this.marbleTexture },
      uReflectMap: { value: this.reflectRT.texture },
      uTextureMatrix: { value: this.textureMatrix },
      uCamPos: { value: new THREE.Vector3() },
      uReflectStrength: { value: this.settings.reflect_strength / 100 },
      uRoughness: { value: this.settings.marble_roughness / 100 },
      uRaytraceEnabled: { value: this.settings.raytrace_enabled ? 1.0 : 0.0 },
      uFogColor: { value: new THREE.Color(bgHex) },
      uFogNear: { value: 13.0 },
      uFogFar: { value: 33.0 }
    };

    this.floorMaterial = new THREE.ShaderMaterial({
      uniforms: this.floorUniforms,
      vertexShader: `
        uniform mat4 uTextureMatrix;
        varying vec2 vUv;
        varying vec3 vWorldPos;
        varying vec4 vReflectClip;

        void main() {
          vUv = uv * 16.0;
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
        uniform vec3 uFogColor;
        uniform float uFogNear;
        uniform float uFogFar;

        varying vec2 vUv;
        varying vec3 vWorldPos;
        varying vec4 vReflectClip;

        void main() {
          vec3 marble = texture2D(uMarbleMap, vUv).rgb;

          float lum = dot(marble, vec3(0.299, 0.587, 0.114));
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

    this.floorGeo = new THREE.PlaneGeometry(110, 110);
    this.floorMesh = new THREE.Mesh(this.floorGeo, this.floorMaterial);
    this.floorMesh.rotation.x = -Math.PI * 0.5;
    this.floorMesh.position.y = FLOOR_Y;
    this.floorMesh.visible = this.settings.floor_visible;
    this.scene.add(this.floorMesh);

    this.galleryGroup = new THREE.Group();
    this.scene.add(this.galleryGroup);

    this.backingMatBase = new THREE.MeshStandardMaterial({
      color: 0xeaeae5,
      roughness: 0.88,
      metalness: 0.02,
      transparent: true,
      opacity: 1
    });

    this.bindEvents();
    this.resizeObserver = new ResizeObserver(() => this.handleResize());
    this.resizeObserver.observe(this.container);
    this.startLoop();
  }

  setFloatingLabelEl(el: HTMLElement | null): void {
    this.floatingLabelEl = el;
  }

  setModalOpen(open: boolean): void {
    this.modalOpen = open;
    if (open && this.floatingLabelEl) {
      this.floatingLabelEl.classList.remove('visible');
    }
  }

  private resolveBgColor(): string {
    return this.settings.atmosphere === 'match_theme' ? this.junoTheme.bg : '#FAFAFA';
  }

  private getReflectRTSize(): { w: number; h: number } {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    return {
      w: Math.max(256, Math.floor(this.viewW * dpr * 0.6)),
      h: Math.max(256, Math.floor(this.viewH * dpr * 0.6))
    };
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
    tex.repeat.set(16, 16);
    tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
    tex.needsUpdate = true;
    return tex;
  }

  private createProceduralTexture(drawFn: (g: CanvasRenderingContext2D, w: number, h: number) => void): THREE.CanvasTexture {
    const c = document.createElement('canvas');
    c.width = 768;
    c.height = 1024;
    const g = c.getContext('2d')!;
    drawFn(g, c.width, c.height);

    const tex = new THREE.CanvasTexture(c);
    tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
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
    tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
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
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  private disposePanel(panel: ArtworkPanel): void {
    this.galleryGroup.remove(panel.group);
    panel.geo.dispose();
    panel.backingGeo.dispose();
    panel.mat.dispose();
    panel.backingMat.dispose();
    panel.texture.dispose();
  }

  private buildPanel(art: GalleryDisplayArtwork, idx: number, texture: THREE.Texture, panelW: number, panelH: number): ArtworkPanel {
    const group = new THREE.Group();
    const geo = new THREE.PlaneGeometry(panelW, panelH, SEG_X, SEG_Y);
    const basePos = new Float32Array(geo.attributes.position.array);

    const mat = new THREE.MeshStandardMaterial({
      map: texture,
      side: THREE.DoubleSide,
      roughness: 0.78,
      metalness: 0.02,
      transparent: true,
      opacity: 1
    });

    const mesh = new THREE.Mesh(geo, mat);
    mesh.userData.panelIndex = idx;
    group.add(mesh);

    const backingGeo = new THREE.BoxGeometry(panelW, panelH, SOLID_DEPTH);
    const backingMat = this.backingMatBase.clone();
    const backingMesh = new THREE.Mesh(backingGeo, backingMat);
    backingMesh.position.z = -SOLID_DEPTH * 0.5 - 0.004;
    backingMesh.visible = this.state.mode === 'SOLID';
    backingMesh.userData.panelIndex = idx;
    group.add(backingMesh);

    this.galleryGroup.add(group);

    return {
      idx,
      art,
      panelW,
      panelH,
      group,
      mesh,
      backingMesh,
      backingGeo,
      backingMat,
      geo,
      mat,
      texture,
      basePos,
      targetPos: new THREE.Vector3(),
      targetRot: new THREE.Euler(),
      targetScale: 1,
      currentScale: 1,
      rippleX: 0,
      rippleY: 0,
      rippleAmp: 0,
      ripplePhase: 0,
      unfurlWave: 0
    };
  }

  /**
   * Synchronize the 3D scene with the current user items + `show_samples` flag.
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
          room: s.room,
          isUser: false,
          width: 768,
          height: 1024,
          draw: s.draw
        });
      }
    }

    userItems.forEach((u, i) => {
      const code = String((showSamples ? SWISS_STARTER_ARTWORKS.length : 0) + i + 1).padStart(2, '0');
      desired.push({
        key: `user-${u.id}`,
        code,
        title: u.title,
        year: u.year,
        room: u.room,
        isUser: true,
        dbId: u.id,
        url: u.url,
        width: u.width,
        height: u.height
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
        prev.mesh.userData.panelIndex = idx;
        prev.backingMesh.userData.panelIndex = idx;
        nextPanels.push(prev);
        return;
      }

      const dims = art.isUser ? computePanelDimensions(art.width, art.height) : { w: PLANE_W, h: PLANE_H };
      const initialTex = art.draw ? this.createProceduralTexture(art.draw) : this.createPlaceholderTexture(art.title);
      const panel = this.buildPanel(art, idx, initialTex, dims.w, dims.h);
      if (art.isUser) {
        panel.unfurlWave = this.state.mode === 'SOLID' ? 0 : 0.85;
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
          panel.mat.map = realTex;
          panel.mat.needsUpdate = true;
          oldTex.dispose();
        };
        img.src = art.url;
      }
    });

    // Dispose removed panels completely
    for (const [k, p] of existingByKey) {
      if (!keptKeys.has(k)) {
        this.disposePanel(p);
      }
    }

    this.panels = nextPanels;
    this.artworks = desired;

    if (this.state.focusedIdx >= this.panels.length) this.state.focusedIdx = -1;
    if (this.state.activeTickIdx >= this.panels.length) this.state.activeTickIdx = Math.max(0, this.panels.length - 1);

    if (focusUserDbId !== undefined) {
      const targetIdx = this.panels.findIndex((p) => p.art.dbId === focusUserDbId);
      if (targetIdx !== -1) {
        const artRoom = this.panels[targetIdx].art.room;
        if (this.state.filter !== 'ALL' && this.state.filter !== artRoom) {
          this.state.filter = artRoom;
        }
        this.navigateToPanel(targetIdx);
        return;
      }
    }

    this.emitHud();
  }

  applySettings(nextSettings: GallerySettings, nextTheme: JunoTheme): void {
    this.settings = { ...nextSettings, room_names: { ...nextSettings.room_names } };
    this.junoTheme = nextTheme;

    const bgHex = this.resolveBgColor();
    this.scene.background = new THREE.Color(bgHex);
    if (this.scene.fog instanceof THREE.Fog) {
      this.scene.fog.color.set(bgHex);
    }
    this.floorUniforms.uFogColor.value.set(bgHex);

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
  }

  setMode(newMode: GallerySpatialMode): void {
    if (this.state.mode === newMode) return;
    this.state.mode = newMode;
    this.state.focusedIdx = -1;
    this.state.targetSolidYaw = 0;
    this.emitHud();
  }

  setFilter(roomCode: GalleryFilter): void {
    this.state.filter = roomCode;
    this.state.focusedIdx = -1;
    this.emitHud();
  }

  clearFocus(): void {
    if (this.state.focusedIdx !== -1) {
      this.state.focusedIdx = -1;
      this.emitHud();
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
    } else {
      this.state.targetWalkZ = idx * 2.55;
    }

    this.state.focusedIdx = idx;
    this.state.activeTickIdx = idx;
    if (this.state.mode !== 'SOLID') {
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
    if (!uv || this.state.mode === 'SOLID') return;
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
    const meshes = this.panels.map((p) => p.mesh);
    const hits = this.raycaster.intersectObjects(meshes, false);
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
      if (this.state.mode === 'ORBIT') {
        this.state.targetOrbitAngle -= dx * 0.0052;
      } else if (this.state.mode === 'FAN') {
        this.state.targetFanAngle += dx * 0.006;
      } else if (this.state.mode === 'PINCH') {
        this.state.targetWalkZ -= dy * 0.022;
        this.state.targetWalkZ -= dx * 0.01;
      } else if (this.state.mode === 'SOLID') {
        this.state.targetSolidYaw = Math.max(-Math.PI * 0.5, Math.min(Math.PI * 0.5, this.state.targetSolidYaw + dx * 0.005));
        this.state.targetWalkZ -= dy * 0.02;
      } else if (this.state.mode === 'WARP') {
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
    if (this.state.mode === 'ORBIT') {
      this.state.targetOrbitAngle += delta * 0.0018;
    } else if (this.state.mode === 'FAN') {
      this.state.targetFanAngle += delta * 0.0022;
    } else {
      this.state.targetWalkZ += delta * 0.009;
    }
  };

  private onKeyDown = (e: KeyboardEvent) => {
    if (this.modalOpen) return;
    const tag = (document.activeElement?.tagName || '').toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

    if (e.key === 'Escape' && this.state.focusedIdx !== -1) {
      this.state.focusedIdx = -1;
      this.emitHud();
    } else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      const count = this.panels.length;
      if (count === 0) return;
      const dir = e.key === 'ArrowRight' ? 1 : -1;
      const base = this.state.focusedIdx !== -1 ? this.state.focusedIdx : this.state.activeTickIdx;
      for (let step = 1; step <= count; step++) {
        const next = (base + dir * step + count) % count;
        if (this.state.filter === 'ALL' || this.artworks[next].room === this.state.filter) {
          this.navigateToPanel(next);
          break;
        }
      }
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
    const rtSize = this.getReflectRTSize();
    this.reflectRT.setSize(rtSize.w, rtSize.h);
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
    const distV = (h * 0.5) / (tanHalfV * 0.58);
    const distH = (w * 0.5) / (tanHalfH * 0.68);
    return Math.max(4.8, distV, distH);
  }

  private updatePanelGeometry(panel: ArtworkPanel, dt: number, aeroDrag: number, pinchFactor: number): void {
    const pos = panel.geo.attributes.position as THREE.BufferAttribute;
    const arr = pos.array as Float32Array;
    const base = panel.basePos;

    if (this.state.mode === 'SOLID') {
      let dirty = false;
      for (let i = 0; i < pos.count; i++) {
        const i3 = i * 3;
        if (Math.abs(arr[i3] - base[i3]) > 0.0005 || Math.abs(arr[i3 + 2]) > 0.0005) {
          arr[i3] += (base[i3] - arr[i3]) * 0.18;
          arr[i3 + 1] += (base[i3 + 1] - arr[i3 + 1]) * 0.18;
          arr[i3 + 2] *= 0.82;
          dirty = true;
        }
      }
      if (dirty) {
        pos.needsUpdate = true;
        panel.geo.computeVertexNormals();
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

      let z = Math.sin(t * 1.35 + idxPhase + u * 1.4 + v * 2.1) * 0.032 * (0.35 + v * 0.65) * fabScale;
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
    panel.geo.computeVertexNormals();
  }

  private updateFloatingLabelPosition(activeIdx: number): void {
    const el = this.floatingLabelEl;
    if (!el) return;
    if (activeIdx < 0 || activeIdx >= this.panels.length || this.modalOpen) {
      el.classList.remove('visible');
      return;
    }

    const panel = this.panels[activeIdx];
    this.projVec.set(0, -panel.panelH * 0.5, 0);
    panel.group.localToWorld(this.projVec);
    this.projVec.project(this.camera);

    if (this.projVec.z > 1 || this.projVec.z < -1) {
      el.classList.remove('visible');
      return;
    }

    const sx = (this.projVec.x * 0.5 + 0.5) * this.viewW;
    const sy = (-this.projVec.y * 0.5 + 0.5) * this.viewH + 16;
    const clampedX = Math.max(120, Math.min(this.viewW - 120, sx));
    const clampedY = Math.max(70, Math.min(this.viewH - 96, sy));

    el.style.transform = `translate(${clampedX.toFixed(1)}px, ${clampedY.toFixed(1)}px) translate(-50%, 0)`;
    el.classList.add('visible');
  }

  private renderReflectionPass(): void {
    if (!this.settings.floor_visible || !this.settings.raytrace_enabled) return;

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
      Math.abs(this.state.targetWalkZ - this.state.walkZ) > 0.005;
    if (!isActivelyMoving && this.lastDrawTime > 0 && now - this.lastDrawTime < this.IDLE_FRAME_INTERVAL_MS) {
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

    const targetPinch = this.state.mode === 'PINCH' ? Math.min(1, Math.abs(this.state.walkVel) * 0.085) : 0;
    this.state.pinchIntensity += (targetPinch - this.state.pinchIntensity) * 0.12;

    const targetFov = this.settings.base_fov + (this.state.mode === 'PINCH' ? this.state.pinchIntensity * 5.5 : 0);
    if (Math.abs(this.camera.fov - targetFov) > 0.02) {
      this.camera.fov += (targetFov - this.camera.fov) * 0.1;
      this.camera.updateProjectionMatrix();
    }

    this.state.parallaxX += (this.state.pointerNormX - this.state.parallaxX) * 0.06;
    this.state.parallaxY += (this.state.pointerNormY - this.state.parallaxY) * 0.06;

    if (this.state.mode === 'ORBIT') {
      this.desiredCamPos.set(0, 0, 0);
      this.desiredCamLook.set(this.state.parallaxX * 0.55, -this.state.parallaxY * 0.28, -5);
    } else if (this.state.mode === 'FAN') {
      this.desiredCamPos.set(this.state.parallaxX * 0.45, 0.35 - this.state.parallaxY * 0.25, 11.4);
      this.desiredCamLook.set(0, 0, 0);
    } else if (this.state.mode === 'PINCH') {
      this.desiredCamPos.set(this.state.parallaxX * 0.22, -this.state.parallaxY * 0.14, 2.4);
      this.desiredCamLook.set(0, 0, -14);
    } else if (this.state.mode === 'SOLID') {
      if (this.state.focusedIdx !== -1 && this.panels[this.state.focusedIdx]) {
        const p = this.panels[this.state.focusedIdx];
        const side = p.idx % 2 === 0 ? -1 : 1;
        const inspectDist = this.getInspectDistance(p, 0.96);
        this.desiredCamPos.set(p.targetPos.x - side * inspectDist, 0.04, p.targetPos.z);
        this.desiredCamLook.set(p.targetPos.x, 0.04, p.targetPos.z);
      } else {
        this.desiredCamPos.set(0, 0, 2.0);
        this.desiredCamLook.set(
          Math.sin(this.state.solidYaw) * 8,
          -this.state.parallaxY * 0.2,
          2.0 - Math.cos(this.state.solidYaw) * 8
        );
      }
    } else {
      this.desiredCamPos.set(this.state.parallaxX * 0.35, -this.state.parallaxY * 0.2, 2.4);
      this.desiredCamLook.set(Math.sin(this.state.warpTwist) * 2.2, 0, -12);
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
    const isSolid = this.state.mode === 'SOLID';

    let aeroDrag = 0;
    if (this.state.mode === 'ORBIT') aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.orbitVel * 0.14));
    else if (this.state.mode === 'FAN') aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.fanVel * 0.14));
    else if (!isSolid) aeroDrag = Math.max(-0.45, Math.min(0.45, this.state.walkVel * 0.045));

    let closestFrontIdx = -1;
    let closestFrontScore = Infinity;

    for (let i = 0; i < count; i++) {
      const panel = this.panels[i];
      const matchesFilter = this.state.filter === 'ALL' || panel.art.room === this.state.filter;
      const isFocused = this.state.focusedIdx === i;

      panel.backingMesh.visible = isSolid;

      if (this.state.mode === 'ORBIT') {
        const r = Math.max(7.0, count * 0.36);
        const theta = i * stepAngle + this.state.orbitAngle;
        const x = Math.sin(theta) * r;
        const z = -Math.cos(theta) * r;
        if (isFocused) {
          const inspectDist = this.getInspectDistance(panel, 1.0);
          panel.targetPos.set(0, 0.06, -inspectDist);
          panel.targetRot.set(0, 0, 0);
          panel.targetScale = 1.0;
        } else {
          const push = this.state.focusedIdx !== -1 ? 1.18 : 1.0;
          panel.targetPos.set(x * push, 0, z * push);
          panel.targetRot.set(0, -theta, 0);
          panel.targetScale = matchesFilter ? 0.94 : 0.72;
        }
        const frontDist = Math.abs(Math.atan2(Math.sin(theta), Math.cos(theta)));
        if (matchesFilter && frontDist < closestFrontScore) {
          closestFrontScore = frontDist;
          closestFrontIdx = i;
        }
      } else if (this.state.mode === 'FAN') {
        const r = Math.max(4.0, count * 0.22);
        const theta = i * stepAngle + this.state.fanAngle;
        const x = Math.sin(theta) * r;
        const z = Math.cos(theta) * r;
        if (isFocused) {
          const inspectDist = this.getInspectDistance(panel, 1.0);
          panel.targetPos.set(0, 0.08, 11.4 - inspectDist);
          panel.targetRot.set(0, 0, 0);
          panel.targetScale = 1.0;
        } else {
          panel.targetPos.set(x, 0, z);
          panel.targetRot.set(0, theta + Math.PI * 0.38, 0);
          panel.targetScale = matchesFilter ? 0.92 : 0.68;
        }
        const frontDist = Math.abs(Math.atan2(Math.sin(theta), Math.cos(theta)));
        if (matchesFilter && frontDist < closestFrontScore) {
          closestFrontScore = frontDist;
          closestFrontIdx = i;
        }
      } else if (this.state.mode === 'PINCH') {
        let relZ = (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
        if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
        const z = -relZ;
        const depthNorm = Math.max(0, Math.min(1, -z / 26));
        const side = i % 2 === 0 ? -1 : 1;
        const taper = Math.max(0.55, 2.85 * (1 - depthNorm * 0.78) - this.state.pinchIntensity * 0.45);
        if (isFocused) {
          const inspectDist = this.getInspectDistance(panel, 1.0);
          panel.targetPos.set(0, 0.06, 2.4 - inspectDist);
          panel.targetRot.set(0, 0, 0);
          panel.targetScale = 1.0;
        } else {
          panel.targetPos.set(side * taper, 0, z);
          panel.targetRot.set(0, -side * (Math.PI * 0.44 - depthNorm * 0.12), 0);
          panel.targetScale = (matchesFilter ? 1 : 0.72) * (1 - depthNorm * 0.28);
        }
        const score = Math.abs(z + 3.8);
        if (matchesFilter && z < 0.2 && score < closestFrontScore) {
          closestFrontScore = score;
          closestFrontIdx = i;
        }
      } else if (this.state.mode === 'SOLID') {
        let relZ = (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
        if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
        const z = -relZ;
        const side = i % 2 === 0 ? -1 : 1;
        panel.targetPos.set(side * 2.85, 0, z);
        panel.targetRot.set(0, -side * Math.PI * 0.5, 0);
        panel.targetScale = matchesFilter ? 0.96 : 0.72;
        const score = Math.abs(z + 2.4);
        if (matchesFilter && z < 0.8 && score < closestFrontScore) {
          closestFrontScore = score;
          closestFrontIdx = i;
        }
      } else {
        let relZ = (((i * loopSpacing - this.state.walkZ) % totalLoopLen) + totalLoopLen) % totalLoopLen;
        if (relZ > totalLoopLen - loopSpacing * 1.5) relZ -= totalLoopLen;
        const z = -relZ;
        const side = i % 2 === 0 ? -1 : 1;
        const bendX = Math.sin(-z * 0.14) * this.state.warpTwist * 2.4;
        const twistRoll = -z * 0.055 * this.state.warpTwist;
        if (isFocused) {
          const inspectDist = this.getInspectDistance(panel, 1.0);
          panel.targetPos.set(0, 0.06, 2.4 - inspectDist);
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

      panel.group.position.lerp(panel.targetPos, 0.11);
      panel.group.rotation.x += (panel.targetRot.x - panel.group.rotation.x) * 0.11;
      panel.group.rotation.y += (panel.targetRot.y - panel.group.rotation.y) * 0.11;
      panel.group.rotation.z += (panel.targetRot.z - panel.group.rotation.z) * 0.11;
      panel.currentScale += (panel.targetScale - panel.currentScale) * 0.11;
      panel.group.scale.setScalar(panel.currentScale);

      const targetOpacity = matchesFilter
        ? this.state.focusedIdx !== -1 && !isFocused
          ? isSolid
            ? 0.14
            : 0.34
          : 1
        : 0.12;
      panel.mat.opacity += (targetOpacity - panel.mat.opacity) * 0.12;
      panel.backingMat.opacity = panel.mat.opacity;

      this.updatePanelGeometry(panel, dt, aeroDrag, this.state.pinchIntensity);
    }

    if (closestFrontIdx !== -1 && this.state.focusedIdx === -1 && closestFrontIdx !== this.state.activeTickIdx) {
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

    this.updateFloatingLabelPosition(labelIdx);
    this.renderReflectionPass();
    this.renderer.render(this.scene, this.camera);

    this.rafId = requestAnimationFrame(this.animate);
  };

  private externalPaused = false;

  private startLoop(): void {
    if (!this.destroyed && !this.externalPaused && !document.hidden && !this.windowBlurred && !this.rafId) {
      this.lastTime = performance.now();
      this.lastDrawTime = 0;
      this.rafId = requestAnimationFrame(this.animate);
    }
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
   * Full WebGL & GPU VRAM cleanup — releases every buffer, texture, render target, and context.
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

    this.backingMatBase.dispose();
    this.marbleTexture.dispose();
    this.floorGeo.dispose();
    this.floorMaterial.dispose();
    this.reflectRT.dispose();
    this.renderer.forceContextLoss();
    this.renderer.dispose();
    this.renderer.domElement.width = 0;
    this.renderer.domElement.height = 0;
    if (this.renderer.domElement.parentNode === this.container) {
      this.container.removeChild(this.renderer.domElement);
    }
  }
}
