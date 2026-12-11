// Brick Studio part catalog: colours, part types, footprints, connection masks and true-ish geometry.
// Units: 1 = one stud (8 mm) horizontally; one plate = 0.4, one brick = 1.2 vertically (true LEGO ratios).
// A part's origin is the centre of its footprint at its bottom face. Local x runs along the part's width (w),
// local z along its depth (d). Slopes descend toward +z at rotation 0. `r` = quarter turns about +y.
(function (root) {
  'use strict';
  const PLATE = 0.4;

  // ---------- Colours (BrickLink names, LDraw codes) ----------
  // `ld` is the LDraw code (used by toLDraw). `rb` overrides it for Rebrickable part lists where the two numbering
  // schemes differ (toRebrickableCSV uses rb ?? ld); `rbName` is the Rebrickable colour name when it differs from `name`.
  const COLORS = {
    white:          { name: 'White', hex: '#f4f4f1', ld: 15 },
    lightgray:      { name: 'Light Bluish Gray', hex: '#a0a5a9', ld: 71 },
    darkgray:       { name: 'Dark Bluish Gray', hex: '#6c6e68', ld: 72 },
    black:          { name: 'Black', hex: '#212121', ld: 0 },
    red:            { name: 'Red', hex: '#c91a09', ld: 4 },
    darkred:        { name: 'Dark Red', hex: '#720e0f', ld: 320 },
    orange:         { name: 'Orange', hex: '#fe8a18', ld: 25 },
    darkorange:     { name: 'Dark Orange', hex: '#a95500', ld: 484 },
    yellow:         { name: 'Yellow', hex: '#f2cd37', ld: 14 },
    brightlightyellow: { name: 'Bright Light Yellow', hex: '#fff03a', ld: 226 },
    tan:            { name: 'Tan', hex: '#e4cd9e', ld: 19 },
    darktan:        { name: 'Dark Tan', hex: '#958a73', ld: 28 },
    nougat:         { name: 'Nougat', hex: '#d09168', ld: 92 },
    mediumnougat:   { name: 'Medium Nougat', hex: '#aa7d55', ld: 84 },
    reddishbrown:   { name: 'Reddish Brown', hex: '#582a12', ld: 70 },
    darkbrown:      { name: 'Dark Brown', hex: '#352100', ld: 308 },
    green:          { name: 'Green', hex: '#237841', ld: 2 },
    brightgreen:    { name: 'Bright Green', hex: '#4b9f4a', ld: 10 },
    darkgreen:      { name: 'Dark Green', hex: '#184632', ld: 288 },
    lime:           { name: 'Lime', hex: '#bbe90b', ld: 27 },
    olivegreen:     { name: 'Olive Green', hex: '#9b9a5a', ld: 330, rb: 326 },
    sandgreen:      { name: 'Sand Green', hex: '#a0bcac', ld: 378 },
    blue:           { name: 'Blue', hex: '#0055bf', ld: 1 },
    darkblue:       { name: 'Dark Blue', hex: '#0a3463', ld: 272 },
    mediumblue:     { name: 'Medium Blue', hex: '#5a93db', ld: 73 },
    azure:          { name: 'Dark Azure', hex: '#078bc9', ld: 321 },
    mediumazure:    { name: 'Medium Azure', hex: '#36aebf', ld: 322 },
    sandblue:       { name: 'Sand Blue', hex: '#6074a1', ld: 379 },
    lavender:       { name: 'Lavender', hex: '#e1d5ed', ld: 31 },
    darkpurple:     { name: 'Dark Purple', hex: '#3f3691', ld: 85 },
    mediumlavender: { name: 'Medium Lavender', hex: '#ac78ba', ld: 30 },
    pink:           { name: 'Bright Pink', hex: '#e4adc8', ld: 29 },
    magenta:        { name: 'Magenta', hex: '#923978', ld: 26 },
    coral:          { name: 'Coral', hex: '#ff698f', ld: 353, rb: 1050 },
    pearlgold:      { name: 'Pearl Gold', hex: '#c9a040', ld: 297, metal: 0.35 },
    silver:         { name: 'Flat Silver', hex: '#a5a5a5', ld: 179, metal: 0.35 },
    transclear:     { name: 'Trans-Clear', hex: '#e8f2f5', ld: 47, trans: 0.35 },
    transblack:     { name: 'Trans-Black', hex: '#3a4048', ld: 40, trans: 0.75 },
    translightblue: { name: 'Trans-Light Blue', hex: '#86cfe0', ld: 43, rb: 41, trans: 0.5 },
    transblue:      { name: 'Trans-Dark Blue', hex: '#0020a0', ld: 33, trans: 0.6 },
    transred:       { name: 'Trans-Red', hex: '#c91a09', ld: 36, trans: 0.6 },
    transyellow:    { name: 'Trans-Yellow', hex: '#f5cd2f', ld: 46, trans: 0.6 },
    transorange:    { name: 'Trans-Orange', hex: '#f08f1c', ld: 57, rb: 182, trans: 0.6 },
    transgreen:     { name: 'Trans-Green', hex: '#84b68d', ld: 34, trans: 0.5 },
    // style-engine colours (Chinese brick-set palette)
    darkturquoise:  { name: 'Dark Turquoise', hex: '#008f9b', ld: 3 },
    brightlightorange: { name: 'Bright Light Orange', hex: '#f8bb3d', ld: 191 },
    blossompink:    { name: 'Light Pink (cherry blossom)', hex: '#f7c4d4', ld: 1033, rb: 29, rbName: 'Bright Pink' },   // no real light pink is in production: rb 29 Bright Pink is the nearest real colour,
    lightnougat:    { name: 'Light Nougat', hex: '#f6d7b3', ld: 78 },
    warmcream:      { name: 'Light Yellow (warm cream)', hex: '#f3e6bf', ld: 18 },
    // the saturated golden tan the Chinese brands (ZHEGAO/Lezi, Wange) use for stone; exports map to LEGO Tan
    warmtan:        { name: 'Warm Tan (golden stone)', hex: '#d4ab6c', ld: 19, rbName: 'Tan' },
  };
  const COLOR_ALIASES = {
    'warm tan': 'warmtan', 'golden tan': 'warmtan', goldtan: 'warmtan',
    gray: 'lightgray', grey: 'lightgray', 'light gray': 'lightgray', 'light grey': 'lightgray', 'light bluish gray': 'lightgray', lbg: 'lightgray',
    'dark gray': 'darkgray', 'dark grey': 'darkgray', 'dark bluish gray': 'darkgray', dbg: 'darkgray',
    brown: 'reddishbrown', 'reddish brown': 'reddishbrown', 'dark brown': 'darkbrown', gold: 'pearlgold', 'pearl gold': 'pearlgold',
    glass: 'transclear', clear: 'transclear', 'trans clear': 'transclear', 'trans-clear': 'transclear', 'trans black': 'transblack',
    'trans light blue': 'translightblue', 'trans blue': 'transblue', 'trans red': 'transred', 'trans yellow': 'transyellow',
    'trans orange': 'transorange', 'trans green': 'transgreen', 'dark red': 'darkred', 'dark green': 'darkgreen',
    'bright green': 'brightgreen', 'dark blue': 'darkblue', 'medium blue': 'mediumblue', 'dark azure': 'azure',
    'medium azure': 'mediumazure', 'sand blue': 'sandblue', 'sand green': 'sandgreen', 'olive green': 'olivegreen', olive: 'olivegreen',
    'dark tan': 'darktan', 'medium nougat': 'mediumnougat', 'dark orange': 'darkorange', 'bright pink': 'pink', silver: 'silver',
    'bright light yellow': 'brightlightyellow', purple: 'darkpurple', 'dark purple': 'darkpurple', 'medium lavender': 'mediumlavender', 'dark turquoise': 'darkturquoise', turquoise: 'darkturquoise',
    'bright light orange': 'brightlightorange', 'light orange': 'brightlightorange', 'cherry blossom': 'blossompink', 'blossom pink': 'blossompink',
    'light pink': 'blossompink', 'light nougat': 'lightnougat', 'warm cream': 'warmcream', 'light yellow': 'warmcream', violet: 'mediumlavender', teal: 'mediumazure', navy: 'darkblue', beige: 'tan', cream: 'tan', maroon: 'darkred',
  };
  function colorKey(c) {
    if (!c) return 'lightgray';
    if (COLORS[c]) return c;
    const s = String(c).toLowerCase().trim();
    if (COLORS[s]) return s;
    if (COLOR_ALIASES[s]) return COLOR_ALIASES[s];
    const n = s.replace(/[\s_-]+/g, '');
    if (COLORS[n]) return n;
    if (COLOR_ALIASES[s.replace(/-/g, ' ')]) return COLOR_ALIASES[s.replace(/-/g, ' ')];
    return null;
  }

  // ---------- Part types ----------
  // kind: geometry family. w,d: footprint (studs). h: height in plates. top: which cells offer studs.
  // bottom: which cells take studs from below. id: BrickLink/LDraw number.
  const TYPES = {};
  const SIZE_ID = {
    brick: { '1x1': '3005', '1x2': '3004', '1x3': '3622', '1x4': '3010', '1x6': '3009', '1x8': '3008', '1x10': '6111', '1x12': '6112', '1x16': '2465', '2x2': '3003', '2x3': '3002', '2x4': '3001', '2x6': '2456', '2x8': '3007', '2x10': '3006', '4x4': '2356', '4x6': '2356' },
    plate: { '1x1': '3024', '1x2': '3023', '1x3': '3623', '1x4': '3710', '1x6': '3666', '1x8': '3460', '1x10': '4477', '1x12': '60479', '2x2': '3022', '2x3': '3021', '2x4': '3020', '2x6': '3795', '2x8': '3034', '2x10': '3832', '2x12': '2445', '2x16': '4282', '4x4': '3031', '4x6': '3032', '4x8': '3035', '4x10': '3030', '4x12': '3029', '6x6': '3958', '6x8': '3036', '6x10': '3033', '6x12': '3028', '6x16': '3027', '8x8': '41539', '8x16': '92438', '16x16': '91405', '32x32': '3811', '48x48': '4186' },
    tile: { '1x1': '3070b', '1x2': '3069b', '1x3': '63864', '1x4': '2431', '1x6': '6636', '1x8': '4162', '2x2': '3068b', '2x3': '26603', '2x4': '87079', '2x6': '69729', '4x4': '1751' },
  };
  const BASEPLATE_ID = { '16x16': '3867', '32x32': '3811', '48x48': '4186', '16x32': '2748', '24x24': '4186' };
  function add(key, o) { TYPES[key] = Object.assign({ key, top: 'all', bottom: 'all', r4: true }, o); }
  for (const kind of ['brick', 'plate', 'tile']) {
    for (const sz in SIZE_ID[kind]) {
      const [a, b] = sz.split('x').map(Number);
      add(`${kind} ${sz}`, { kind: 'block', name: `${kind[0].toUpperCase() + kind.slice(1)} ${a} x ${b}`, id: SIZE_ID[kind][sz], w: b, d: a,
        h: kind === 'brick' ? 3 : 1, top: kind === 'tile' ? 'none' : 'all', studs: kind !== 'tile' });
    }
  }
  add('baseplate', { kind: 'baseplate', name: 'Baseplate', id: '3811', w: 32, d: 32, h: 0.25, top: 'all', bottom: 'none', sized: true });
  add('brick 1x2 masonry', { kind: 'masonry', name: 'Brick, Modified 1 x 2 with Masonry Profile', id: '98283', w: 2, d: 1, h: 3, studs: true });
  add('brick 1x4 masonry', { kind: 'masonry', name: 'Brick, Modified 1 x 4 with Masonry Profile', id: '15533', w: 4, d: 1, h: 3, studs: true });
  add('brick 1x2 log', { kind: 'log', name: 'Brick, Modified 1 x 2 Log', id: '30136', w: 2, d: 1, h: 3, studs: true });
  add('brick 1x1 headlight', { kind: 'headlight', name: 'Brick, Modified 1 x 1 with Headlight', id: '4070', w: 1, d: 1, h: 3, studs: true });
  add('tile 1x2 grille', { kind: 'grille', name: 'Tile 1 x 2 Grille', id: '2412b', w: 2, d: 1, h: 1, top: 'none' });
  add('plate 1x2 jumper', { kind: 'jumper', name: 'Plate, Modified 1 x 2 with 1 Stud (Jumper)', id: '3794', w: 2, d: 1, h: 1, top: 'none' });
  add('slope45 2x1', { kind: 'slope', name: 'Slope 45 2 x 1', id: '3040', w: 1, d: 2, h: 3, top: 'back', sl: 45 });
  add('slope45 2x2', { kind: 'slope', name: 'Slope 45 2 x 2', id: '3039', w: 2, d: 2, h: 3, top: 'back', sl: 45 });
  add('slope45 2x4', { kind: 'slope', name: 'Slope 45 2 x 4', id: '3037', w: 4, d: 2, h: 3, top: 'back', sl: 45 });
  add('slope45 3x1', { kind: 'slope', name: 'Slope 33 3 x 1', id: '4286', w: 1, d: 3, h: 3, top: 'back', sl: 33 });
  add('slope45 corner', { kind: 'corner', name: 'Slope 45 2 x 2 Double Convex (Corner)', id: '3045', w: 2, d: 2, h: 3, top: 'corner' });
  // 33° hip corner: one stud at the high corner, two 2-stud faces falling to a lip; same orientation rules as the 45° corner
  add('slope33 corner', { kind: 'corner', name: 'Slope 33 3 x 3 Double Convex', id: '3675', w: 3, d: 3, h: 3, top: 'corner', sl: 33 });
  add('slope45 2x2 double', { kind: 'ridge', name: 'Slope 45 2 x 2 Double', id: '3043', w: 2, d: 2, h: 3, top: 'none' });
  add('slope45 2x1 double', { kind: 'ridge', name: 'Slope 45 2 x 1 Double', id: '3044', w: 1, d: 2, h: 3, top: 'none' });
  add('slope inverted 2x1', { kind: 'invslope', name: 'Slope, Inverted 45 2 x 1', id: '3665', w: 1, d: 2, h: 3, bottom: 'back' });
  add('slope inverted 2x2', { kind: 'invslope', name: 'Slope, Inverted 45 2 x 2', id: '3660', w: 2, d: 2, h: 3, bottom: 'back' });
  add('slope30 1x2', { kind: 'slope30', name: 'Slope 30 1 x 2 x 2/3', id: '85984', w: 2, d: 1, h: 2, top: 'none' });
  add('cheese', { kind: 'cheese', name: 'Slope 30 1 x 1 x 2/3 (Cheese)', id: '54200', w: 1, d: 1, h: 2, top: 'none' });
  add('curve 2x1', { kind: 'curve', name: 'Slope, Curved 2 x 1', id: '11477', w: 1, d: 2, h: 2, top: 'none' });
  add('curve 4x1', { kind: 'curve', name: 'Slope, Curved 4 x 1', id: '61678', w: 1, d: 4, h: 3, top: 'none' });
  add('round brick 1x1', { kind: 'round', name: 'Brick, Round 1 x 1', id: '3062b', w: 1, d: 1, h: 3, rad: 0.47 });
  add('round plate 1x1', { kind: 'round', name: 'Plate, Round 1 x 1', id: '4073', w: 1, d: 1, h: 1, rad: 0.47 });
  add('round tile 1x1', { kind: 'round', name: 'Tile, Round 1 x 1', id: '98138', w: 1, d: 1, h: 1, rad: 0.47, top: 'none' });
  add('round brick 2x2', { kind: 'round', name: 'Brick, Round 2 x 2', id: '3941', w: 2, d: 2, h: 3, rad: 0.97 });
  add('round plate 2x2', { kind: 'round', name: 'Plate, Round 2 x 2', id: '4032', w: 2, d: 2, h: 1, rad: 0.97 });
  add('round tile 2x2', { kind: 'round', name: 'Tile, Round 2 x 2', id: '14769', w: 2, d: 2, h: 1, rad: 0.97, top: 'none' });
  add('round brick 4x4', { kind: 'round', name: 'Brick, Round 4 x 4', id: '87081', w: 4, d: 4, h: 3, rad: 1.97, round4: true });
  add('round plate 4x4', { kind: 'round', name: 'Plate, Round 4 x 4', id: '60474', w: 4, d: 4, h: 1, rad: 1.97, round4: true });
  add('cone 1x1', { kind: 'cone', name: 'Cone 1 x 1', id: '4589', w: 1, d: 1, h: 3, r0: 0.47, r1: 0.25 });
  add('cone 2x2', { kind: 'cone', name: 'Cone 2 x 2 x 2', id: '3942c', w: 2, d: 2, h: 6, r0: 0.97, r1: 0.42 });
  add('cone 4x4', { kind: 'cone', name: 'Cone 4 x 4 x 2', id: '4742', w: 4, d: 4, h: 6, r0: 1.97, r1: 1.0 });
  add('dome 2x2', { kind: 'dome', name: 'Brick, Round 2 x 2 Dome Top', id: '553', w: 2, d: 2, h: 5, rad: 0.97 });
  add('dish 2x2', { kind: 'dish', name: 'Dish 2 x 2 Inverted', id: '4740', w: 2, d: 2, h: 1, rad: 1.0, top: 'center' });
  add('dish 4x4', { kind: 'dish', name: 'Dish 4 x 4 Inverted', id: '3960', w: 4, d: 4, h: 2, rad: 2.0, top: 'center' });
  add('bar 3', { kind: 'bar', name: 'Bar 3L', id: '87994', w: 1, d: 1, h: 7.5, top: 'none' });
  add('bar 4', { kind: 'bar', name: 'Bar 4L (Light Saber Blade)', id: '30374', w: 1, d: 1, h: 10, top: 'none' });
  add('bar 6', { kind: 'bar', name: 'Bar 6L', id: '63965', w: 1, d: 1, h: 15, top: 'none' });
  add('arch 1x3', { kind: 'arch', name: 'Brick, Arch 1 x 3', id: '4490', w: 3, d: 1, h: 3, bottom: 'ends' });
  add('arch 1x4', { kind: 'arch', name: 'Brick, Arch 1 x 4', id: '3659', w: 4, d: 1, h: 3, bottom: 'ends' });
  add('arch 1x6', { kind: 'arch', name: 'Brick, Arch 1 x 6', id: '3455', w: 6, d: 1, h: 3, bottom: 'ends' });
  add('arch 1x4x2', { kind: 'arch', name: 'Brick, Arch 1 x 4 x 2', id: '6182', w: 4, d: 1, h: 6, bottom: 'ends' });
  add('arch 1x6x2', { kind: 'arch', name: 'Brick, Arch 1 x 6 x 2', id: '15254', w: 6, d: 1, h: 6, bottom: 'ends' });
  add('fence 1x4', { kind: 'fence', name: 'Fence 1 x 4 x 1', id: '3633', w: 4, d: 1, h: 3 });
  add('fence spindled 1x4', { kind: 'spindle', name: 'Fence, Spindled 1 x 4 x 2', id: '30055', w: 4, d: 1, h: 6 });
  add('window 1x2x2', { kind: 'window', name: 'Window 1 x 2 x 2 with Glass', id: '60592', w: 2, d: 1, h: 6 });
  add('window 1x2x3', { kind: 'window', name: 'Window 1 x 2 x 3 with Glass', id: '60593', w: 2, d: 1, h: 9 });
  add('window 1x4x3', { kind: 'window', name: 'Window 1 x 4 x 3 with Glass', id: '60594', w: 4, d: 1, h: 9 });
  add('door 1x2x3', { kind: 'door', name: 'Door Frame 1 x 2 x 3 with Door', id: '60599', w: 2, d: 1, h: 9 });
  add('door 1x4x6', { kind: 'door', name: 'Door Frame 1 x 4 x 6 with Door', id: '60596', w: 4, d: 1, h: 18 });
  add('flower', { kind: 'flower', name: 'Plant Flower Stem / Flower 1 x 1', id: '33291', w: 1, d: 1, h: 1, top: 'none' });
  add('leaves', { kind: 'leaves', name: 'Plant Leaves 4 x 3', id: '2417', w: 2, d: 2, h: 2, top: 'none', bottom: 'center', soft: true });
  add('pine 2x2', { kind: 'pine', name: 'Plant Tree Pine Small 2 x 2 x 4', id: '2435', w: 2, d: 2, h: 12, top: 'none' });
  add('tree 4x4', { kind: 'bush', name: 'Plant Tree Round Leaves 4 x 4', id: '6064', w: 4, d: 4, h: 7, top: 'none', bottom: 'center', soft: true });
  add('lamp', { kind: 'lamp', name: 'Lamp Post 1 x 1 (bar + round plate)', id: '4073+87994', w: 1, d: 1, h: 10, top: 'none' });
  add('stud', { kind: 'studonly', name: 'Plate, Round 1 x 1 Stud', id: '4073', w: 1, d: 1, h: 1, rad: 0.3 });

  // ---------- Style-engine parts (docs/set-study/SYNTHESIS.md) ----------
  // Connections stay vertical-only. A part whose `top` mask offers studs can also HANG: its top studs plug into the
  // underside of whatever sits directly above it (a ledge plate, an eave slope), because stud joints are undirected.
  // `trim` names the second element of a two-colour part; its colour comes from the part's options (o.trim / o.head / o.pole).
  // a) clips and bars
  add('plate 1x1 clip', { kind: 'clip', name: 'Plate, Modified 1 x 1 with Clip (Vertical)', id: '4085', w: 1, d: 1, h: 1 });
  add('bar 1', { kind: 'bar', name: 'Bar 1L with Round Plate Base (Lollipop)', id: '63864+bar1', w: 1, d: 1, h: 3, top: 'none' });
  add('bar 2', { kind: 'bar', name: 'Bar 2L with Stud Holder', id: '4589+bar2', w: 1, d: 1, h: 5, top: 'none' });
  // b) lantern: body in the part colour, caps, hanger and tassel in trim (default pearl gold). Hangs or stands.
  add('lantern', { kind: 'lantern', name: 'Lantern (Round Brick 1 x 1 body, Bar 1L hanger)', id: '3062b', w: 1, d: 1, h: 4, top: 'all',
    trim: { name: 'Lantern caps and tassel (Plate Round 1 x 1, Cone 1 x 1)', id: '4073', def: 'pearlgold', opt: 'trim' } });
  // c) micro-figure: body in the part colour, head in o.head (default light nougat)
  add('figure', { kind: 'figure', name: 'Micro-figure (Round Brick 1 x 1 body)', id: '3062b', w: 1, d: 1, h: 3, top: 'none',
    trim: { name: 'Micro-figure head (Round Plate 1 x 1)', id: '4073', def: 'lightnougat', opt: 'head' } });
  // c2) minifig-scale dog (LEGO Pick a Brick name "DOG W. DECO"; printed eyes and nose). 1 x 2 footprint, held on one stud.
  add('dog', { kind: 'dog', name: 'Dog w. deco (Pick a Brick "DOG W. DECO")', id: 'DOG W. DECO', w: 1, d: 2, h: 2, top: 'none' });
  // d) plants
  add('flower 2x2', { kind: 'flower2', name: 'Plant Flower 2 x 2 Rounded (5 petals)', id: '98262', w: 2, d: 2, h: 1, top: 'center' });
  add('leaf plate', { kind: 'leafplate', name: 'Plant Plate, Round 1 x 1 with 3 Leaves', id: '32607', w: 1, d: 1, h: 1, rad: 0.47 });
  add('grass', { kind: 'grass', name: 'Plant Grass Stalk', id: '3741', w: 1, d: 1, h: 3, top: 'none' });
  add('lily pad', { kind: 'lily', name: 'Plant Lily Pad (Tile Round 1 x 1 notched)', id: '98138', w: 1, d: 1, h: 1, top: 'none' });
  add('foliage 3x3', { kind: 'foliage', name: 'Plant Leaves Round 3 x 3 (tree tier)', id: '2417', w: 3, d: 3, h: 2, top: 'center', bottom: 'center', soft: true });
  // e) Chinese roof: ribbed barrel roof tiles (slope connectivity) and an upturned eave corner
  add('roof tile 2x1', { kind: 'rooftile', name: 'Roof Tile 2 x 1 Barrel Ribbed', id: 'WG1513-1', w: 1, d: 2, h: 3, top: 'back', sl: 45 });
  add('roof tile 2x2', { kind: 'rooftile', name: 'Roof Tile 2 x 2 Barrel Ribbed', id: 'WG1513-2', w: 2, d: 2, h: 3, top: 'back', sl: 45 });
  add('roof tile 2x4', { kind: 'rooftile', name: 'Roof Tile 2 x 4 Barrel Ribbed', id: 'WG1513', w: 4, d: 2, h: 3, top: 'back', sl: 45 });
  add('eave corner', { kind: 'eavecorner', name: 'Roof Eave Corner 2 x 2 Upturned', id: 'WG1519', w: 2, d: 2, h: 3, top: 'corner' });
  // f) decorated (printed) elements: patterns only, never letters. face 'top' = printed tile, 'front' = printed brick face (+z at r=0)
  const DECO = [['tile 1x2 lattice', 'lattice', 'top', '3069bpr'], ['tile 1x4 beam', 'beam', 'top', '2431pr'], ['tile 2x2 relief', 'relief', 'top', '3068bpr'],
    ['tile 2x2 clock', 'clock', 'top', '3068bpr'], ['brick 1x2 lattice', 'lattice', 'front', '3004pr'], ['brick 1x4 lattice', 'lattice', 'front', '3010pr'],
    ['brick 1x2 beam', 'beam', 'front', '3004pr'], ['brick 1x4 beam', 'beam', 'front', '3010pr'], ['brick 1x4 relief', 'relief', 'front', '3010pr'],
    ['brick 1x2x2 clock', 'clock', 'front', '3245cpr']];
  const PAT = { lattice: 'Lattice', beam: 'Painted Beam', relief: 'Relief Panel', clock: 'Clock Dial' };
  for (const [key, deco, face, id] of DECO) {
    const m = /^(tile|brick) (\d)x(\d)(x2)?/.exec(key), tile = m[1] === 'tile';
    add(key, { kind: 'block', name: `${tile ? 'Tile' : 'Brick'} ${m[2]} x ${m[3]}${m[4] ? ' x 2' : ''} with ${PAT[deco]} Pattern`, id, w: +m[3], d: +m[2],
      h: tile ? 1 : m[4] ? 6 : 3, top: tile ? 'none' : 'all', studs: !tile, deco, face });
  }
  // g) chain fence: posts plus chains that clip onto post tops N-1 studs apart (only the end cells connect)
  add('post', { kind: 'post', name: 'Brick, Round 1 x 1 Post with Cap', id: '3062b', w: 1, d: 1, h: 3 });
  for (const n of [3, 4, 5, 6]) add('chain 1x' + n, { kind: 'chain', name: `Chain ${n - 1} Studs (on clips)`, id: '92338', w: n, d: 1, h: 1, top: 'none', bottom: 'ends', soft: true });
  // h) flag on a pole; cloth in the part colour, pole in o.pole (default light grey). The cloth flies 2 studs toward +x.
  add('flag', { kind: 'flag', name: 'Flag 2 x 2 Square on Bar 4L', id: '2335', w: 1, d: 1, h: 9, top: 'none',
    trim: { name: 'Bar 4L flagpole', id: '30374', def: 'lightgray', opt: 'pole' } });
  add('finial', { kind: 'finial', name: 'Finial (Bar 1L with Orb and Spike)', id: '64644', w: 1, d: 1, h: 3, top: 'none' });
  // Sized block of any real size (used by imports): 'plate 2x16' etc. are covered above.

  // ---------- Rebrickable ids (for part-supplier orders; Compiler.toRebrickableCSV) ----------
  // `id` stays the BrickLink/LDraw number that toLDraw needs. Rebrickable files some parts under other numbers, and a few
  // of our ids are composites (a+b), generic prints (…pr) or non-LEGO (Wange WG…) numbers. RB_PART maps such an id to
  // the real Rebrickable parts to order: [[part, qtyPer, name], ...]. A type can also carry its own `rb` list, which
  // wins over RB_PART (needed when one id is shared by types that order differently, e.g. 2356 = brick 4x6 and 4x4).
  const RB_PART = {
    '4073': [['6141', 1, 'Plate, Round 1 x 1']],                       // Rebrickable files round plate 1x1 as 6141
    '3044': [['3044c', 1, 'Slope 45 2 x 1 Double']],
    '4032': [['4032b', 1, 'Plate, Round 2 x 2 with Axle Hole']],
    '3040': [['3040b', 1, 'Slope 45 2 x 1']],
    '553': [['30367c', 1, 'Brick, Round 2 x 2 Dome Top']],             // BrickLink 553c
    '2748': [['3857', 1, 'Baseplate 16 x 32']],
    '4085': [['4085c', 1, 'Plate, Modified 1 x 1 with Clip Vertical (thick U clip)']],
    '3794': [['3794b', 1, 'Plate, Modified 1 x 2 with 1 Stud (Jumper)']],
    '60599': [['60593', 1, 'Window 1 x 2 x 3 (frame for door 60614)']], // 60599 is the 2x4x6 door frame
    '4073+87994': [['6141', 1, 'Plate, Round 1 x 1'], ['87994', 1, 'Bar 3L']],   // lamp
    '3245cpr': [['3245c', 1, 'Brick 1 x 2 x 2 (clock print not catalogued)']],
    '3068bpr': [['3068b', 1, 'Tile 2 x 2 (plain; pattern not catalogued)']],
    '3069bpr': [['3069b', 1, 'Tile 1 x 2 (plain; pattern not catalogued)']],
    '2431pr': [['2431', 1, 'Tile 1 x 4 (plain; pattern not catalogued)']],
    '3004pr': [['3004', 1, 'Brick 1 x 2 (plain; pattern not catalogued)']],
    '3010pr': [['3010', 1, 'Brick 1 x 4 (plain; pattern not catalogued)']],
    '63864+bar1': [['20482', 1, 'Tile, Round 1 x 1 with Bar and Pin Holder']],
    '4589+bar2': [['6141', 1, 'Plate, Round 1 x 1'], ['87994', 1, 'Bar 3L']],
    'WG1513-1': [['3040b', 1, 'Slope 45 2 x 1 (LEGO stand-in for Wange roof tile)']],
    'WG1513-2': [['3039', 1, 'Slope 45 2 x 2 (LEGO stand-in for Wange roof tile)']],
    'WG1513': [['3037', 1, 'Slope 45 2 x 4 (LEGO stand-in for Wange roof tile)']],
    'WG1519': [['3045', 1, 'Slope 45 2 x 2 Double Convex (LEGO stand-in for Wange eave corner)']],
  };
  // LEGO makes no plain 4x4 brick and 2356 is the 4x6: order two 2x4 bricks instead
  TYPES['brick 4x4'].rb = [['3001', 2, 'Brick 2 x 4']];
  // Rebrickable parts for a BOM row: [{ part, qty, name }] per one of `id`. typeKey (optional) lets a type's own `rb` win.
  function rbParts(id, typeKey, name) {
    const T = typeKey && TYPES[typeKey];
    const list = (T && T.rb && String(T.id) === String(id)) ? T.rb : RB_PART[String(id)];
    return list ? list.map(([part, qty, nm]) => ({ part, qty, name: nm })) : [{ part: String(id), qty: 1, name }];
  }
  // Rebrickable colour id and name for a colour key (null if the colour has no id)
  function rbColor(c) {
    const C = COLORS[c]; if (!C) return null;
    const id = C.rb !== undefined ? C.rb : C.ld;
    return id === undefined || id === null ? null : { id, name: C.rbName || C.name };
  }

  // Harvard-house import keys → our types (+ orientation fix for slopes that face +x in that engine)
  const IMPORT = { SL: ['cheese', Math.PI / 2], SL2: ['slope30 1x2', Math.PI / 2], RB1: ['round brick 1x1'], RP1: ['round plate 1x1'], RT1: ['round tile 1x1'],
    RP2: ['round plate 2x2'], RB2: ['round brick 2x2'], RT2: ['round tile 2x2'], RP4: ['round plate 4x4'], RB4: ['round brick 4x4'], DISH4: ['dish 4x4'],
    DOME2: ['dome 2x2'], CONE2: ['cone 2x2'], CONE1: ['cone 1x1'], BAR4: ['bar 4'], BAR3: ['bar 3'], ARCH3: ['arch 1x3'], FEN: ['fence spindled 1x4'],
    B22: ['brick 2x2'], WH22: ['plate 2x2'], FEN1: ['fence 1x4'], WHL: ['round plate 1x1'], FLAG: ['tile 2x2'], B28: ['brick 2x8'], P22: ['plate 2x2'], P24: ['plate 2x4'], P28: ['plate 2x8'], T22: ['tile 2x2'], T24: ['tile 2x4'] };
  function importKey(k) {
    if (IMPORT[k]) return IMPORT[k];
    let m = /^([BPT])(\d+)$/.exec(k);
    if (m) return [({ B: 'brick', P: 'plate', T: 'tile' })[m[1]] + ' 1x' + m[2]];
    m = /^P(\d+)_(\d+)$/.exec(k);
    if (m) return ['plate ' + m[1] + 'x' + m[2]];
    return null;
  }

  // Normalise a type string the way a person (or a model) might write it: "Brick 2 x 4", "2x4 plate", "tile1x2".
  function typeKey(t) {
    if (!t) return null;
    if (TYPES[t]) return t;
    let s = String(t).toLowerCase().replace(/\s*x\s*/g, 'x').replace(/\s+/g, ' ').trim();
    if (TYPES[s]) return s;
    let m = /^(\d+x\d+) (brick|plate|tile)$/.exec(s);
    if (m) s = m[2] + ' ' + m[1];
    m = /^(brick|plate|tile) ?(\d+)x(\d+)$/.exec(s);
    if (m) {
      const a = Math.min(+m[2], +m[3]), b = Math.max(+m[2], +m[3]);
      s = `${m[1]} ${a}x${b}`;
    }
    if (TYPES[s]) return s;
    s = s.replace('slope 45', 'slope45').replace('slope 30', 'slope30').replace('slope 33', 'slope33');
    return TYPES[s] ? s : null;
  }

  // Cells covered by a part placed at integer-ish position with quarter-turn r. Returns [[x,z],...] cell corners.
  function cellsOf(t, x, z, r, w, d) {
    const T = TYPES[t]; w = w || T.w; d = d || T.d;
    const rw = (r & 1) ? d : w, rd = (r & 1) ? w : d;
    const x0 = Math.round(x - rw / 2), z0 = Math.round(z - rd / 2), out = [];
    for (let i = 0; i < rw; i++) for (let j = 0; j < rd; j++) out.push([x0 + i, z0 + j]);
    return out;
  }
  // Local cell (i along w, j along d) of the part → is it a stud / bottom-socket cell?
  function maskHas(mask, i, j, w, d) {
    if (mask === 'all') return true;
    if (mask === 'none') return false;
    if (mask === 'back') return j === 0;                      // slopes: top row at the high (-z) side
    if (mask === 'corner') return i === 0 && j === 0;
    if (mask === 'ends') return i === 0 || i === w - 1;
    if (mask === 'center') return i === Math.floor((w - 1) / 2) && j === Math.floor((d - 1) / 2);
    return true;
  }
  // World cells with flags for a placed part
  function placedCells(p) {
    const T = TYPES[p.t]; const w = p.w || T.w, d = p.d || T.d, r = p.r || 0;
    const rw = (r & 1) ? d : w, rd = (r & 1) ? w : d;
    const x0 = Math.round(p.x - rw / 2), z0 = Math.round(p.z - rd / 2), out = [];
    for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
      // local (i,j) → rotated offsets. Rotation by +90° about y maps local +x to world -z, local +z to world +x.
      let a, b;
      if (r === 0) { a = i; b = j; } else if (r === 1) { a = j; b = w - 1 - i; } else if (r === 2) { a = w - 1 - i; b = d - 1 - j; } else { a = d - 1 - j; b = i; }
      out.push({ x: x0 + a, z: z0 + b, top: maskHas(T.top, i, j, w, d), bot: maskHas(T.bottom, i, j, w, d) });
    }
    return out;
  }

  // ---------- Geometry (needs THREE; built lazily) ----------
  let THREE = null;
  const geoCache = new Map();
  const STUD_R = 0.3, STUD_H = 0.18, GAP = 0.02;
  function nonIdx(g) { const n = g.index ? g.toNonIndexed() : g; for (const a of ['uv', 'uv2']) if (n.attributes[a]) n.deleteAttribute(a); return n; }
  function merge(list) {
    const parts = list.map(nonIdx);
    let n = 0; for (const p of parts) n += p.attributes.position.count;
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3);
    let o = 0;
    for (const p of parts) { pos.set(p.attributes.position.array, o * 3); nor.set(p.attributes.normal.array, o * 3); o += p.attributes.position.count; }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    g.computeBoundingSphere();
    return g;
  }
  const grid = (nx, nz) => { const a = []; for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) a.push([i - (nx - 1) / 2, j - (nz - 1) / 2]); return a; };
  function studs(list, y, r = STUD_R, seg = 16) {
    return list.map(([x, z]) => new THREE.CylinderGeometry(r, r, STUD_H, seg).translate(x, y + STUD_H / 2, z));
  }
  // Box with small chamfered edges so neighbouring bricks read as separate pieces.
  function bevelBox(w, h, d, b = 0.035) {
    const s = new THREE.Shape();
    const hw = w / 2, hh = h / 2;
    s.moveTo(-hw + b, -hh); s.lineTo(hw - b, -hh); s.lineTo(hw, -hh + b); s.lineTo(hw, hh - b); s.lineTo(hw - b, hh);
    s.lineTo(-hw + b, hh); s.lineTo(-hw, hh - b); s.lineTo(-hw, -hh + b); s.lineTo(-hw + b, -hh);
    const g = new THREE.ExtrudeGeometry(s, { depth: d - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: 0, bevelSegments: 1 });
    g.translate(0, 0, -(d - 2 * b) / 2);
    return g;
  }
  function block(w, d, h, withStuds) {
    const H = h * PLATE;
    const g = [bevelBox(w - GAP, H - 0.012, d - GAP).translate(0, H / 2, 0)];
    if (withStuds) g.push(...studs(grid(w, d), H));
    return merge(g);
  }
  // Prism from a profile in the (z,y) plane, extruded along x by width w.
  function prism(profile, w) {
    const s = new THREE.Shape();
    profile.forEach(([z, y], i) => i ? s.lineTo(z, y) : s.moveTo(z, y));
    const g = new THREE.ExtrudeGeometry(s, { depth: w - GAP, bevelEnabled: false, curveSegments: 12 });
    g.translate(0, 0, -(w - GAP) / 2);
    g.rotateY(-Math.PI / 2);   // shape x → world z, extrude z → world x
    return g;
  }
  function build(t, wOverride, dOverride) {
    const T = TYPES[t]; const w = wOverride || T.w, d = dOverride || T.d, H = T.h * PLATE, e = GAP / 2;
    switch (T.kind) {
      case 'block': return block(w, d, T.h, T.studs);
      case 'baseplate': {
        const g = [new THREE.BoxGeometry(w - 0.01, 0.1, d - 0.01).translate(0, -0.05, 0)];
        g.push(...studs(grid(w, d), 0, STUD_R, 10));
        return merge(g);
      }
      case 'masonry': case 'log': {
        const g = [bevelBox(w - GAP, H - 0.012, d - 0.2).translate(0, H / 2, 0)];
        const rows = T.kind === 'log' ? 3 : 2;
        for (let k = 0; k < rows; k++) {
          const hh = (H - 0.06) / rows;
          if (T.kind === 'log') g.push(new THREE.CylinderGeometry(hh / 2, hh / 2, w - GAP, 12).rotateZ(Math.PI / 2).scale(1, 1, 0.55).translate(0, 0.03 + hh * (k + 0.5), 0.2));
          else {
            const n = k % 2 ? w : w + 1;
            for (let q = 0; q < n; q++) {
              let a = -w / 2 + (k % 2 ? q : q - 0.5), b = a + 1; a = Math.max(a, -w / 2); b = Math.min(b, w / 2);
              g.push(bevelBox(b - a - 0.07, hh - 0.06, 0.2, 0.025).translate((a + b) / 2, 0.03 + hh * (k + 0.5), 0.39));
            }
          }
        }
        g.push(...studs(grid(w, d), H));
        return merge(g);
      }
      case 'headlight': {
        return merge([bevelBox(1 - GAP, 0.46, 1 - GAP).translate(0, 0.23, 0), bevelBox(1 - GAP, 0.5, 0.6).translate(0, 0.71, -0.2), bevelBox(1 - GAP, 0.24, 1 - GAP).translate(0, 1.07, 0),
          new THREE.CylinderGeometry(0.2, 0.2, 0.3, 12).rotateX(Math.PI / 2).translate(0, 0.71, 0.25), ...studs([[0, 0]], H)]);
      }
      case 'grille': {
        const g = [bevelBox(w - GAP, 0.2, 1 - GAP).translate(0, 0.1, 0)];
        for (let k = 0; k < 4; k++) g.push(new THREE.BoxGeometry(w - 0.14, 0.18, 0.13).translate(0, 0.29, -0.33 + k * 0.22));
        return merge(g);
      }
      case 'jumper': return merge([bevelBox(2 - GAP, H - 0.012, 1 - GAP).translate(0, H / 2, 0), ...studs([[0, 0]], H)]);
      case 'slope': {
        const back = -d / 2 + 1, top = H - 0.012, lip = 0.13;
        const g = [prism([[-d / 2 + e, 0], [d / 2 - e, 0], [d / 2 - e, lip], [back, top], [-d / 2 + e, top]], w)];
        const st = []; for (let i = 0; i < w; i++) st.push([i - (w - 1) / 2, -d / 2 + 0.5]);
        g.push(...studs(st, H));
        return merge(g);
      }
      case 'corner': {
        // w×w footprint (2 for the 45° corner, 3 for the 33° one): a 1-stud flat top at the high (-x,-z) corner
        const l = 0.13, t = H - 0.012, a = -w / 2 + e, b = w / 2 - e, q = -w / 2 + 1;
        const V = { B1: [a, 0, a], B2: [b, 0, a], B3: [b, 0, b], B4: [a, 0, b], L2: [b, l, a], L3: [b, l, b], L4: [a, l, b],
          T1: [a, t, a], T2: [q, t, a], T3: [q, t, q], T4: [a, t, q] };
        const faces = [['B1', 'T1', 'T2', 'L2', 'B2'], ['B1', 'B4', 'L4', 'T4', 'T1'], ['L4', 'L3', 'T3', 'T4'], ['L2', 'T2', 'T3', 'L3'],
          ['B4', 'B3', 'L3', 'L4'], ['B2', 'L2', 'L3', 'B3'], ['T1', 'T4', 'T3', 'T2'], ['B1', 'B2', 'B3', 'B4']];
        // the solid is convex: orient every triangle so its normal points away from the centre (some face lists above
        // were wound inward, which made the sloped faces invisible from outside and showed the studs underneath)
        const C = [0, 0, 0], ks = Object.keys(V);
        for (const k of ks) for (let q = 0; q < 3; q++) C[q] += V[k][q] / ks.length;
        const pos = [];
        for (const f of faces) for (let i = 1; i < f.length - 1; i++) {
          let p0 = V[f[0]], p1 = V[f[i]], p2 = V[f[i + 1]];
          const u = [p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]], v = [p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]];
          const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
          const m = [(p0[0] + p1[0] + p2[0]) / 3 - C[0], (p0[1] + p1[1] + p2[1]) / 3 - C[1], (p0[2] + p1[2] + p2[2]) / 3 - C[2]];
          if (n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < 0) [p1, p2] = [p2, p1];
          pos.push(...p0, ...p1, ...p2);
        }
        const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
        return merge([g, ...studs([[-w / 2 + 0.5, -w / 2 + 0.5]], H)]);
      }
      case 'ridge': return merge([prism([[-d / 2 + e, 0], [d / 2 - e, 0], [d / 2 - e, 0.13], [0.05, H - 0.012], [-0.05, H - 0.012], [-d / 2 + e, 0.13]], w)]);
      case 'invslope': {
        const back = -d / 2 + 1;
        const g = [prism([[-d / 2 + e, 0], [back, 0], [d / 2 - e, H - 0.25], [d / 2 - e, H - 0.012], [-d / 2 + e, H - 0.012]], w)];
        g.push(...studs(grid(w, d), H));
        return merge(g);
      }
      case 'slope30': return merge([prism([[-0.5 + e, 0], [0.5 - e, 0], [0.5 - e, 0.08], [-0.5 + e, H - 0.012]], w)]);
      case 'cheese': return merge([prism([[-0.5 + e, 0], [0.5 - e, 0], [0.5 - e, 0.06], [-0.5 + e, H - 0.012]], 1)]);
      case 'curve': {
        const pts = [[-d / 2 + e, 0], [d / 2 - e, 0], [d / 2 - e, 0.12]];
        for (let k = 1; k <= 10; k++) { const a = k / 10 * Math.PI / 2; pts.push([d / 2 - e - (d - 2 * e) * Math.sin(a), 0.12 + (H - 0.13) * (1 - Math.cos(a))]); }
        pts.push([-d / 2 + e, H - 0.012]);
        return merge([prism(pts, w)]);
      }
      case 'round': {
        const R = T.rad, g = [new THREE.CylinderGeometry(R, R, H - 0.012, 28).translate(0, (H - 0.012) / 2, 0)];
        if (T.top !== 'none') g.push(...studs(T.round4 ? grid(4, 4).filter(([x, z]) => Math.hypot(x, z) < 1.75) : grid(w, d), H));
        return merge(g);
      }
      case 'studonly': return merge([new THREE.CylinderGeometry(0.47, 0.47, H - 0.012, 20).translate(0, (H - 0.012) / 2, 0), ...studs([[0, 0]], H)]);
      case 'cone': return merge([new THREE.CylinderGeometry(T.r1, T.r0, H - 0.012, 28).translate(0, (H - 0.012) / 2, 0), ...studs([[0, 0]], H, Math.min(STUD_R, T.r1 - 0.03))]);
      case 'dome': {
        // 5 plates tall like the real part: a 2-plate drum, then a dome that reaches the full height, with the stud on top
        // (it used to stop at 1.7, leaving whatever sat on it floating 0.3 above)
        const top = H - 0.012, cyl = 0.8;
        return merge([new THREE.CylinderGeometry(0.97, 0.97, cyl, 28).translate(0, cyl / 2, 0),
          new THREE.SphereGeometry(0.97, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, (top - cyl) / 0.97, 1).translate(0, cyl, 0), ...studs([[0, 0]], H, 0.3)]);
      }
      case 'dish': {
        const R = T.rad, cap = H, th = Math.acos(Math.max(-1, (R * 1.3 - cap) / (R * 1.3)));
        return merge([new THREE.SphereGeometry(R * 1.3, 32, 8, 0, Math.PI * 2, 0, th).translate(0, cap - R * 1.3, 0), ...studs([[0, 0]], cap)]);
      }
      case 'bar': return merge([new THREE.CylinderGeometry(0.16, 0.16, H, 12).translate(0, H / 2, 0), new THREE.CylinderGeometry(0.3, 0.3, 0.12, 12).translate(0, 0.06, 0)]);
      case 'arch': {
        const s = new THREE.Shape(), hw = w / 2 - e, top = H - 0.012, leg = 0.5 - e;
        const inner = hw - leg, rise = Math.min(inner, top - 0.28);
        s.moveTo(-hw, 0); s.lineTo(-inner, 0); s.lineTo(-inner, top - 0.28 - rise);
        s.absellipse(0, top - 0.28 - rise, inner, rise, Math.PI, 0, true);
        s.lineTo(inner, 0); s.lineTo(hw, 0); s.lineTo(hw, top); s.lineTo(-hw, top); s.lineTo(-hw, 0);
        const g = new THREE.ExtrudeGeometry(s, { depth: 1 - GAP, bevelEnabled: false, curveSegments: 14 }).translate(0, 0, -(1 - GAP) / 2);
        return merge([g, ...studs(grid(w, 1), H)]);
      }
      case 'fence': {
        const g = [bevelBox(w - GAP, 0.25, 0.5).translate(0, 0.125, 0), bevelBox(w - GAP, 0.3, 0.5).translate(0, H - 0.15, 0)];
        for (let k = 0; k < w * 2 + 1; k++) g.push(new THREE.BoxGeometry(0.12, H - 0.5, 0.12).translate(-w / 2 + 0.2 + k * (w - 0.4) / (w * 2), H / 2, 0));
        g.push(...studs(grid(w, 1), H));
        return merge(g);
      }
      case 'spindle': {
        const g = [bevelBox(w - GAP, 0.25, 0.9).translate(0, 0.125, 0), bevelBox(w - GAP, 0.2, 0.5).translate(0, H - 0.1, 0)];
        for (let k = 0; k < w * 2; k++) g.push(new THREE.CylinderGeometry(0.08, 0.08, H - 0.4, 8).translate(-w / 2 + 0.25 + k * 0.5, H / 2, 0));
        g.push(...studs(grid(w, 1), H));
        return merge(g);
      }
      case 'window': case 'door': {
        const fw = 0.16, g = [];
        g.push(bevelBox(w - GAP, fw, 1 - GAP).translate(0, fw / 2, 0), bevelBox(w - GAP, fw, 1 - GAP).translate(0, H - fw / 2, 0));
        g.push(bevelBox(fw, H - 2 * fw, 1 - GAP).translate(-w / 2 + fw / 2 + e, H / 2, 0), bevelBox(fw, H - 2 * fw, 1 - GAP).translate(w / 2 - fw / 2 - e, H / 2, 0));
        if (T.kind === 'window') {
          g.push(new THREE.BoxGeometry(w - 0.3, 0.08, 0.2).translate(0, H * 0.55, 0.15));
          if (w >= 2) g.push(new THREE.BoxGeometry(0.08, H - 0.3, 0.2).translate(0, H / 2, 0.15));
        }
        g.push(...studs(grid(w, 1), H));
        return merge(g);
      }
      case 'flower': {
        const g = [new THREE.CylinderGeometry(0.44, 0.44, 0.38, 16).translate(0, 0.19, 0)];
        for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2; g.push(new THREE.SphereGeometry(0.17, 8, 6).scale(1, 0.5, 1).translate(Math.cos(a) * 0.22, 0.42, Math.sin(a) * 0.22)); }
        return merge(g);
      }
      case 'leaves': {
        const g = [new THREE.CylinderGeometry(0.25, 0.3, 0.3, 10).translate(0, 0.15, 0)];
        for (let k = 0; k < 7; k++) { const a = k / 7 * Math.PI * 2; g.push(new THREE.SphereGeometry(0.42, 8, 6).scale(1.2, 0.45, 0.7).rotateY(-a).translate(Math.cos(a) * 0.7, 0.4 + (k % 2) * 0.2, Math.sin(a) * 0.7)); }
        return merge(g);
      }
      case 'pine': {
        const g = [new THREE.CylinderGeometry(0.3, 0.35, 0.8, 10).translate(0, 0.4, 0)];
        const tiers = [[0.97, 0.6, 1.6], [0.8, 1.7, 1.4], [0.6, 2.7, 1.3], [0.4, 3.6, 1.2]];
        for (const [r, y, h] of tiers) g.push(new THREE.ConeGeometry(r, h, 10).translate(0, y + h / 2, 0));
        return merge(g);
      }
      case 'bush': {
        const g = [new THREE.CylinderGeometry(0.35, 0.4, 1.0, 10).translate(0, 0.5, 0)];
        const bl = [[0, 1.8, 0, 1.25], [0.75, 1.5, 0.4, 0.8], [-0.7, 1.55, 0.35, 0.8], [0.1, 1.6, -0.8, 0.8], [0, 2.45, 0, 0.8]];
        for (const [x, y, z, r] of bl) g.push(new THREE.IcosahedronGeometry(r, 1).translate(x, y, z));
        return merge(g);
      }
      case 'lamp': return merge([new THREE.CylinderGeometry(0.45, 0.45, 0.4, 16).translate(0, 0.2, 0), new THREE.CylinderGeometry(0.12, 0.12, H - 0.8, 10).translate(0, H / 2, 0),
        new THREE.SphereGeometry(0.3, 12, 8).translate(0, H - 0.3, 0)]);
      case 'clip': {
        const g = [bevelBox(1 - GAP, H - 0.012, 1 - GAP).translate(0, H / 2, 0), ...studs([[0, 0]], H)];
        for (const s of [-1, 1]) g.push(new THREE.BoxGeometry(0.1, 0.34, 0.26).translate(s * 0.2, H + 0.05, 0.36));   // clip jaws on the +z edge
        g.push(new THREE.CylinderGeometry(0.2, 0.2, 0.08, 12).rotateZ(Math.PI / 2).translate(0, H + 0.12, 0.36));
        return merge(g);
      }
      case 'lantern': {   // body only; hanger, caps and tassel are the trim insert
        const g = [new THREE.SphereGeometry(0.38, 20, 12).scale(1, 1.15, 1).translate(0, 0.9, 0)];
        for (let k = 0; k < 6; k++) { const a = k / 6 * Math.PI * 2; g.push(new THREE.CylinderGeometry(0.035, 0.035, 0.72, 5).translate(Math.cos(a) * 0.37, 0.9, Math.sin(a) * 0.37)); }
        return merge(g);
      }
      case 'dog': {       // standing dog facing +z: body, head with snout, ears, four legs, tail
        const leg = (x, z) => new THREE.CylinderGeometry(0.07, 0.07, 0.34, 6).translate(x, 0.17, z);
        return merge([leg(-0.14, -0.45), leg(0.14, -0.45), leg(-0.14, 0.3), leg(0.14, 0.3),
          bevelBox(0.42, 0.34, 1.05, 0.06).translate(0, 0.5, -0.08),
          bevelBox(0.38, 0.36, 0.38, 0.06).translate(0, 0.78, 0.5), bevelBox(0.22, 0.16, 0.2, 0.03).translate(0, 0.7, 0.76),
          bevelBox(0.1, 0.22, 0.14, 0.02).translate(-0.19, 0.86, 0.42), bevelBox(0.1, 0.22, 0.14, 0.02).translate(0.19, 0.86, 0.42),
          new THREE.CylinderGeometry(0.04, 0.05, 0.32, 6).rotateX(-0.9).translate(0, 0.72, -0.7)]);
      }
      case 'figure': {    // body only; the head is the trim insert
        return merge([new THREE.CylinderGeometry(0.34, 0.36, 0.08, 16).translate(0, 0.04, 0),
          new THREE.CylinderGeometry(0.1, 0.12, 0.34, 8).translate(-0.11, 0.25, 0), new THREE.CylinderGeometry(0.1, 0.12, 0.34, 8).translate(0.11, 0.25, 0),
          new THREE.CylinderGeometry(0.2, 0.25, 0.4, 14).translate(0, 0.6, 0), new THREE.SphereGeometry(0.2, 12, 6, 0, Math.PI * 2, 0, Math.PI / 2).scale(1.25, 0.45, 1).translate(0, 0.79, 0),
          new THREE.CylinderGeometry(0.06, 0.07, 0.36, 6).translate(-0.3, 0.6, 0.02), new THREE.CylinderGeometry(0.06, 0.07, 0.36, 6).translate(0.3, 0.6, 0.02)]);
      }
      case 'flower2': {
        const g = [new THREE.CylinderGeometry(0.5, 0.55, 0.2, 16).translate(0, 0.1, 0)];
        for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2; g.push(new THREE.SphereGeometry(0.42, 10, 6).scale(1, 0.32, 1).translate(Math.cos(a) * 0.52, 0.28, Math.sin(a) * 0.52)); }
        g.push(...studs([[0, 0]], 0.36, 0.26));
        return merge(g);
      }
      case 'leafplate': {
        const g = [new THREE.CylinderGeometry(0.4, 0.44, H - 0.012, 16).translate(0, (H - 0.012) / 2, 0), ...studs([[0, 0]], H)];
        for (let k = 0; k < 3; k++) { const a = k / 3 * Math.PI * 2 + 0.4; g.push(new THREE.SphereGeometry(0.34, 8, 5).scale(1.35, 0.18, 0.7).rotateY(-a).translate(Math.cos(a) * 0.55, H - 0.06, Math.sin(a) * 0.55)); }
        return merge(g);
      }
      case 'grass': {
        const g = [new THREE.CylinderGeometry(0.3, 0.34, 0.14, 10).translate(0, 0.07, 0)];
        for (let k = 0; k < 7; k++) {
          const a = k / 7 * Math.PI * 2, tilt = 0.22 + (k % 3) * 0.1, hh = 0.75 + (k % 3) * 0.25;
          g.push(new THREE.ConeGeometry(0.07, hh, 4).translate(0, hh / 2, 0).rotateZ(tilt).rotateY(a).translate(Math.cos(a) * 0.08, 0.1, Math.sin(a) * 0.08));
        }
        return merge(g);
      }
      case 'lily': {   // a pad raised clear of the stud below, with a notch and a hint of a rim
        const pad = new THREE.CylinderGeometry(0.48, 0.48, 0.1, 28, 1, false, 0.45, Math.PI * 2 - 0.45).translate(0, 0.26, 0);
        return merge([new THREE.CylinderGeometry(0.34, 0.36, 0.22, 16).translate(0, 0.11, 0), pad]);
      }
      case 'foliage': {
        const g = [new THREE.CylinderGeometry(0.22, 0.22, 0.4, 8).translate(0, 0.2, 0), ...studs([[0, 0]], H, 0.26)];
        const n = 9;
        for (let k = 0; k < n; k++) {
          const a = k / n * Math.PI * 2, rr = k % 2 ? 1.05 : 1.2;
          g.push(new THREE.IcosahedronGeometry(0.44, 0).scale(1.15, 0.62, 1.15).translate(Math.cos(a) * rr, 0.36 + (k % 3) * 0.08, Math.sin(a) * rr));
        }
        g.push(new THREE.IcosahedronGeometry(0.62, 0).scale(1.25, 0.55, 1.25).translate(0, 0.42, 0));
        return merge(g);
      }
      case 'rooftile': {
        // concave barrel-tile roof: flat studded back row, a sagging curve to an upturned lip, ribs every half stud
        const back = -d / 2 + 1, top = H - 0.012, lip = 0.2, N = 10, pts = [];
        const curve = t => [back + (d / 2 - e - back) * t, lip + (top - lip) * Math.pow(1 - t, 1.8) + 0.07 * Math.pow(t, 6)];
        pts.push([-d / 2 + e, 0], [d / 2 - e, 0], [d / 2 - e, lip + 0.07]);
        for (let k = N - 1; k >= 0; k--) pts.push(curve(k / N));
        pts.push([-d / 2 + e, top]);
        const g = [prism(pts, w)];
        for (let i = 0; i < w * 2; i++) {
          const x = -w / 2 + 0.25 + i * 0.5;
          for (let k = 0; k < N; k++) {
            const [z0, y0] = curve(k / N), [z1, y1] = curve((k + 1) / N), len = Math.hypot(z1 - z0, y1 - y0);
            g.push(new THREE.CylinderGeometry(0.1, 0.1, len + 0.02, 6).rotateX(Math.PI / 2 - Math.atan2(y1 - y0, z1 - z0) + Math.PI).translate(x, (y0 + y1) / 2 + 0.03, (z0 + z1) / 2));
          }
        }
        const st = []; for (let i = 0; i < w; i++) st.push([i - (w - 1) / 2, -d / 2 + 0.5]);
        g.push(...studs(st, H));
        return merge(g);
      }
      case 'eavecorner': {
        const l = 0.13, t = H - 0.012, a = -1 + e, b = 1 - e;
        const V = { B1: [a, 0, a], B2: [b, 0, a], B3: [b, 0, b], B4: [a, 0, b], L2: [b, l, a], L3: [b, l + 0.25, b], L4: [a, l, b],
          T1: [a, t, a], T2: [0, t, a], T3: [0, t, 0], T4: [a, t, 0] };
        const faces = [['B1', 'T1', 'T2', 'L2', 'B2'], ['B1', 'B4', 'L4', 'T4', 'T1'], ['L4', 'L3', 'T3', 'T4'], ['L2', 'T2', 'T3', 'L3'],
          ['B4', 'B3', 'L3', 'L4'], ['B2', 'L2', 'L3', 'B3'], ['T1', 'T4', 'T3', 'T2'], ['B1', 'B2', 'B3', 'B4']];
        const pos = [];
        for (const f of faces) for (let i = 1; i < f.length - 1; i++) pos.push(...V[f[0]], ...V[f[i + 1]], ...V[f[i]]);
        const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
        // the upturned horn: a tube curling up and out of the low outer corner, ending in a small knob
        const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(0.55, 0.3, 0.55), new THREE.Vector3(0.95, 0.36, 0.95), new THREE.Vector3(1.22, 0.62, 1.22), new THREE.Vector3(1.3, 1.02, 1.3)]);
        const horn = [new THREE.TubeGeometry(curve, 12, 0.13, 8, false), new THREE.SphereGeometry(0.15, 10, 8).translate(1.3, 1.04, 1.3)];
        return merge([g, ...horn, ...studs([[-0.5, -0.5]], H)]);
      }
      case 'post': return merge([new THREE.CylinderGeometry(0.3, 0.34, H - 0.2, 14).translate(0, (H - 0.2) / 2, 0), new THREE.CylinderGeometry(0.42, 0.36, 0.2, 14).translate(0, H - 0.1, 0),
        ...studs([[0, 0]], H)]);
      case 'chain': {
        const g = [], span = w - 1, sag = 0.55, n = Math.round(span * 5);
        for (const s of [-1, 1]) g.push(new THREE.TorusGeometry(0.16, 0.04, 6, 10).rotateX(Math.PI / 2).translate(s * span / 2, 0.06, 0));
        for (let k = 0; k <= n; k++) {
          const t = k / n, x = -span / 2 + span * t, y = 0.06 - sag * 4 * t * (1 - t);
          const link = new THREE.TorusGeometry(0.09, 0.028, 5, 8).scale(1.5, 1, 1);
          if (k % 2) link.rotateX(Math.PI / 2);
          g.push(link.rotateZ(-Math.atan(sag * 4 * (1 - 2 * t) / span) * -1).translate(x, y, 0));
        }
        return merge(g);
      }
      case 'flag': {   // cloth only; the pole is the trim insert
        const g = [], top = H - 0.1;
        for (let k = 0; k < 4; k++) g.push(new THREE.BoxGeometry(0.42, 0.95, 0.05).rotateY((k % 2 ? 0.18 : -0.18)).translate(0.3 + k * 0.4, top - 0.6, (k % 2 ? 0.04 : -0.04)));
        return merge(g);
      }
      case 'finial': return merge([new THREE.CylinderGeometry(0.3, 0.34, 0.12, 14).translate(0, 0.06, 0), new THREE.CylinderGeometry(0.08, 0.1, 0.25, 8).translate(0, 0.24, 0),
        new THREE.SphereGeometry(0.24, 14, 10).translate(0, 0.5, 0), new THREE.SphereGeometry(0.13, 10, 8).translate(0, 0.82, 0), new THREE.ConeGeometry(0.07, 0.35, 8).translate(0, 1.08, 0)]);
      default: return block(w, d, T.h, true);
    }
  }
  // Printed decoration: a thin textured plane on the part's top face (tiles) or front face (+z, bricks). It keeps UVs.
  const decalCache = new Map();
  function decalGeometry(t) {
    if (decalCache.has(t)) return decalCache.get(t);
    const T = TYPES[t], H = T.h * PLATE;
    const g = T.face === 'top' ? new THREE.PlaneGeometry(T.w - 0.1, T.d - 0.1).rotateX(-Math.PI / 2).translate(0, H + 0.004, 0)
      : new THREE.PlaneGeometry(T.w - 0.08, H - 0.07).translate(0, H / 2, T.d / 2 + 0.004);
    decalCache.set(t, g);
    return g;
  }
  // Extra always-transparent geometry that belongs to a part (glass of windows, door leaf)
  function buildInsert(t) {
    const T = TYPES[t];
    if (T.kind === 'window') { const H = T.h * PLATE; return new THREE.BoxGeometry(T.w - 0.34, H - 0.34, 0.06).translate(0, H / 2, 0.05); }
    if (T.kind === 'door') {
      const H = T.h * PLATE, g = [bevelBox(T.w - 0.4, H - 0.36, 0.14).translate(0, H / 2, 0.1)];
      for (let k = 0; k < 3; k++) g.push(new THREE.BoxGeometry(T.w - 0.9, 0.06, 0.06).translate(0, 0.9 + k * 2.2, 0.2));
      g.push(new THREE.SphereGeometry(0.1, 8, 6).translate(T.w / 2 - 0.5, H * 0.45, 0.22));
      return merge(g);
    }
    const H = T.h * PLATE;
    if (T.kind === 'lantern') return merge([new THREE.CylinderGeometry(0.05, 0.05, 0.36, 6).translate(0, H - 0.18, 0), new THREE.CylinderGeometry(0.26, 0.3, 0.1, 14).translate(0, 1.33, 0),
      new THREE.CylinderGeometry(0.3, 0.26, 0.1, 14).translate(0, 0.47, 0), new THREE.CylinderGeometry(0.03, 0.03, 0.18, 5).translate(0, 0.34, 0),
      new THREE.ConeGeometry(0.1, 0.26, 8).rotateX(Math.PI).translate(0, 0.14, 0)]);
    if (T.kind === 'figure') return merge([new THREE.SphereGeometry(0.19, 14, 10).translate(0, 1.0, 0)]);
    if (T.kind === 'flag') return merge([new THREE.CylinderGeometry(0.28, 0.32, 0.14, 12).translate(0, 0.07, 0), new THREE.CylinderGeometry(0.07, 0.07, H - 0.1, 8).translate(0, H / 2, 0),
      new THREE.SphereGeometry(0.11, 8, 6).translate(0, H - 0.04, 0)]);
    return null;
  }
  function geometry(t, w, d) {
    const k = t + (w ? '|' + w + 'x' + d : '');
    if (!geoCache.has(k)) geoCache.set(k, build(t, w, d));
    return geoCache.get(k);
  }
  const insertCache = new Map();
  function insertGeometry(t) { if (!insertCache.has(t)) insertCache.set(t, buildInsert(t)); return insertCache.get(t); }

  root.Parts = { PLATE, COLORS, colorKey, TYPES, typeKey, importKey, cellsOf, placedCells, geometry, insertGeometry, decalGeometry, BASEPLATE_ID,
    RB_PART, rbParts, rbColor,
    setThree(t) { THREE = t; } };
})(typeof window !== 'undefined' ? window : globalThis);
