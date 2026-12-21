// Convert shared display-space RGB palettes to Three.js linear-light colors.
// Keeping this conversion in one place prevents a washed-out scene background
// and lets both renderers use the same authored palette.
import { Color, SRGBColorSpace } from './vendor/three/three.module.min.js';

export const col3 = (rgb) => new Color().setRGB(
  rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, SRGBColorSpace
);
