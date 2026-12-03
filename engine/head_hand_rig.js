/**
 * procedural-orange-cinema-v2 — Backwards-Compatible Shim for Form 3 (Crisp 2D Pixel-Art White Hair Boy)
 *
 * Delegates cleanly to `engine/pixel_ip_rig.js` so all legacy callers importing
 * `createHeadHandActor`, `solveElasticArmIK`, or `buildWhiteHairBoyHeadSVG` render
 * the new high-craft 2D Pixel-Art White Hair Boy with zero breakage.
 */

export {
  PIXEL_PALETTE,
  createPixelActor,
  createPixelActor as createHeadHandActor,
  solvePixelReachArm,
  solvePixelReachArm as solveElasticArmIK,
  buildPixelWhiteHairBoyHeadSVG,
  buildPixelWhiteHairBoyHeadSVG as buildWhiteHairBoyHeadSVG,
} from './pixel_ip_rig.js';
