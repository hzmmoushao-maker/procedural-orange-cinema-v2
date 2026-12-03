/**
 * procedural-orange-cinema-v2 — Three.js Minecraft-Style 3D Voxel White Hair Boy & Studio
 * Imports bundled offline Three.js ES module (../assets/vendor/three.module.min.js).
 * Matches hero_keyart.jpg & turnaround_sheet.jpg:
 *   - Multi-layered fluffy off-white 3D voxel hair cap + middle-part bangs + wild side/nape tufts
 *   - Tired half-lidded icy-blue eyes (#6FA6D6), coral blush across nose & cheeks (#D96B58),
 *     swappable facial expressions ('deadpan' | 'surprised' | 'skeptical' | 'smirk')
 *   - 3D voxel ears with jet-black circular hoop/stud earrings
 *   - Oversized crisp white voxel T-shirt with black collar trim & black half-sleeves + charcoal pants
 *   - Articulated shoulder/elbow/head rig + Blaze Orange (#F25114) accessories
 *   - Studio scene with desk, mechanical keyboard, glowing ring light, & live textured monitor
 */

import * as THREE_DEFAULT from '../assets/vendor/three.module.min.js';

const BLAZE_ORANGE = 0xf25114;
const BLAZE_ORANGE_HEX = '#F25114';

// Pixel-unit scale: 16 Minecraft pixels = 1.28 Three.js units (character ~2.65 units tall)
const U = 0.08;

function makeNearestTexture(canvas, THREE) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

function drawPixelRect(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w, h);
}

const VOXEL_MOUTH_STATES = ['closed', 'small', 'open', 'wide_o'];

function deriveVoxelMouthState(t = 0, rmsLevel = 0) {
  const rms = Math.max(0, Math.min(1, Number(rmsLevel) || 0));
  if (rms <= 0.05) return 'closed';
  const stepIdx = Math.max(0, Math.floor((Number(t) || 0) * 10));
  const syllableMod = 0.72 + 0.36 * Math.abs(Math.sin(stepIdx * 2.17 + 0.4));
  const eff = Math.max(0, Math.min(1, rms * syllableMod));
  let code = eff >= 0.72 ? 3 : eff >= 0.28 ? 2 : 1;
  if (stepIdx > 0 && (code === 2 || code === 3)) {
    const prevMod = 0.72 + 0.36 * Math.abs(Math.sin((stepIdx - 1) * 2.17 + 0.4));
    const prevEff = Math.max(0, Math.min(1, rms * prevMod));
    const prevCode = prevEff >= 0.72 ? 3 : prevEff >= 0.28 ? 2 : 1;
    if (prevCode === code && stepIdx % 2 === 1) {
      code = 1;
    }
  }
  return VOXEL_MOUTH_STATES[code];
}

function isVoxelBlinkAtTime(t = 0, periodSec = 3.2, blinkDurSec = 0.13) {
  const sec = Math.max(0, Number(t) || 0);
  if (sec < 0.4) return false;
  return (sec % periodSec) >= (periodSec - blinkDurSec);
}

/**
 * Paint a crisp 32x32 pixel-art White Hair Boy face texture supporting swappable expressions,
 * live 4-state talking mouth (`closed | small | open | wide_o`), and closed-eyelid blink.
 */
export function drawFaceTexture(target, expression = 'deadpan', opts = {}) {
  const ctx = typeof target?.getContext === 'function' ? target.getContext('2d') : target;
  if (!ctx) return;
  ctx.imageSmoothingEnabled = false;

  const blink = Boolean(opts.blink);
  const mouthState = opts.mouthState ?? null;

  // Base warm pale skin
  drawPixelRect(ctx, 0, 0, 32, 32, '#F3DDD2');
  // Subtle forehead & jaw shading
  drawPixelRect(ctx, 0, 0, 32, 3, '#E8CBBF');
  drawPixelRect(ctx, 0, 29, 32, 3, '#E2C0B2');
  drawPixelRect(ctx, 0, 0, 2, 32, '#E9CEC2');
  drawPixelRect(ctx, 30, 0, 2, 32, '#E9CEC2');

  // Signature coral-terracotta blush across nose bridge & cheeks
  drawPixelRect(ctx, 3, 18, 26, 4, '#DF7A68');
  drawPixelRect(ctx, 4, 19, 9, 3, '#D56452');
  drawPixelRect(ctx, 19, 19, 9, 3, '#D56452');
  drawPixelRect(ctx, 12, 18, 8, 3, '#D96B58');
  // Blush pixel hatch accents
  drawPixelRect(ctx, 5, 20, 1, 2, '#B94E3E');
  drawPixelRect(ctx, 8, 20, 1, 2, '#B94E3E');
  drawPixelRect(ctx, 23, 20, 1, 2, '#B94E3E');
  drawPixelRect(ctx, 26, 20, 1, 2, '#B94E3E');

  // Subtle pixel nose dot shadow
  drawPixelRect(ctx, 15, 20, 2, 1, '#C45B4B');

  // Thick taupe eyebrows
  if (expression === 'surprised') {
    drawPixelRect(ctx, 5, 8, 6, 2, '#8D7A72');
    drawPixelRect(ctx, 21, 8, 6, 2, '#8D7A72');
  } else if (expression === 'skeptical') {
    drawPixelRect(ctx, 5, 9, 6, 2, '#8D7A72');
    drawPixelRect(ctx, 21, 11, 6, 2, '#8D7A72');
  } else {
    drawPixelRect(ctx, 5, 10, 6, 2, '#8D7A72');
    drawPixelRect(ctx, 21, 10, 6, 2, '#8D7A72');
  }

  // Eyes (open vs closed-lid blink)
  if (blink) {
    // Smooth warm eyelid skin + subtle upper crease + dark sepia closed pixel lash
    drawPixelRect(ctx, 5, 13, 7, 3, '#EED3C6');
    drawPixelRect(ctx, 6, 13, 5, 1, '#D7B3A4');
    drawPixelRect(ctx, 5, 15, 7, 1, '#2A1A17');
    drawPixelRect(ctx, 6, 16, 5, 1, '#2A1A17');
    drawPixelRect(ctx, 5, 17, 7, 1, '#5C3A36');

    drawPixelRect(ctx, 20, 13, 7, 3, '#EED3C6');
    drawPixelRect(ctx, 21, 13, 5, 1, '#D7B3A4');
    drawPixelRect(ctx, 20, 15, 7, 1, '#2A1A17');
    drawPixelRect(ctx, 21, 16, 5, 1, '#2A1A17');
    drawPixelRect(ctx, 20, 17, 7, 1, '#5C3A36');
  } else if (expression === 'surprised') {
    // Wide open surprised eyes
    drawPixelRect(ctx, 5, 12, 7, 5, '#211917');
    drawPixelRect(ctx, 6, 13, 5, 3, '#FAF8F6');
    drawPixelRect(ctx, 7, 13, 3, 3, '#6FA6D6');
    drawPixelRect(ctx, 8, 14, 1, 1, '#1A1615');
    drawPixelRect(ctx, 7, 13, 1, 1, '#FFFFFF');

    drawPixelRect(ctx, 20, 12, 7, 5, '#211917');
    drawPixelRect(ctx, 21, 13, 5, 3, '#FAF8F6');
    drawPixelRect(ctx, 22, 13, 3, 3, '#6FA6D6');
    drawPixelRect(ctx, 23, 14, 1, 1, '#1A1615');
    drawPixelRect(ctx, 22, 13, 1, 1, '#FFFFFF');
  } else {
    const irisOffset = expression === 'skeptical' ? 1 : 0;
    // Left eye: heavy dark half-lid + sclera + icy-blue iris + dark under-eye line
    drawPixelRect(ctx, 5, 13, 7, 2, '#221917'); // thick upper lid
    drawPixelRect(ctx, 5, 15, 7, 2, '#FAF8F6'); // lower sclera
    drawPixelRect(ctx, 7 + irisOffset, 15, 3, 2, '#6FA6D6'); // icy-blue iris
    drawPixelRect(ctx, 7 + irisOffset, 15, 3, 1, '#477BA8'); // upper iris shadow
    drawPixelRect(ctx, 8 + irisOffset, 16, 1, 1, '#1D1817'); // pupil
    drawPixelRect(ctx, 7 + irisOffset, 16, 1, 1, '#EAF6FF'); // glint
    drawPixelRect(ctx, 5, 17, 7, 1, '#5C3A36'); // tired under-eye bag

    // Right eye
    drawPixelRect(ctx, 20, 13, 7, 2, '#221917');
    drawPixelRect(ctx, 20, 15, 7, 2, '#FAF8F6');
    drawPixelRect(ctx, 22 + irisOffset, 15, 3, 2, '#6FA6D6');
    drawPixelRect(ctx, 22 + irisOffset, 15, 3, 1, '#477BA8');
    drawPixelRect(ctx, 23 + irisOffset, 16, 1, 1, '#1D1817');
    drawPixelRect(ctx, 22 + irisOffset, 16, 1, 1, '#EAF6FF');
    drawPixelRect(ctx, 20, 17, 7, 1, '#5C3A36');
  }

  // Mouth: live lip-sync states take precedence when supplied
  if (mouthState === 'small') {
    drawPixelRect(ctx, 14, 24, 4, 2, '#3B2320');
    drawPixelRect(ctx, 15, 24, 2, 2, '#9E3D3A');
  } else if (mouthState === 'open') {
    drawPixelRect(ctx, 13, 23, 6, 4, '#3B2320');
    drawPixelRect(ctx, 14, 24, 4, 2, '#7E2E30');
    drawPixelRect(ctx, 15, 24, 2, 1, '#FAF5F0');
    drawPixelRect(ctx, 15, 25, 2, 1, '#E38984');
  } else if (mouthState === 'wide_o') {
    drawPixelRect(ctx, 14, 23, 4, 5, '#3B2320');
    drawPixelRect(ctx, 13, 24, 6, 3, '#3B2320');
    drawPixelRect(ctx, 14, 24, 4, 3, '#7E2E30');
    drawPixelRect(ctx, 15, 26, 2, 1, '#E38984');
  } else if (mouthState === 'closed' || !mouthState) {
    if (!mouthState && expression === 'surprised') {
      drawPixelRect(ctx, 14, 24, 4, 3, '#3B2320');
      drawPixelRect(ctx, 15, 25, 2, 1, '#B4534A');
    } else if (expression === 'smirk') {
      drawPixelRect(ctx, 13, 25, 4, 1, '#3B2320');
      drawPixelRect(ctx, 17, 24, 2, 1, '#3B2320');
    } else if (expression === 'skeptical') {
      drawPixelRect(ctx, 13, 25, 4, 1, '#3B2320');
      drawPixelRect(ctx, 17, 24, 1, 1, '#3B2320');
    } else {
      // Classic deadpan flat mouth
      drawPixelRect(ctx, 13, 25, 6, 1, '#3B2320');
    }
  }
}

function paintFaceCanvas(canvas, expression = 'deadpan', opts = {}) {
  drawFaceTexture(canvas, expression, opts);
}

function makeTorsoTexture(THREE) {
  const c = document.createElement('canvas');
  c.width = 32;
  c.height = 32;
  const ctx = c.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  drawPixelRect(ctx, 0, 0, 32, 32, '#F7F6F3');
  // Subtle oversized fabric fold shading
  drawPixelRect(ctx, 0, 26, 32, 6, '#EAE7DF');
  drawPixelRect(ctx, 6, 12, 3, 14, '#EFECE5');
  drawPixelRect(ctx, 22, 14, 4, 12, '#EFECE5');
  drawPixelRect(ctx, 10, 23, 12, 2, '#E2DFD6');
  // Printed black scoop collar line on chest
  drawPixelRect(ctx, 10, 0, 12, 3, '#1A1A1C');
  drawPixelRect(ctx, 11, 3, 10, 1, '#1A1A1C');
  return makeNearestTexture(c, THREE);
}

function makePantsTexture(THREE) {
  const c = document.createElement('canvas');
  c.width = 16;
  c.height = 32;
  const ctx = c.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  drawPixelRect(ctx, 0, 0, 16, 32, '#222326');
  drawPixelRect(ctx, 0, 0, 2, 32, '#1A1B1E');
  drawPixelRect(ctx, 14, 0, 2, 32, '#1A1B1E');
  drawPixelRect(ctx, 3, 6, 10, 2, '#18191C'); // cargo pocket seam
  drawPixelRect(ctx, 3, 16, 10, 2, '#191A1D');
  return makeNearestTexture(c, THREE);
}

function addBox(parent, w, h, d, material, pos = [0, 0, 0], rot = [0, 0, 0], castShadow = true) {
  const geo = new THREE.BoxGeometry(w, h, d);
  const mesh = new THREE.Mesh(geo, material);
  mesh.position.set(pos[0], pos[1], pos[2]);
  mesh.rotation.set(rot[0], rot[1], rot[2]);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

// Module-level reference used inside addBox helper if called with THREE
let THREE = THREE_DEFAULT;

/**
 * Build the articulated Minecraft-Style 3D Voxel White Hair Boy character rig.
 * Returns { root, joints, setExpression, setAccessory, setPose, update }.
 */
export function buildVoxelWhiteHairBoy(threeArg = THREE_DEFAULT, opts = {}) {
  THREE = threeArg || THREE_DEFAULT;

  const root = new THREE.Group();
  root.name = 'VoxelWhiteHairBoy';

  const bodyPivot = new THREE.Group();
  root.add(bodyPivot);

  // Materials
  const skinMat = new THREE.MeshStandardMaterial({ color: 0xf3ddd2, roughness: 0.78, metalness: 0.02 });
  const skinShadeMat = new THREE.MeshStandardMaterial({ color: 0xdfb9a9, roughness: 0.82, metalness: 0.02 });
  const hairLightMat = new THREE.MeshStandardMaterial({ color: 0xf3f1ec, roughness: 0.84, metalness: 0.02 });
  const hairBaseMat = new THREE.MeshStandardMaterial({ color: 0xe6e3db, roughness: 0.86, metalness: 0.02 });
  const hairShadeMat = new THREE.MeshStandardMaterial({ color: 0xd0cbc0, roughness: 0.88, metalness: 0.02 });
  const collarBlackMat = new THREE.MeshStandardMaterial({ color: 0x1a1a1c, roughness: 0.72, metalness: 0.06 });
  const earringMat = new THREE.MeshStandardMaterial({ color: 0x131214, roughness: 0.35, metalness: 0.45 });
  const shoeMat = new THREE.MeshStandardMaterial({ color: 0x2a1f1d, roughness: 0.75, metalness: 0.05 });
  const soleMat = new THREE.MeshStandardMaterial({ color: 0x181413, roughness: 0.85, metalness: 0.02 });
  const orangeMat = new THREE.MeshStandardMaterial({
    color: BLAZE_ORANGE,
    roughness: 0.42,
    metalness: 0.08,
    emissive: new THREE.Color(0x3a1002),
    emissiveIntensity: 0.35,
  });

  // Face dynamic canvas texture
  const faceCanvas = document.createElement('canvas');
  faceCanvas.width = 32;
  faceCanvas.height = 32;
  paintFaceCanvas(faceCanvas, opts.expression ?? 'deadpan', {
    mouthState: opts.mouthState ?? null,
    blink: Boolean(opts.blink),
  });
  const faceTex = makeNearestTexture(faceCanvas, THREE);
  const faceMat = new THREE.MeshStandardMaterial({ map: faceTex, roughness: 0.76, metalness: 0.02 });

  const torsoTex = makeTorsoTexture(THREE);
  const torsoFrontMat = new THREE.MeshStandardMaterial({ map: torsoTex, roughness: 0.82, metalness: 0.02 });
  const torsoWhiteMat = new THREE.MeshStandardMaterial({ color: 0xf7f6f3, roughness: 0.82, metalness: 0.02 });
  const pantsTex = makePantsTexture(THREE);
  const pantsMat = new THREE.MeshStandardMaterial({ map: pantsTex, roughness: 0.84, metalness: 0.03 });

  // Vertical layout (feet at y = 0)
  const legLen = 11 * U;      // 0.88
  const torsoH = 10.5 * U;    // 0.84
  const headSize = 8.6 * U;   // 0.688

  // --- LEGS ---
  const hipsGroup = new THREE.Group();
  hipsGroup.position.set(0, legLen, 0);
  bodyPivot.add(hipsGroup);

  function buildLeg(sideSign) {
    const legGroup = new THREE.Group();
    legGroup.position.set(sideSign * 2.25 * U, 0, 0);
    // Loose charcoal pants shaft
    addBox(legGroup, 4.1 * U, 8.8 * U, 4.3 * U, pantsMat, [0, -4.4 * U, 0]);
    // Dark shoe + sole
    addBox(legGroup, 4.2 * U, 1.7 * U, 4.8 * U, shoeMat, [0, -9.6 * U, 0.35 * U]);
    addBox(legGroup, 4.3 * U, 0.6 * U, 4.9 * U, soleMat, [0, -10.7 * U, 0.35 * U]);
    hipsGroup.add(legGroup);
    return legGroup;
  }
  const leftLegGroup = buildLeg(-1);
  const rightLegGroup = buildLeg(1);

  // --- TORSO (Oversized White Ringer Tee + 3D Black Collar Trim) ---
  const torsoGroup = new THREE.Group();
  torsoGroup.position.set(0, 0, 0);
  hipsGroup.add(torsoGroup);

  const torsoMats = [torsoWhiteMat, torsoWhiteMat, torsoWhiteMat, torsoWhiteMat, torsoFrontMat, torsoWhiteMat];
  const torsoMesh = new THREE.Mesh(new THREE.BoxGeometry(8.6 * U, torsoH, 4.8 * U), torsoMats);
  torsoMesh.position.set(0, torsoH * 0.5, 0);
  torsoMesh.castShadow = true;
  torsoMesh.receiveShadow = true;
  torsoGroup.add(torsoMesh);

  // Raised 3D black ringer collar rim around neck
  const collarY = torsoH + 0.15 * U;
  addBox(torsoGroup, 5.4 * U, 0.85 * U, 0.85 * U, collarBlackMat, [0, collarY, 1.9 * U]);
  addBox(torsoGroup, 5.4 * U, 0.85 * U, 0.85 * U, collarBlackMat, [0, collarY, -1.9 * U]);
  addBox(torsoGroup, 0.9 * U, 0.85 * U, 4.6 * U, collarBlackMat, [-2.25 * U, collarY, 0]);
  addBox(torsoGroup, 0.9 * U, 0.85 * U, 4.6 * U, collarBlackMat, [2.25 * U, collarY, 0]);

  // Neck
  addBox(torsoGroup, 3.0 * U, 1.4 * U, 3.0 * U, skinShadeMat, [0, torsoH + 0.5 * U, 0]);

  // --- ARMS (Articulated Shoulder + Oversized Black Half-Sleeve + Elbow + Forearm) ---
  function buildArm(sideSign) {
    const armGroup = new THREE.Group();
    armGroup.position.set(sideSign * 5.9 * U, torsoH - 1.3 * U, 0);
    torsoGroup.add(armGroup);

    // Oversized black short-sleeve cuff
    addBox(armGroup, 4.4 * U, 5.2 * U, 4.5 * U, collarBlackMat, [0, -1.7 * U, 0]);

    // Elbow pivot at bottom of black sleeve
    const forearmGroup = new THREE.Group();
    forearmGroup.position.set(0, -4.3 * U, 0);
    armGroup.add(forearmGroup);

    addBox(forearmGroup, 3.2 * U, 5.6 * U, 3.3 * U, skinMat, [0, -2.5 * U, 0]);

    // Hand attachment anchor (for holding Blaze Orange cards or props)
    const handAnchor = new THREE.Group();
    handAnchor.position.set(0, -5.2 * U, 0.5 * U);
    forearmGroup.add(handAnchor);

    // Optional held Blaze Orange card (toggled by pose)
    const heldCard = new THREE.Group();
    addBox(heldCard, 4.8 * U, 6.2 * U, 0.45 * U, torsoWhiteMat, [0, 0, 0]);
    addBox(heldCard, 4.0 * U, 1.3 * U, 0.55 * U, orangeMat, [0, 1.9 * U, 0.08 * U]);
    addBox(heldCard, 3.6 * U, 0.65 * U, 0.55 * U, collarBlackMat, [-0.2 * U, 0.2 * U, 0.08 * U]);
    addBox(heldCard, 2.8 * U, 0.55 * U, 0.55 * U, hairShadeMat, [-0.6 * U, -0.9 * U, 0.08 * U]);
    heldCard.position.set(0, -0.8 * U, 2.1 * U);
    heldCard.rotation.set(-0.28, 0.15 * sideSign, 0);
    heldCard.visible = false;
    handAnchor.add(heldCard);

    return { armGroup, forearmGroup, handAnchor, heldCard };
  }

  const leftArm = buildArm(-1);
  const rightArm = buildArm(1);

  // --- HEAD + MULTI-LAYERED 3D FLUFFY WHITE VOXEL HAIR + EARS & BLACK HOOPS ---
  const headGroup = new THREE.Group();
  headGroup.position.set(0, torsoH + 1.0 * U, 0);
  torsoGroup.add(headGroup);

  const headCenterY = headSize * 0.5;
  const headMeshMats = [skinMat, skinMat, hairBaseMat, skinShadeMat, faceMat, hairBaseMat];
  const headBox = new THREE.Mesh(new THREE.BoxGeometry(headSize, headSize, headSize), headMeshMats);
  headBox.position.set(0, headCenterY, 0);
  headBox.castShadow = true;
  headBox.receiveShadow = true;
  headGroup.add(headBox);

  // Ears + Jet-Black Circular Hoop/Stud Earrings
  for (const side of [-1, 1]) {
    const earX = side * (headSize * 0.5 + 0.52 * U);
    addBox(headGroup, 1.15 * U, 2.5 * U, 1.7 * U, skinMat, [earX, headCenterY - 0.7 * U, -0.2 * U]);
    addBox(headGroup, 0.6 * U, 1.4 * U, 0.9 * U, skinShadeMat, [earX + side * 0.32 * U, headCenterY - 0.7 * U, -0.1 * U]);

    // Chunky voxel black hoop earring dangling clearly below earlobe / headphone cup
    const hoopGroup = new THREE.Group();
    hoopGroup.position.set(earX + side * 0.35 * U, headCenterY - 2.75 * U, 0.05 * U);
    addBox(hoopGroup, 0.72 * U, 0.45 * U, 1.55 * U, earringMat, [0, 0.6 * U, 0]);
    addBox(hoopGroup, 0.72 * U, 0.45 * U, 1.55 * U, earringMat, [0, -0.6 * U, 0]);
    addBox(hoopGroup, 0.72 * U, 1.4 * U, 0.45 * U, earringMat, [0, 0, 0.56 * U]);
    addBox(hoopGroup, 0.72 * U, 1.4 * U, 0.45 * U, earringMat, [0, 0, -0.56 * U]);
    headGroup.add(hoopGroup);
  }

  // Multi-layered Fluffy Off-White 3D Voxel Hair Group
  const hairGroup = new THREE.Group();
  headGroup.add(hairGroup);

  const halfH = headSize * 0.5;
  // 1) Crown core cap + tousled staggered top tufts (never a flat box!)
  addBox(hairGroup, 9.6 * U, 2.1 * U, 9.4 * U, hairBaseMat, [0, headSize + 0.55 * U, -0.1 * U]);
  addBox(hairGroup, 7.2 * U, 1.5 * U, 7.6 * U, hairLightMat, [0.3 * U, headSize + 1.8 * U, -0.2 * U]);
  // Crown tousled cowlicks
  addBox(hairGroup, 2.6 * U, 1.6 * U, 2.8 * U, hairLightMat, [-2.2 * U, headSize + 2.3 * U, 0.9 * U], [0.1, 0, 0.16]);
  addBox(hairGroup, 2.8 * U, 1.5 * U, 2.6 * U, hairLightMat, [2.1 * U, headSize + 2.2 * U, -0.6 * U], [-0.08, 0, -0.14]);
  addBox(hairGroup, 2.2 * U, 1.4 * U, 2.4 * U, hairBaseMat, [-0.4 * U, headSize + 2.6 * U, -1.8 * U]);

  // 2) Signature Middle-Part Swooping Front Bangs (leaving central forehead + brows clearly visible)
  addBox(hairGroup, 3.4 * U, 3.0 * U, 1.5 * U, hairLightMat, [-2.6 * U, headSize - 0.5 * U, halfH + 0.45 * U], [0.12, 0.14, 0.08]);
  addBox(hairGroup, 2.2 * U, 2.6 * U, 1.4 * U, hairBaseMat, [-3.9 * U, headSize - 1.6 * U, halfH + 0.25 * U], [0.08, 0.18, 0.16]);
  addBox(hairGroup, 3.4 * U, 3.0 * U, 1.5 * U, hairLightMat, [2.6 * U, headSize - 0.5 * U, halfH + 0.45 * U], [0.12, -0.14, -0.08]);
  addBox(hairGroup, 2.2 * U, 2.6 * U, 1.4 * U, hairBaseMat, [3.9 * U, headSize - 1.6 * U, halfH + 0.25 * U], [0.08, -0.18, -0.16]);
  // Inner middle-part micro tips
  addBox(hairGroup, 1.5 * U, 1.7 * U, 1.1 * U, hairLightMat, [-1.3 * U, headSize - 0.8 * U, halfH + 0.55 * U]);
  addBox(hairGroup, 1.5 * U, 1.7 * U, 1.1 * U, hairLightMat, [1.3 * U, headSize - 0.8 * U, halfH + 0.55 * U]);

  // 3) Wild Flared Side & Temple Tufts (left & right)
  for (const side of [-1, 1]) {
    addBox(hairGroup, 1.5 * U, 5.2 * U, 8.6 * U, hairBaseMat, [side * (halfH + 0.4 * U), headCenterY + 1.5 * U, -0.4 * U]);
    addBox(hairGroup, 1.8 * U, 2.2 * U, 2.4 * U, hairLightMat, [side * (halfH + 1.1 * U), headCenterY + 2.8 * U, 1.3 * U], [0, 0, -side * 0.24]);
    addBox(hairGroup, 1.9 * U, 2.1 * U, 2.6 * U, hairLightMat, [side * (halfH + 1.3 * U), headCenterY + 0.7 * U, -1.6 * U], [0, 0, -side * 0.28]);
    addBox(hairGroup, 1.6 * U, 2.0 * U, 2.2 * U, hairShadeMat, [side * (halfH + 0.9 * U), headCenterY - 1.5 * U, -2.5 * U], [0, 0, -side * 0.22]);
  }

  // 4) Fluffy Back & Nape Curls
  addBox(hairGroup, 9.6 * U, 8.8 * U, 1.6 * U, hairBaseMat, [0, headCenterY + 0.3 * U, -(halfH + 0.55 * U)]);
  addBox(hairGroup, 3.2 * U, 3.0 * U, 1.7 * U, hairShadeMat, [-3.0 * U, headCenterY - 3.6 * U, -(halfH + 0.7 * U)], [-0.15, 0, 0.2]);
  addBox(hairGroup, 3.4 * U, 2.8 * U, 1.8 * U, hairLightMat, [0, headCenterY - 3.8 * U, -(halfH + 0.85 * U)], [-0.18, 0, 0]);
  addBox(hairGroup, 3.2 * U, 3.0 * U, 1.7 * U, hairShadeMat, [3.0 * U, headCenterY - 3.6 * U, -(halfH + 0.7 * U)], [-0.15, 0, -0.2]);

  // --- ACCESSORIES ('none' | 'headphones' | 'glasses' | 'hoodie') ---
  const accessories = {};

  // Headphones with Blaze Orange #F25114 earcup rings (positioned slightly higher so black earrings stay visible below!)
  const headphonesGroup = new THREE.Group();
  addBox(headphonesGroup, 11.4 * U, 1.0 * U, 1.5 * U, collarBlackMat, [0, headSize + 2.7 * U, -0.25 * U]);
  for (const side of [-1, 1]) {
    addBox(headphonesGroup, 1.0 * U, 4.6 * U, 1.3 * U, collarBlackMat, [side * (halfH + 1.65 * U), headCenterY + 2.0 * U, -0.25 * U]);
    addBox(headphonesGroup, 1.5 * U, 3.3 * U, 3.3 * U, collarBlackMat, [side * (halfH + 1.75 * U), headCenterY + 0.25 * U, -0.25 * U]);
    addBox(headphonesGroup, 0.45 * U, 2.3 * U, 2.3 * U, orangeMat, [side * (halfH + 2.48 * U), headCenterY + 0.25 * U, -0.25 * U]);
  }
  headphonesGroup.visible = false;
  headGroup.add(headphonesGroup);
  accessories.headphones = headphonesGroup;

  // Glasses with Blaze Orange temple tips
  const glassesGroup = new THREE.Group();
  const lensMat = new THREE.MeshStandardMaterial({
    color: 0xd9ecfa,
    transparent: true,
    opacity: 0.32,
    roughness: 0.12,
    metalness: 0.15,
  });
  const frameZ = halfH + 0.68 * U;
  const eyeY = headCenterY - 0.25 * U;
  // Bridge & rims
  addBox(glassesGroup, 1.6 * U, 0.4 * U, 0.35 * U, collarBlackMat, [0, eyeY + 0.65 * U, frameZ]);
  for (const side of [-1, 1]) {
    const cx = side * 2.15 * U;
    addBox(glassesGroup, 2.9 * U, 1.8 * U, 0.15 * U, lensMat, [cx, eyeY, frameZ - 0.05 * U], [0, 0, 0], false);
    addBox(glassesGroup, 3.2 * U, 0.4 * U, 0.4 * U, collarBlackMat, [cx, eyeY + 0.9 * U, frameZ]);
    addBox(glassesGroup, 3.2 * U, 0.35 * U, 0.4 * U, collarBlackMat, [cx, eyeY - 0.9 * U, frameZ]);
    addBox(glassesGroup, 0.38 * U, 2.1 * U, 0.4 * U, collarBlackMat, [cx - 1.5 * U, eyeY, frameZ]);
    addBox(glassesGroup, 0.38 * U, 2.1 * U, 0.4 * U, collarBlackMat, [cx + 1.5 * U, eyeY, frameZ]);
    // Temple arm + Blaze Orange tip
    addBox(glassesGroup, 0.35 * U, 0.4 * U, 6.2 * U, collarBlackMat, [side * (halfH + 0.55 * U), eyeY + 0.5 * U, frameZ - 3.2 * U]);
    addBox(glassesGroup, 0.42 * U, 0.5 * U, 1.6 * U, orangeMat, [side * (halfH + 0.58 * U), eyeY + 0.45 * U, frameZ - 6.2 * U]);
  }
  glassesGroup.visible = false;
  headGroup.add(glassesGroup);
  accessories.glasses = glassesGroup;

  // Hoodie neck & Blaze Orange drawstrings
  const hoodieGroup = new THREE.Group();
  addBox(hoodieGroup, 9.2 * U, 2.2 * U, 4.4 * U, collarBlackMat, [0, torsoH - 0.3 * U, -1.6 * U], [-0.22, 0, 0]);
  addBox(hoodieGroup, 0.5 * U, 3.8 * U, 0.5 * U, orangeMat, [-1.4 * U, torsoH - 1.8 * U, 2.65 * U], [0, 0, 0.05]);
  addBox(hoodieGroup, 0.5 * U, 3.8 * U, 0.5 * U, orangeMat, [1.4 * U, torsoH - 1.8 * U, 2.65 * U], [0, 0, -0.05]);
  hoodieGroup.visible = false;
  torsoGroup.add(hoodieGroup);
  accessories.hoodie = hoodieGroup;

  let currentExpr = opts.expression ?? 'deadpan';
  let currentMouthState = opts.mouthState ?? null;
  let currentBlink = Boolean(opts.blink);
  let currentAcc = 'none';

  function setExpression(exprOrOpts, extraOpts = {}) {
    let nextExpr = currentExpr;
    let nextMouth = currentMouthState;
    let nextBlink = currentBlink;

    if (typeof exprOrOpts === 'string') {
      if (exprOrOpts) nextExpr = exprOrOpts;
      if (extraOpts && typeof extraOpts === 'object') {
        if (extraOpts.mouthState !== undefined) nextMouth = extraOpts.mouthState;
        if (typeof extraOpts.blink === 'boolean') nextBlink = extraOpts.blink;
      }
    } else if (exprOrOpts && typeof exprOrOpts === 'object') {
      if (exprOrOpts.expression) nextExpr = exprOrOpts.expression;
      if (exprOrOpts.mouthState !== undefined) nextMouth = exprOrOpts.mouthState;
      if (typeof exprOrOpts.blink === 'boolean') nextBlink = exprOrOpts.blink;
    }

    if (nextExpr === currentExpr && nextMouth === currentMouthState && nextBlink === currentBlink) {
      return;
    }
    currentExpr = nextExpr;
    currentMouthState = nextMouth;
    currentBlink = nextBlink;
    paintFaceCanvas(faceCanvas, currentExpr, {
      mouthState: currentMouthState,
      blink: currentBlink,
    });
    faceTex.needsUpdate = true;
  }

  function setAccessory(acc = 'none') {
    currentAcc = acc;
    for (const [k, grp] of Object.entries(accessories)) {
      grp.visible = k === acc;
    }
  }
  if (opts.accessory) setAccessory(opts.accessory);

  function setPose(pose = 'idle_slouch', t = 0) {
    const breath = Math.sin(t * 2.6);
    leftArm.heldCard.visible = false;
    rightArm.heldCard.visible = false;

    // Reset neutral base
    hipsGroup.position.y = legLen + breath * 0.014;
    torsoGroup.rotation.set(0.05, 0, 0);
    headGroup.rotation.set(0.04 + breath * 0.018, 0, 0);
    leftArm.armGroup.rotation.set(0.06, 0, 0.12);
    leftArm.forearmGroup.rotation.set(-0.22, 0, 0);
    rightArm.armGroup.rotation.set(0.06, 0, -0.12);
    rightArm.forearmGroup.rotation.set(-0.22, 0, 0);
    leftLegGroup.rotation.set(0, 0, 0.03);
    rightLegGroup.rotation.set(0, 0, -0.03);

    if (typeof pose === 'string') {
      if (pose === 'wave') {
        rightArm.armGroup.rotation.set(-0.22, 0, 2.42);
        rightArm.forearmGroup.rotation.set(0, 0, Math.sin(t * 7.5) * 0.32 + 0.18);
        leftArm.armGroup.rotation.set(0.14, 0, -0.14);
        headGroup.rotation.set(-0.04, 0.12, -0.06);
      } else if (pose === 'type_desk') {
        torsoGroup.rotation.set(0.12, 0, 0);
        leftArm.armGroup.rotation.set(-0.85, -0.18, -0.08);
        leftArm.forearmGroup.rotation.set(-0.68 + Math.sin(t * 16) * 0.08, 0, 0);
        rightArm.armGroup.rotation.set(-0.85, 0.18, 0.08);
        rightArm.forearmGroup.rotation.set(-0.68 + Math.cos(t * 17) * 0.08, 0, 0);
      } else if (pose === 'point_monitor') {
        // Turns slightly toward monitor on +X and extends right arm OUTWARD (+Z rotation!) cleanly toward screen
        torsoGroup.rotation.set(0.04, 0.20, 0);
        headGroup.rotation.set(-0.02 + breath * 0.02, 0.24, -0.03);
        rightArm.armGroup.rotation.set(0.08, 0.28, 1.18);
        rightArm.forearmGroup.rotation.set(0, 0.14, 0.20 + Math.sin(t * 3.8) * 0.04);
        leftArm.armGroup.rotation.set(0.12, 0, -0.16);
        leftArm.forearmGroup.rotation.set(-0.32, 0, 0);
      } else if (pose === 'hold_card') {
        torsoGroup.rotation.set(0.03, -0.08, 0);
        headGroup.rotation.set(0.02, -0.10, 0.03);
        rightArm.armGroup.rotation.set(-0.92, -0.12, 0.24);
        rightArm.forearmGroup.rotation.set(-0.48, 0.18, 0);
        rightArm.heldCard.visible = true;
      } else {
        // idle_slouch: hand relaxed / slight shift
        leftArm.armGroup.rotation.set(0.12, 0, -0.14 - Math.sin(t * 1.9) * 0.02);
        rightArm.armGroup.rotation.set(0.08, 0, 0.16 + Math.sin(t * 1.9) * 0.02);
      }
    } else if (pose && typeof pose === 'object') {
      if (pose.headYaw !== undefined) headGroup.rotation.y = pose.headYaw;
      if (pose.headPitch !== undefined) headGroup.rotation.x = pose.headPitch;
      if (pose.headRoll !== undefined) headGroup.rotation.z = pose.headRoll;
      if (pose.torsoRot) torsoGroup.rotation.set(...pose.torsoRot);
      if (pose.leftShoulder) leftArm.armGroup.rotation.set(...pose.leftShoulder);
      if (pose.rightShoulder) rightArm.armGroup.rotation.set(...pose.rightShoulder);
      if (pose.leftElbow !== undefined) leftArm.forearmGroup.rotation.x = pose.leftElbow;
      if (pose.rightElbow !== undefined) rightArm.forearmGroup.rotation.x = pose.rightElbow;
      if (pose.holdCard) {
        rightArm.heldCard.visible = true;
      }
    }
  }

  setPose(opts.pose ?? 'point_monitor', 0);

  return {
    root,
    joints: {
      bodyPivot,
      hipsGroup,
      torsoGroup,
      headGroup,
      leftArmGroup: leftArm.armGroup,
      leftForearmGroup: leftArm.forearmGroup,
      leftHandAnchor: leftArm.handAnchor,
      rightArmGroup: rightArm.armGroup,
      rightForearmGroup: rightArm.forearmGroup,
      rightHandAnchor: rightArm.handAnchor,
      leftLegGroup,
      rightLegGroup,
    },
    setExpression,
    setAccessory,
    setPose,
    getState: () => ({
      expression: currentExpr,
      mouthState: currentMouthState ?? 'closed',
      blink: currentBlink,
      accessory: currentAcc,
    }),
  };
}

/**
 * Create a full 3D Voxel Studio Stage on `canvas` with White Hair Boy, minimalist studio desk,
 * matte mechanical keyboard with Blaze Orange accent caps, glowing ring light, and live
 * textured monitor. Supports 'daylight_paper' & 'dark_studio' themes and 16:9 / 3:4 / 9:16.
 */
export function createVoxelStudioScene(canvas, opts = {}) {
  THREE = opts.THREE || THREE_DEFAULT;

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
  });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 16 / 9, 0.1, 80);

  let currentTheme = opts.theme === 'daylight_paper' ? 'daylight_paper' : 'dark_studio';
  let currentAspect = opts.aspect ?? '16:9';

  // --- LIGHTING ---
  const hemiLight = new THREE.HemisphereLight(0xfefbf4, 0x3b3530, 0.85);
  scene.add(hemiLight);

  const keyLight = new THREE.DirectionalLight(0xfff5e8, 2.2);
  keyLight.position.set(-2.8, 5.2, 4.4);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 0.5;
  keyLight.shadow.camera.far = 16;
  keyLight.shadow.camera.left = -4;
  keyLight.shadow.camera.right = 4;
  keyLight.shadow.camera.top = 4;
  keyLight.shadow.camera.bottom = -2;
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0xbcd8f2, 0.65);
  fillLight.position.set(3.8, 2.4, 2.5);
  scene.add(fillLight);

  const orangeRimLight = new THREE.SpotLight(BLAZE_ORANGE, 7.5, 14, Math.PI / 4, 0.6, 1.4);
  orangeRimLight.position.set(2.4, 3.4, -2.2);
  orangeRimLight.target.position.set(-0.3, 1.4, 0);
  scene.add(orangeRimLight);
  scene.add(orangeRimLight.target);

  // --- STUDIO FLOOR & CYCLORAMA BACKDROP ---
  const floorMat = new THREE.MeshStandardMaterial({ color: 0x161514, roughness: 0.82, metalness: 0.04 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(28, 24), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  // Subtle architectural grid strip lines on studio floor
  const studioGridGroup = new THREE.Group();
  const gridMat = new THREE.MeshBasicMaterial({ color: 0x2e2b29, transparent: true, opacity: 0.45 });
  for (let gx = -5; gx <= 5; gx += 1.0) {
    const line = new THREE.Mesh(new THREE.PlaneGeometry(0.012, 12), gridMat);
    line.rotation.x = -Math.PI / 2;
    line.position.set(gx, 0.002, -1);
    studioGridGroup.add(line);
  }
  for (let gz = -6; gz <= 4; gz += 1.0) {
    const line = new THREE.Mesh(new THREE.PlaneGeometry(12, 0.012), gridMat);
    line.rotation.x = -Math.PI / 2;
    line.position.set(0, 0.002, gz);
    studioGridGroup.add(line);
  }
  scene.add(studioGridGroup);

  // --- STUDIO DESK + PROPS ---
  const studioDesk = new THREE.Group();
  studioDesk.position.set(0.68, 0, -0.18);
  scene.add(studioDesk);

  const deskTopMat = new THREE.MeshStandardMaterial({ color: 0x292624, roughness: 0.62, metalness: 0.08 });
  const deskLegMat = new THREE.MeshStandardMaterial({ color: 0x171615, roughness: 0.45, metalness: 0.55 });
  const deskPadMat = new THREE.MeshStandardMaterial({ color: 0x1e1d1e, roughness: 0.88, metalness: 0.02 });
  const accentOrangeMat = new THREE.MeshStandardMaterial({
    color: BLAZE_ORANGE,
    roughness: 0.35,
    metalness: 0.1,
    emissive: new THREE.Color(BLAZE_ORANGE),
    emissiveIntensity: 0.25,
  });

  const deskTopY = 0.96;
  // Tabletop slab
  addBox(studioDesk, 2.25, 0.08, 1.08, deskTopMat, [0, deskTopY, 0]);
  // Desk legs
  for (const lx of [-1.0, 1.0]) {
    for (const lz of [-0.42, 0.42]) {
      addBox(studioDesk, 0.07, deskTopY - 0.04, 0.07, deskLegMat, [lx, (deskTopY - 0.04) * 0.5, lz]);
    }
  }
  // Desk mat
  addBox(studioDesk, 1.15, 0.012, 0.56, deskPadMat, [-0.15, deskTopY + 0.046, 0.12]);

  // Matte Mechanical Keyboard with Blaze Orange Esc & Enter keycaps
  const kbGroup = new THREE.Group();
  kbGroup.position.set(-0.18, deskTopY + 0.068, 0.18);
  kbGroup.rotation.y = 0.08;
  studioDesk.add(kbGroup);

  const kbBaseMat = new THREE.MeshStandardMaterial({ color: 0x1c1b1d, roughness: 0.5, metalness: 0.2 });
  const keyDarkMat = new THREE.MeshStandardMaterial({ color: 0x353336, roughness: 0.65, metalness: 0.05 });
  const keyLightMat = new THREE.MeshStandardMaterial({ color: 0xe6e2da, roughness: 0.65, metalness: 0.02 });
  addBox(kbGroup, 0.58, 0.032, 0.22, kbBaseMat, [0, 0, 0]);

  // Keycap grid
  for (let row = 0; row < 4; row++) {
    for (let col = 0; col < 12; col++) {
      if (row === 3 && col >= 4 && col <= 7) continue; // Spacebar slot
      const kx = -0.245 + col * 0.044;
      const kz = -0.068 + row * 0.044;
      const isEsc = row === 0 && col === 0;
      const isEnter = row === 2 && col === 11;
      const mat = (isEsc || isEnter) ? accentOrangeMat : (col === 0 || col === 11 ? keyDarkMat : keyLightMat);
      addBox(kbGroup, 0.035, 0.022, 0.035, mat, [kx, 0.024, kz]);
    }
  }
  // Spacebar
  addBox(kbGroup, 0.19, 0.022, 0.036, keyLightMat, [-0.005, 0.024, 0.064]);

  // Blaze Orange studio mug on desk left corner
  const mug = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.06, 0.14, 16), accentOrangeMat);
  mug.position.set(-0.88, deskTopY + 0.11, 0.22);
  mug.castShadow = true;
  studioDesk.add(mug);

  // --- LIVE TEXTURED STUDIO MONITOR ---
  const monitorGroup = new THREE.Group();
  monitorGroup.position.set(0.28, deskTopY + 0.04, -0.22);
  monitorGroup.rotation.y = -0.34;
  studioDesk.add(monitorGroup);

  // Monitor stand + VESA arm
  addBox(monitorGroup, 0.36, 0.025, 0.24, deskLegMat, [0, 0.012, 0]);
  addBox(monitorGroup, 0.07, 0.42, 0.06, deskLegMat, [0, 0.22, -0.06]);
  // Monitor chassis bezel
  addBox(monitorGroup, 1.38, 0.82, 0.06, kbBaseMat, [0, 0.62, 0]);
  // Blaze Orange indicator strip along top rear bezel
  addBox(monitorGroup, 0.42, 0.025, 0.07, accentOrangeMat, [0.35, 1.03, -0.01]);

  // Live screen canvas & dynamic texture
  const screenCanvas = document.createElement('canvas');
  screenCanvas.width = 640;
  screenCanvas.height = 380;
  const screenTex = new THREE.CanvasTexture(screenCanvas);
  screenTex.colorSpace = THREE.SRGBColorSpace;
  const screenMat = new THREE.MeshStandardMaterial({
    map: screenTex,
    emissive: new THREE.Color(0xffffff),
    emissiveMap: screenTex,
    emissiveIntensity: 0.72,
    roughness: 0.22,
    metalness: 0.05,
  });
  const screenPlane = new THREE.Mesh(new THREE.PlaneGeometry(1.28, 0.72), screenMat);
  screenPlane.position.set(0, 0.62, 0.034);
  monitorGroup.add(screenPlane);

  let customMonitorSource = null;

  function drawDefaultMonitorScreen(t = 0) {
    const ctx = screenCanvas.getContext('2d');
    const w = screenCanvas.width;
    const h = screenCanvas.height;

    ctx.fillStyle = '#141314';
    ctx.fillRect(0, 0, w, h);

    // Top studio bar
    ctx.fillStyle = '#1E1D1F';
    ctx.fillRect(0, 0, w, 40);
    ctx.fillStyle = BLAZE_ORANGE_HEX;
    ctx.fillRect(18, 12, 16, 16);
    ctx.fillStyle = '#F3EFE6';
    ctx.font = 'bold 15px Inter, sans-serif';
    ctx.fillText('ORANGE CINEMA // LIVE TIMELINE', 46, 25);

    // Metric KPI card on left
    ctx.fillStyle = '#201E20';
    ctx.fillRect(22, 58, 220, 145);
    ctx.fillStyle = BLAZE_ORANGE_HEX;
    ctx.fillRect(22, 58, 220, 6);
    ctx.fillStyle = '#EAE6DD';
    ctx.font = 'bold 46px Inter, sans-serif';
    ctx.fillText('+340%', 40, 126);
    ctx.fillStyle = '#9C958B';
    ctx.font = 'bold 14px Inter, sans-serif';
    ctx.fillText('RETENTION VELOCITY', 40, 160);

    // Live animated Blaze Orange curve on right
    ctx.fillStyle = '#1A191B';
    ctx.fillRect(262, 58, 356, 145);
    ctx.strokeStyle = 'rgba(243,239,230,0.08)';
    ctx.lineWidth = 1;
    for (let gy = 86; gy < 195; gy += 28) {
      ctx.beginPath();
      ctx.moveTo(276, gy);
      ctx.lineTo(604, gy);
      ctx.stroke();
    }

    ctx.strokeStyle = BLAZE_ORANGE_HEX;
    ctx.lineWidth = 4;
    ctx.beginPath();
    for (let i = 0; i <= 40; i++) {
      const u = i / 40;
      const px = 278 + u * 322;
      const py = 152 - Math.sin(u * 4.5 + t * 2.2) * 32 - u * 36;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.stroke();

    // Bottom NLE track bars
    ctx.fillStyle = '#1E1D1E';
    ctx.fillRect(22, 224, 596, 134);
    const tracks = [
      { y: 244, x: 40, bw: 185, c: BLAZE_ORANGE_HEX, lbl: 'CAM 2.5D WHIP' },
      { y: 280, x: 140, bw: 260, c: '#6FA6D6', lbl: 'IP INTERACTION' },
      { y: 316, x: 80, bw: 390, c: '#E7E2D8', lbl: 'VOXEL STUDIO 3D' },
    ];
    for (const tr of tracks) {
      ctx.fillStyle = tr.c;
      ctx.fillRect(tr.x, tr.y, tr.bw, 22);
      ctx.fillStyle = '#141314';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.fillText(tr.lbl, tr.x + 10, tr.y + 15);
    }
    // Animated playhead
    const playX = 48 + ((t * 95) % 520);
    ctx.strokeStyle = BLAZE_ORANGE_HEX;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(playX, 232);
    ctx.lineTo(playX, 350);
    ctx.stroke();

    screenTex.needsUpdate = true;
  }

  function setMonitorTexture(source) {
    if (!source) {
      customMonitorSource = null;
      screenMat.map = screenTex;
      screenMat.emissiveMap = screenTex;
      screenMat.needsUpdate = true;
      return;
    }
    if (typeof source === 'string') {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => {
        const tex = new THREE.Texture(img);
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.needsUpdate = true;
        customMonitorSource = tex;
        screenMat.map = tex;
        screenMat.emissiveMap = tex;
        screenMat.needsUpdate = true;
      };
      img.src = source;
      return;
    }
    const tex = source instanceof THREE.Texture ? source : new THREE.Texture(source);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    customMonitorSource = tex;
    screenMat.map = tex;
    screenMat.emissiveMap = tex;
    screenMat.needsUpdate = true;
  }

  // --- GLOWING STUDIO RING LIGHT ---
  const ringStand = new THREE.Group();
  ringStand.position.set(1.36, 0, -0.78);
  ringStand.rotation.y = -0.55;
  scene.add(ringStand);

  addBox(ringStand, 0.34, 0.04, 0.34, deskLegMat, [0, 0.02, 0]);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.028, 2.02, 12), deskLegMat);
  pole.position.set(0, 1.01, 0);
  pole.castShadow = true;
  ringStand.add(pole);

  const ringGlowMat = new THREE.MeshStandardMaterial({
    color: 0xfff8ef,
    emissive: new THREE.Color(0xfff1dc),
    emissiveIntensity: 1.85,
    roughness: 0.2,
  });
  const ringTorus = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.032, 14, 36), ringGlowMat);
  ringTorus.position.set(0, 2.28, 0.04);
  ringStand.add(ringTorus);

  const ringOrangeOuter = new THREE.Mesh(new THREE.TorusGeometry(0.365, 0.016, 12, 36), accentOrangeMat);
  ringOrangeOuter.position.set(0, 2.28, 0.035);
  ringStand.add(ringOrangeOuter);

  const ringPointLight = new THREE.PointLight(0xffead2, 2.8, 6.5, 1.6);
  ringPointLight.position.set(1.26, 2.28, -0.64);
  scene.add(ringPointLight);

  // --- WHITE HAIR BOY VOXEL CHARACTER ---
  const boy = buildVoxelWhiteHairBoy(THREE, {
    expression: opts.expression ?? 'deadpan',
    accessory: opts.accessory ?? 'headphones',
    pose: opts.pose ?? 'point_monitor',
  });
  boy.root.position.set(-0.84, 0, 0.12);
  boy.root.rotation.y = 0.22;
  scene.add(boy.root);

  function applyTheme(theme) {
    currentTheme = theme === 'daylight_paper' ? 'daylight_paper' : 'dark_studio';
    if (currentTheme === 'daylight_paper') {
      scene.background = new THREE.Color(0xeae6dc);
      scene.fog = new THREE.Fog(0xeae6dc, 7.5, 17);
      floorMat.color.setHex(0xe5e0d4);
      gridMat.color.setHex(0x8e8679);
      gridMat.opacity = 0.24;
      deskTopMat.color.setHex(0xd4c3ae); // warm studio birch slab
      deskPadMat.color.setHex(0x2a2725);
      hemiLight.color.setHex(0xfffaf0);
      hemiLight.groundColor.setHex(0xc9c2b6);
      hemiLight.intensity = 1.15;
      keyLight.intensity = 2.05;
      orangeRimLight.intensity = 4.2;
      ringPointLight.intensity = 1.4;
    } else {
      scene.background = new THREE.Color(0x141312);
      scene.fog = new THREE.Fog(0x141312, 7.5, 17);
      floorMat.color.setHex(0x161514);
      gridMat.color.setHex(0x3a3633);
      gridMat.opacity = 0.42;
      deskTopMat.color.setHex(0x272422);
      deskPadMat.color.setHex(0x1c1b1c);
      hemiLight.color.setHex(0xf3eee6);
      hemiLight.groundColor.setHex(0x252220);
      hemiLight.intensity = 0.78;
      keyLight.intensity = 2.25;
      orangeRimLight.intensity = 7.8;
      ringPointLight.intensity = 2.6;
    }
  }

  function resize(width, height, aspect = currentAspect) {
    currentAspect = aspect;
    const dpr = opts.dpr ?? 1;
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height, false);
    camera.aspect = width / Math.max(1, height);
    if (aspect === '9:16') {
      camera.fov = 44;
    } else if (aspect === '3:4') {
      camera.fov = 40;
    } else {
      camera.fov = 35;
    }
    camera.updateProjectionMatrix();
  }

  function getBaseFraming(aspect) {
    if (aspect === '9:16') {
      return {
        pos: [0.06, 1.98, 7.55],
        target: [0.06, 1.36, -0.10],
      };
    }
    if (aspect === '3:4') {
      return {
        pos: [0.06, 1.86, 6.35],
        target: [0.06, 1.38, -0.10],
      };
    }
    return {
      pos: [0.06, 1.82, 5.48],
      target: [0.06, 1.44, -0.10],
    };
  }

  function renderAt(t = 0, poseOrOpts = {}) {
    if (!customMonitorSource) {
      drawDefaultMonitorScreen(t);
    }
    const isObj = poseOrOpts && typeof poseOrOpts === 'object';
    const poseName = typeof poseOrOpts === 'string' ? poseOrOpts : (poseOrOpts.pose ?? 'point_monitor');
    boy.setPose(poseName, t);

    const nextRms = isObj ? (Number(poseOrOpts.rms) || 0) : 0;
    const nextMouth = isObj && poseOrOpts.mouthState !== undefined
      ? poseOrOpts.mouthState
      : (nextRms > 0.05 ? deriveVoxelMouthState(t, nextRms) : 'closed');
    const nextBlink = isObj && typeof poseOrOpts.blink === 'boolean'
      ? poseOrOpts.blink
      : ((isObj && poseOrOpts.enableBlink === false) ? false : isVoxelBlinkAtTime(t));

    boy.setExpression({
      expression: isObj && poseOrOpts.expression ? poseOrOpts.expression : undefined,
      mouthState: nextMouth,
      blink: nextBlink,
    });
    if (isObj && poseOrOpts.accessory) boy.setAccessory(poseOrOpts.accessory);

    const frame = getBaseFraming(currentAspect);
    const orbitX = poseOrOpts.orbitX ?? Math.sin(t * 0.7) * 0.22;
    const orbitY = poseOrOpts.orbitY ?? Math.cos(t * 0.5) * 0.06;
    const zoomDelta = poseOrOpts.zoomDelta ?? -Math.sin(t * 0.45) * 0.12;

    camera.position.set(
      frame.pos[0] + orbitX,
      frame.pos[1] + orbitY,
      frame.pos[2] + zoomDelta,
    );
    camera.lookAt(frame.target[0], frame.target[1], frame.target[2]);
    renderer.render(scene, camera);
  }

  applyTheme(currentTheme);
  const initW = opts.width ?? (currentAspect === '16:9' ? 1920 : 1080);
  const initH = opts.height ?? (currentAspect === '16:9' ? 1080 : currentAspect === '3:4' ? 1440 : 1920);
  resize(initW, initH, currentAspect);
  renderAt(0);

  return {
    renderer,
    scene,
    camera,
    boy,
    setTheme: applyTheme,
    setMonitorTexture,
    resize,
    renderAt,
    destroy() {
      renderer.dispose();
    },
  };
}
