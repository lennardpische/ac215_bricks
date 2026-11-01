// Supplier kits (engine11): the moulds and colours one factory makes, as data. B.options({ kit: 'shantou' }) makes the
// compiler re-express the finished model with only the kit's part types and recolour it to the kit's palette
// (Compiler, "Kits" section in src/compile.js). Nothing here runs unless a design asks for a kit.
//   shapes   every mould as an engine part type: key (Parts.TYPES), ref (where it is in the supplier's catalogue),
//            label (as printed there), zh (Chinese name), extra (second element sold with it: glass, door panel)
//   palette  [code, approximate hex, description]; T codes are transparent. Hex values are read off a photo of the chart.
//   colours  engine colour key -> supplier code (our choices, ../suppliers/Shantou-Chenghai/colour-mapping.csv); an
//            engine colour that is missing here gets the nearest palette code by hex (solid for solid, T for trans)
(function (root) {
  'use strict';
  const KITS = {
    shantou: {
      name: 'Shantou Chenghai mould catalogue',
      supplier: 'Shantou Chenghai toy factory (模号.pdf, received 2026-10-14)',
      shapes: [
        { key: 'plate 1x1', ref: 'p1 row1 col1', label: '1x1', zh: '板 1x1' },
        { key: 'plate 1x2', ref: 'p1 row1 col2', label: '1x2', zh: '板 1x2' },
        { key: 'plate 1x3', ref: 'p1 row1 col3', label: '1x3', zh: '板 1x3' },
        { key: 'plate 1x4', ref: 'p1 row1 col4', label: '1x4', zh: '板 1x4' },
        { key: 'plate 1x6', ref: 'p1 row1 col5', label: '1x6', zh: '板 1x6' },
        { key: 'plate 1x8', ref: 'p1 row1 col6', label: '1x8', zh: '板 1x8' },
        { key: 'plate 2x2', ref: 'p1 row1 col7', label: '2x2', zh: '板 2x2' },
        { key: 'plate 2x3', ref: 'p1 row1 col8', label: '2x3', zh: '板 2x3' },
        { key: 'plate 2x4', ref: 'p3 row1 col1', label: '2x4', zh: '板 2x4' },
        { key: 'plate 2x6', ref: 'p3 row1 col2', label: '2x6', zh: '板 2x6' },
        { key: 'plate 2x8', ref: 'p3 row1 col3', label: '2x8', zh: '板 2x8' },
        { key: 'plate 6x6', ref: 'p3 row2 col5', label: '6X6(哑光)', zh: '6x6 (哑光)' },
        { key: 'plate 8x16', ref: 'p1 row3 col1', label: '8X16', zh: '底板 8x16' },
        { key: 'tile 1x1', ref: 'p1 row2 col1', label: '1x1', zh: '光面板 1x1' },
        { key: 'tile 1x2', ref: 'p1 row2 col2', label: '1x2', zh: '光面板 1x2' },
        { key: 'tile 1x3', ref: 'p1 row2 col3', label: '1x3', zh: '光面板 1x3' },
        { key: 'tile 1x4', ref: 'p1 row2 col4', label: '1x4', zh: '光面板 1x4' },
        { key: 'tile 1x6', ref: 'p1 row2 col5', label: '1x6', zh: '光面板 1x6' },
        { key: 'tile 1x8', ref: 'p1 row2 col6', label: '1x8', zh: '光面板 1x8' },
        { key: 'tile 2x2', ref: 'p1 row2 col7', label: '2x2', zh: '光面板 2x2' },
        { key: 'tile 2x3', ref: 'p1 row2 col8', label: '2x3', zh: '光面板 2x3' },
        { key: 'tile 2x4', ref: 'p3 row2 col1', label: '2x4', zh: '光面板 2x4' },
        { key: 'tile 4x4', ref: 'p3 row2 col4', label: '4X4', zh: '光面板 4x4' },
        { key: 'round plate 1x1', ref: 'p3 row1 col4', label: '圆形1x1', zh: '圆形 1x1' },
        { key: 'round tile 1x1', ref: 'p1 row3 col2', label: '1X1', zh: '圆形光面 1x1' },
        { key: 'round tile 2x2', ref: 'p1 row3 col3', label: '2X2', zh: '圆形光面 2x2' },
        { key: 'window 1x2x2', ref: 'p2 row1 col2', label: '1*2*2M', zh: '窗框 1*2*2M', extra: { ref: 'p2 row3 col1', label: '1*2*2M', zh: '玻璃 1*2*2M', name: 'glass' } },
        { key: 'window 1x2x3', ref: 'p2 row1 col5', label: '1*2*3M', zh: '窗框 1*2*3M', extra: { ref: 'p2 row3 col2', label: '1*2*3M', zh: '玻璃 1*2*3M', name: 'glass' } },
        { key: 'window 1x4x3', ref: 'p2 row1 col8', label: '1*4*3M', zh: '窗框 1*4*3M', extra: { ref: 'p2 row3 col7', label: '1*4*3M', zh: '玻璃 1*4*3M', name: 'glass' } },
        { key: 'door 1x4x6', ref: 'p2 row2 col3', label: '1*4*6M', zh: '门框 1*4*6M', extra: { ref: 'p2 row3 col6', label: '1*4*6M', zh: '门板 1*4*6M', name: 'door panel' } },
      ],
      // 2x2 wedge tiles (p1 row3 col7/col8) and the larger frames on pages 2 and 4 have no engine type yet
      palette: [
        ['S031', '#E3001B', 'red'], ['S032', '#FF7A12', 'orange'], ['S033', '#8B0F10', 'dark red'], ['S034', '#C8105A', 'magenta'],
        ['S035', '#F25AA8', 'pink'], ['S036', '#F5B3DA', 'light pink'], ['S037', '#B784CF', 'medium lavender'], ['S038', '#C8B6E6', 'lavender'],
        ['S039', '#2D3326', 'very dark green / almost black'], ['S040', '#00A050', 'green'], ['S041', '#33D47A', 'bright green'], ['S042', '#A3CA21', 'lime'],
        ['S043', '#CDEEAA', 'pale yellow-green'], ['S044', '#8E9055', 'olive green'], ['S045', '#7DB6A6', 'sand green'], ['S046', '#C3EEE8', 'light aqua'],
        ['S047', '#C68A2E', 'dark ochre / mustard'], ['S048', '#FFB300', 'bright light orange'], ['S049', '#FFD430', 'yellow'], ['S050', '#F8E39A', 'light yellow / cream'],
        ['S051', '#DDC28F', 'tan'], ['S052', '#A88B63', 'dark tan'], ['S053', '#14275A', 'dark blue'], ['S054', '#6D35C6', 'purple'],
        ['S055', '#1272DE', 'blue'], ['S056', '#20AAF0', 'dark azure'], ['S057', '#6FD3F5', 'medium azure'], ['S058', '#AAD5FB', 'light blue'],
        ['S059', '#101012', 'black'], ['S060', '#F2F2F2', 'white'], ['S061', '#A6A9AE', 'light grey'], ['S062', '#6A6D72', 'dark grey'],
        ['S063', '#8A8E96', 'medium grey'], ['S064', '#323434', 'very dark grey'], ['S065', '#3A1612', 'dark brown'], ['S066', '#6A2416', 'reddish brown'],
        ['S067', '#A63F18', 'rust / dark orange-red'], ['S068', '#B8692F', 'medium nougat / brown-orange'], ['S069', '#E5966E', 'nougat'], ['S070', '#F5CAB4', 'light nougat'],
        ['S071', '#7B90B2', 'sand blue'], ['S072', '#FFD733', 'yellow (2)'], ['S073', '#C23A10', 'dark orange-red'], ['S074', '#FF6A3D', 'coral orange'],
        ['S075', '#10B5D0', 'dark turquoise / cyan'], ['S076', '#0B4A30', 'dark green'], ['S077', '#FF6E72', 'coral'], ['S078', '#0A5A78', 'dark teal blue'],
        ['S079', '#E9B7C8', 'light pink (2)'], ['S080', '#F33F96', 'hot pink'], ['S081', '#F3EBB0', 'cream'], ['S082', '#57D2DC', 'medium azure (2)'],
        ['S083', '#E6C7D2', 'pale pink'], ['S084', '#ECA910', 'golden orange'], ['S085', '#A8E2E2', 'light aqua (2)'], ['S086', '#A6D3F7', 'light blue (2)'],
        ['S087', '#F68FD0', 'pink (2)'], ['S088', '#AAE3D4', 'pale mint'], ['S090', '#ECAFBA', 'pink (3)'], ['S094', '#E68C8A', 'salmon'],
        ['S095', '#FC8396', 'coral pink'], ['S097', '#6AB2E8', 'medium blue'], ['S102', '#E60F24', 'red (2)'],
        ['T001', '#E0161E', 'trans red'], ['T002', '#FF4F1A', 'trans orange-red'], ['T003', '#F5A970', 'trans orange (light)'], ['T004', '#F03CA8', 'trans dark pink'],
        ['T005', '#F0A0D8', 'trans pink'], ['T006', '#30D060', 'trans green'], ['T007', '#C8F040', 'trans bright green'], ['T008', '#F2E68A', 'trans yellow (light)'],
        ['T009', '#F7A020', 'trans orange'], ['T010', '#1A8EE6', 'trans blue'], ['T011', '#58D2E6', 'trans light blue'], ['T012', '#B9E6E2', 'trans light aqua'],
        ['T014', '#1E1428', 'trans black'], ['T015', '#A89B90', 'trans brown / smoke'], ['T016', '#E0A030', 'trans amber'], ['T018', '#C9A040', 'trans gold / yellow'],
        ['T019', '#EEEEEE', 'trans clear'],
      ],
      colours: {
        darkred: 'S033', darkgray: 'S062', reddishbrown: 'S066', green: 'S040', white: 'S060', lightgray: 'S061', black: 'S059',
        warmcream: 'S081', tan: 'S051', darkgreen: 'S076', darkbrown: 'S065', transblack: 'T014', red: 'S031', brightgreen: 'S041',
        darktan: 'S052', sandgreen: 'S045', yellow: 'S049', orange: 'S032', brightlightorange: 'S048', lime: 'S042', darkorange: 'S067',
        darkblue: 'S053', blue: 'S055', transyellow: 'T008', pearlgold: 'S047', mediumnougat: 'S068', nougat: 'S069', lightnougat: 'S070',
        silver: 'S063', coral: 'S077', blossompink: 'S079', mediumblue: 'S097', olivegreen: 'S044',
      },
      base: 'plate 8x16',      // the catalogue's 底板 (base plate): the model's baseplate area is laid in these, one plate thick
    },
  };
  const Kits = { KITS, get: name => KITS[name] || null };
  root.Kits = Kits;
  if (typeof module !== 'undefined' && module.exports) module.exports = Kits;
})(typeof window !== 'undefined' ? window : globalThis);
