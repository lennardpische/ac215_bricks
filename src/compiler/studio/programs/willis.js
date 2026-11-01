// BrickedUp M3 benchmark program 'willis' (studio engine). Source: studio/models/arch-willis.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Willis Tower (Sears Tower), Chicago (SOM, 1974), 442 m roof, 527 m to the antenna tips, in LEGO Architecture style.
// Scale: 1 stud = 3.8 m, one 1x2x2 window = two storeys. Nine 23 m square framed tubes (6 x 6 studs) are bundled in a
// 3 x 3 grid; two end at floor 50, two at 66, three at 90 and the last two rise to 108. Every exposed face is clad in
// black-framed windows of bronze glass, broken by the dark louvred bands of the mechanical floors; the glass boxes
// of the Skydeck Ledge jut from the west face, and the twin white antennas crown the roof. Around it: Wacker Drive,
// Adams Street, Franklin Street and Jackson Boulevard, the plaza and the lower Loop neighbours.
module.exports = {
  key: 'willis', studio_id: 'willis', section: 'architecture',
  title: 'Willis Tower',
  description: 'SOM\'s Willis (Sears) Tower in Chicago: nine bundled square tubes of black-framed bronze windows that stop at floors 50, 66, 90 and 108, the louvred mechanical bands, the Skydeck Ledge and the twin antennas.',
  design: function (B, Math) {
    B.title('Willis Tower');
    B.description('Willis Tower, Chicago (SOM, 1974, 442 m roof, 527 m antennas). Nine square framed tubes bundled 3 x 3, each clad in black aluminium and bronze glass: the north-west and south-east tubes stop at floor 50, the north-east and south-west at 66, the north, east and south at 90, and the west and centre tubes rise to 108 with the twin antennas. Louvred mechanical bands, the glass boxes of the Skydeck Ledge, and the Loop streets around the plaza.');
    B.view([0.72, 0.18, 1.0, 0.45]);
    B.studs(true);

    const X0 = 15, Z0 = 15, T = 6, G = 3, LV = 6;                                // tube 6x6, one level = 6 plates
    const lv = f => Math.round(f / 2.2);                                          // storey -> window level
    const TOP = [[lv(50), lv(90), lv(66)], [lv(108), lv(108), lv(90)], [lv(66), lv(90), lv(50)]];   // [row N->S][col W->E]
    const MECH = new Set([lv(31), lv(65), lv(89), lv(105)]);
    const Y1 = G + 9;                                                              // top of the lobby storey
    B.base(48, 48, 'black');

    B.sub('Base and Loop streets', () => {
      B.skirt(0, 0, 48, 48, { colour: 'darkgray', fill: false });
      B.box(1, 1, 46, 46, 0, 1, 'black');
      B.box(1, 1, 46, 44, 1, 1, 'darkgray');
      B.box(10, 46, 28, 1, 1, 1, 'darkgray', { top: 'tile', keepTile: true });                     // plain nameplate strip
      B.box(2, 2, 44, 43, 2, 1, 'darkgray', { top: 'tile', keepTile: true });                      // streets
      B.box(9, 9, 30, 30, 2, 1, 'lightgray', { top: 'tile' });                     // the block and plaza
      for (let k = 3; k < 45; k += 4) { B.paint(5, k, 1, 2, 2, 1, 'white'); B.paint(42, k, 1, 2, 2, 1, 'white'); B.paint(k, 5, 2, 1, 2, 1, 'white'); B.paint(k, 42, 2, 1, 2, 1, 'white'); }
    });
    B.sub('Loop neighbours', () => {
      for (const [x, z, w, d, h, c] of [[2, 2, 6, 6, 21, 'tan'], [40, 2, 6, 6, 30, 'lightgray'], [2, 40, 6, 6, 18, 'reddishbrown'], [40, 40, 6, 5, 24, 'darktan']]) {
        B.box(x, z, w, d, 2, h, c);
        for (let y = 5; y + 3 < 2 + h; y += 6) { B.paint(x, z + 1, 1, d - 2, y, 3, 'black'); B.paint(x + w - 1, z + 1, 1, d - 2, y, 3, 'black'); B.paint(x + 1, z, w - 2, 1, y, 3, 'black'); B.paint(x + 1, z + d - 1, w - 2, 1, y, 3, 'black'); }
        B.box(x, z, w, d, 2 + h, 1, 'darkgray', { top: 'tile' });
      }
    });
    B.sub('Lobby', () => {
      B.box(X0 + 1, Z0 + 1, 3 * T - 2, 3 * T - 2, G, 9, 'transyellow');             // the lit lobby behind the glass
      for (let i = 1; i + 2 <= 3 * T - 1; i += 2) {
        B.window(X0 + i, Z0 + 1, G, 'z', { size: 3, color: 'black', glass: 'transclear' });
        B.window(X0 + i, Z0 + 3 * T - 2, G, 'z', { size: 3, color: 'black', glass: 'transclear' });
      }
      for (let i = 0; i < 4; i++) for (const [x, z] of [[X0 + i * 5 + (i === 3 ? 2 : 0), Z0], [X0 + i * 5 + (i === 3 ? 2 : 0), Z0 + 3 * T - 1]]) B.box(x, z, 1, 1, G, 9, 'black');
      for (const z of [Z0 + 5, Z0 + 12]) for (const x of [X0, X0 + 3 * T - 1]) B.box(x, z, 1, 1, G, 9, 'black');
      // transfer floor: two crossed layers
      for (let z = Z0; z < Z0 + 18; z += 2) { B.part('plate 2x10', X0, z, Y1, 'black'); B.part('plate 2x8', X0 + 10, z, Y1, 'black'); }
      for (let x = X0; x < X0 + 18; x += 2) { B.part('plate 2x8', x, Z0, Y1 + 1, 'black', 1); B.part('plate 2x10', x, Z0 + 8, Y1 + 1, 'black', 1); }
    });

    B.sub('Plaza trees, planters and street life', () => {
      for (const [x, z] of [[9, 9], [33, 9], [9, 33], [33, 33]]) B.box(x, z, 6, 6, 3, 1, 'green', { tag: 'ground' });
      for (const [x, z] of [[11, 11], [35, 11], [11, 35], [35, 35]]) B.lollipop(x, z, 4, { tiers: 3, colours: ['green', 'darkgreen'], top: 'lime' });
      for (const x of [20, 27]) { B.lollipop(x, 11, 3, { tiers: 2, colours: ['green', 'brightgreen'] }); B.lollipop(x, 36, 3, { tiers: 2, colours: ['green', 'brightgreen'] }); }
      for (const z of [20, 27]) { B.lollipop(11, z, 3, { tiers: 2, colours: ['green', 'brightgreen'] }); B.lollipop(36, z, 3, { tiers: 2, colours: ['green', 'brightgreen'] }); }
      for (const [x, z] of [[9, 9], [33, 9], [9, 33], [33, 33]]) B.meadow(x, z, 6, 6, 4, { base: null, density: 0.5, seed: x + z, colours: { red: 0.35, yellow: 0.35, white: 0.3 }, grass: 0.1 });
      for (const [x, z] of [[16, 10], [31, 10], [16, 37], [31, 37], [10, 16], [10, 31], [37, 16], [37, 31]]) B.lamp(x, z, 3, 'black');
      const car = (x, z, c, al) => al ? (B.box(x, z, 2, 4, 3, 1, 'black'), B.box(x, z, 2, 4, 4, 2, c), B.box(x, z + 1, 2, 2, 6, 2, 'transblack'), B.box(x, z + 1, 2, 2, 8, 1, c, { top: 'tile' }))
        : (B.box(x, z, 4, 2, 3, 1, 'black'), B.box(x, z, 4, 2, 4, 2, c), B.box(x + 1, z, 2, 2, 6, 2, 'transblack'), B.box(x + 1, z, 2, 2, 8, 1, c, { top: 'tile' }));
      car(12, 3, 'yellow'); car(26, 6, 'red'); car(18, 41, 'darkblue'); car(30, 43, 'yellow');
      car(3, 14, 'white', 1); car(6, 26, 'yellow', 1); car(40, 18, 'black', 1); car(43, 30, 'yellow', 1);
      B.figures(9, 9, 30, 30, 3, { count: 18, colours: ['black', 'darkblue', 'white', 'red', 'tan', 'coral', 'darkgreen'], seed: 7 });
    });
    // one window level of the bundle: each tube still rising gets a dark core and windows on its exposed faces
    const alive = (r, c, L) => r >= 0 && r < 3 && c >= 0 && c < 3 && L < TOP[r][c];
    const level = (L, y) => {
      for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
        if (!alive(r, c, L)) continue;
        const x = X0 + c * T, z = Z0 + r * T;
        if (MECH.has(L)) {                                                          // louvred mechanical band
          B.box(x, z, T, T, y, LV, 'black');
          B.paint(x, z, T, T, y + 1, 1, 'darkgray'); B.paint(x, z, T, T, y + 4, 1, 'darkgray');
          continue;
        }
        // A bronze-glass skin (3 plates of each 6-plate level) over the black core on every exposed face, with black
        // mullions standing one stud proud, so each bundled tube reads with real depth. Mullions sit 1 stud in from the
        // tube corners, so the re-entrant seams between tubes stay crisp.
        B.box(x, z, T, T, y, LV, 'black');
        const GLS = 'transclear', MU = { every: 3, colour: 'black' };
        const n = !alive(r - 1, c, L), s = !alive(r + 1, c, L), wv = !alive(r, c - 1, L), e = !alive(r, c + 1, L);
        if (n) B.paint(x, z, T, 1, y, 3, GLS);
        if (s) B.paint(x, z + T - 1, T, 1, y, 3, GLS);
        if (wv) B.paint(x, z, 1, T, y, 3, GLS);
        if (e) B.paint(x + T - 1, z, 1, T, y, 3, GLS);
        if (n) B.mullions(x + 1, z, T - 2, LV, y, 'n', MU);
        if (s) B.mullions(x + 1, z + T - 1, T - 2, LV, y, 's', MU);
        if (wv && !(L === lv(103) && r === 1)) B.mullions(x, z + 1, T - 2, LV, y, 'w', MU);
        if (e) B.mullions(x + T - 1, z + 1, T - 2, LV, y, 'e', MU);
      }
    };
    const cap = (L, y) => {
      for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) if (TOP[r][c] === L) B.box(X0 + c * T, Z0 + r * T, T, T, y, 1, 'darkgray', { top: 'tile' });
    };
    const LMAX = lv(108);
    const stages = [[0, lv(31)], [lv(31), lv(50)], [lv(50), lv(66)], [lv(66), lv(90)], [lv(90), LMAX]];
    const names = ['Lower tower', 'Tower to floor 50', 'Tower to floor 66', 'Tower to floor 90', 'Tower to floor 108'];
    let y = Y1 + 2;
    stages.forEach(([a, b], k) => B.sub(names[k], () => {
      for (let L = a; L < b; L++) { if (L > 0) cap(L, y); level(L, y); y += LV; }
    }));
    B.sub('Roof, Skydeck Ledge and antennas', () => {
      cap(LMAX, y);
      // the glass boxes of the Ledge jut out of the west face at floor 103
      const yl = Y1 + 2 + lv(103) * LV;
      for (const z of [Z0 + 7, Z0 + 8]) { B.part('brick 1x2', X0 - 1, z, yl, 'transclear'); B.part('brick 1x2', X0 - 1, z, yl + 3, 'transclear'); }
      // rooftop plant and the twin antennas
      B.box(X0 + 2, Z0 + 8, 8, 4, y + 1, 3, 'darkgray');
      for (const x of [X0 + 3, X0 + 8]) {
        B.part('round brick 2x2', x - 1, Z0 + 9, y + 4, 'white');
        for (let k = 0; k < 5; k++) B.part('round brick 1x1', x - 1, Z0 + 9, y + 7 + 3 * k, 'white');
        B.part('bar 6', x - 1, Z0 + 9, y + 22, 'white');
      }
    });
  },
};
