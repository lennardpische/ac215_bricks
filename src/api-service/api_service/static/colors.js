// LDraw colour code -> hex, from LDConfig.ldr. Covers every code the compiler uses today (the twelve
// benchmark buildings, lowell and the alternative palettes in massing.js). Anything else draws grey.
export const LDRAW_COLORS = {
  0: "#1B2A34",    // Black
  1: "#0055BF",    // Blue
  2: "#257A3E",    // Green
  4: "#C91A09",    // Red
  14: "#F2CD37",   // Yellow
  15: "#FFFFFF",   // White
  19: "#E4CD9E",   // Tan
  25: "#FE8A18",   // Orange
  28: "#958A73",   // Dark Tan
  47: "#FCFCFC",   // Trans-Clear (drawn opaque)
  70: "#582A12",   // Reddish Brown
  71: "#A0A5A9",   // Light Bluish Gray
  72: "#6C6E68",   // Dark Bluish Gray
  73: "#5A93DB",   // Medium Blue
  272: "#0A3463",  // Dark Blue
  288: "#184632",  // Dark Green
  297: "#CC9C2B",  // Pearl Gold
  320: "#720E0F",  // Dark Red
  378: "#A0BCAC",  // Sand Green
};

export const colorOf = code => LDRAW_COLORS[code] ?? "#9BA19D";
