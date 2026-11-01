"""Hand-written teacher BrickSpecs (BrickSpec v1) for the 87 real buildings with an OSM footprint.

Written by the teacher (claude (agent), workstream S2, Milestone 3) from the OSM footprint and height, the distill-r1
massing programs (tiers, roofs, towers) and published figures. Compact notation, expanded by `T()`:
  t  = tiers [(top_m, 's', scale) | (top_m, 'i', inset_m)], from the ground
  r  = roof (type, height_m, scale)                      (default flat)
  tw = towers [(u, v, r_m, height_m, roof)]  u, v in 0..1 of the footprint bbox (x east, z south)
  c  = colours (wall, trim, roof, base, glass)
  x  = twist_deg, tp = taper_top, ct = courtyard_inset_m, b = bands_every_m
  H  = height override (OSM height wrong or missing), Hs = why
  d  = the teacher's structural description (<= 60 words), used as one prompt phrasing
"""

GLASS = ("transblack",)


def T(t, r=None, tw=(), c=("lightgray", "white", "darkgray", "darkgray", "transblack"), x=0, tp=0, ct=0, b=0):
    spec = {"tiers": [{"top_m": top, ("scale" if k == "s" else "inset_m"): v} for top, k, v in t]}
    spec["roof"] = {"type": r[0], "height_m": r[1], "scale": r[2]} if r else {"type": "flat", "height_m": 0, "scale": 1}
    spec["twist_deg"] = x
    spec["taper_top"] = tp
    spec["courtyard_inset_m"] = ct
    spec["towers"] = [{"u": u, "v": v, "r_m": rr, "height_m": h, "roof": rf} for u, v, rr, h, rf in tw]
    spec["colours"] = dict(zip(("wall", "trim", "roof", "base", "glass"), c))
    spec["bands_every_m"] = b
    return spec


GLASSTOWER = ("transblack", "lightgray", "darkgray", "darkgray", "transblack")
STEEL = ("lightgray", "white", "darkgray", "darkgray", "transclear")
STONE = ("tan", "white", "darkgray", "darktan", "transblack")
LIME = ("white", "lightgray", "darkgray", "lightgray", "transblack")
BRICK = ("reddishbrown", "white", "darkgray", "darkgray", "transblack")

S = {}
D = {}
H = {}

def add(key, spec, d, h=None, why=None):
    S[key] = spec
    D[key] = d
    if h is not None:
        H[key] = (h, why)

# --- towers -----------------------------------------------------------------------------------------------------
add("cctv", T([(55, "i", 0), (190, "s", 0.92), (245, "i", 0)], ct=48, c=("darkgray", "black", "darkgray", "darkgray", "transblack"), b=0),
    "Two leaning towers rise from an L-shaped 55 m podium and join in a cantilevered overhang at the top, so the "
    "building closes into a loop around a central court; dark glass with a diagonal steel grid.")
add("citic", T([(32, "i", 0), (150, "s", 0.86), (320, "s", 0.72), (440, "s", 0.8), (528, "s", 0.88)],
               c=GLASSTOWER, b=0),
    "Rounded-square glass tower shaped like an ancient zun vessel: wide at the base, waisted to about 70% at "
    "mid-height and flaring again toward a broad flat crown at 528 m.")
add("willis", T([(203, "i", 0), (270, "s", 0.82), (325, "s", 0.6), (442, "s", 0.42)], r=("spire", 85, 0.12),
                c=("black", "darkgray", "black", "darkgray", "transblack")),
    "Bundled tube of nine square tubes in black aluminium and bronze glass; tubes terminate at floors 50, 66 and 90, "
    "leaving two tubes to the 442 m roof; two white antennas rise to 527 m.")
add("esb", T([(30, "i", 0), (90, "s", 0.72), (110, "s", 0.63), (272, "s", 0.52), (320, "s", 0.4), (381, "s", 0.18)],
             r=("spire", 62, 0.25), c=("tan", "white", "lightgray", "darkgray", "transblack"), b=0),
    "Art Deco limestone tower: a five-storey base fills the lot, setbacks at the 6th, 21st, 25th, 72nd and 81st "
    "floors step the shaft in, then the mooring mast and antenna rise from 381 m to 443 m.")
add("burj", T([(160, "i", 0), (300, "s", 0.82), (420, "s", 0.62), (520, "s", 0.42), (585, "s", 0.25)],
              r=("spire", 243, 0.15), c=("lightgray", "white", "lightgray", "darkgray", "transclear")),
    "Y-shaped tower of three wings around a hexagonal core; the wings step back in a spiral as it rises, ending in "
    "the central core at about 585 m and a telescoping spire to 828 m. Silver glass and steel.")
add("petronas", T([(400, "i", 0)],
                  tw=[(0.68, 0.24, 3, 452, "spire"), (0.2, 0.72, 3, 452, "spire")],
                  c=("lightgray", "white", "lightgray", "darkgray", "transclear"), b=0),
    "Twin 88-storey stainless-steel towers on an eight-point Islamic star plan, stepping in through several "
    "setbacks to pinnacles at 452 m, linked by a skybridge at floors 41-42 above a shared podium.")
add("shanghai", T([(40, "i", 0), (200, "s", 0.88), (400, "s", 0.74), (560, "s", 0.6), (600, "s", 0.55)],
                  r=("flat", 0, 1), x=120, tp=0.1, c=("transclear", "white", "lightgray", "darkgray", "transclear")),
    "Rounded-triangle glass tower that rotates about 120 degrees from base to top while tapering to about half its "
    "base size, with a notch running up one corner; 632 m.")
add("taipei", T([(36, "i", 0), (100, "s", 0.6), (136, "s", 0.48), (172, "s", 0.48), (208, "s", 0.48),
                 (244, "s", 0.48), (280, "s", 0.48), (316, "s", 0.48), (352, "s", 0.48), (388, "s", 0.48),
                 (448, "s", 0.25)], r=("spire", 60, 0.2), c=("sandgreen", "white", "lightgray", "darkgray", "transclear"), b=36),
    "Pagoda-like green-glass tower: a stepped mall podium, a truncated-pyramid base to 100 m, eight flared "
    "eight-storey modules stacked like bamboo, a small crown and a spire to 508 m.")
add("washington", T([(152, "s", 1.0)], r=("pyramid", 17, 1.0), tp=0.33, c=LIME),
    "Hollow marble obelisk on a 16.8 m square base, tapering to about 10.5 m at 152 m, topped by a pyramidion to "
    "169 m; a faint colour change a third of the way up marks the pause in construction.")
add("chrysler", T([(60, "i", 0), (180, "s", 0.68), (230, "s", 0.5), (250, "s", 0.36), (280, "s", 0.24)],
                  r=("spire", 39, 0.4), c=("lightgray", "white", "lightgray", "darkgray", "transblack")),
    "Art Deco tower with setbacks over a full-lot base, a terraced stainless-steel crown of seven radiating "
    "sunburst arches and a needle spire to 319 m.")
add("one-wtc", T([(57, "i", 0), (180, "s", 0.9), (300, "s", 0.78), (417, "s", 0.66)], r=("spire", 124, 0.12), x=45,
                 c=("transclear", "white", "lightgray", "lightgray", "transclear")),
    "Glass tower on a 57 m cubic podium; the square's edges are chamfered into eight triangles, so the plan turns "
    "45 degrees as it rises to a square roof at 417 m, then a 124 m spire to 1,776 ft.")
add("shard", T([(20, "i", 0), (100, "s", 0.8), (180, "s", 0.58), (240, "s", 0.4), (280, "s", 0.24)],
               r=("spire", 30, 0.6), tp=0.3, c=("transclear", "white", "transclear", "lightgray", "transclear")),
    "Irregular glass pyramid of eight sloping shards that taper almost linearly to a splintered open tip at 310 m.")
add("cn-tower", T([(30, "i", 0), (150, "s", 0.55), (335, "s", 0.3), (352, "s", 0.85), (447, "s", 0.2)],
                  r=("spire", 106, 0.12), c=("lightgray", "darkgray", "lightgray", "darkgray", "transblack")),
    "Concrete tower on three tapering Y legs around a hexagonal core, the doughnut main pod at 335-352 m, a slimmer "
    "shaft to the SkyPod at 447 m and an antenna mast to 553 m.")
add("one-vanderbilt", T([(30, "i", 0), (120, "s", 0.9), (220, "s", 0.78), (310, "s", 0.66), (393, "s", 0.48)],
                        r=("spire", 34, 0.12), tp=0.15, c=("transclear", "white", "lightgray", "tan", "transclear")),
    "Four interlocking tapering glass volumes with terracotta spandrels spiral up to a roof at 393 m and a spire "
    "at 427 m, opposite Grand Central.")
add("432-park", T([(60, "i", 0), (426, "s", 0.56)], c=("white", "white", "white", "lightgray", "transblack"), b=48),
    "Pencil-thin concrete square shaft, 28.5 m wide and 426 m tall, a grid of square windows; open double-height "
    "mechanical floors every twelve storeys read as bands; a low podium fills the lot.")
add("woolworth", T([(110, "i", 0), (150, "s", 0.55), (190, "s", 0.45), (215, "s", 0.36)],
                   r=("pyramid", 23, 0.85), c=("white", "lightgray", "darkgreen", "lightgray", "transblack")),
    "Neo-Gothic Cathedral of Commerce in white terracotta: a U-shaped 30-storey base around a light court, a "
    "square tower on Broadway with small setbacks and a steep green Gothic pyramid and lantern to 241 m.")
add("seagram", T([(40, "i", 0), (157, "s", 0.62)], r=("flat", 0, 1), c=("darktan", "black", "darkgray", "lightgray", "transblack")),
    "Mies van der Rohe's bronze and topaz-glass slab rising sheer 38 storeys from a granite plaza, with a ten-storey "
    "rear bustle filling the back of the lot; 157 m to the roof plant.")
add("rockefeller", T([(30, "i", 0), (100, "s", 0.62), (180, "s", 0.48), (230, "s", 0.4), (260, "s", 0.34)],
                     c=("tan", "white", "darkgray", "darkgray", "transblack")),
    "Art Deco limestone slab, long east to west, rising from low wings over the full block with setbacks stepping "
    "in from the ends as it climbs to 260 m.")
add("hearst", T([(28, "i", 0), (182, "s", 0.66)], c=("transclear", "lightgray", "lightgray", "tan", "transclear")),
    "Foster's triangulated steel-and-glass diagrid tower rising 46 storeys out of the hollowed six-storey Art Deco "
    "stone base.")
add("un-hq", T([(156, "i", 0)], c=("transclear", "white", "lightgray", "white", "transclear"), b=40),
    "Pure thin slab, 39 storeys and 156 m, with green-glass curtain walls on the long faces, white marble end walls "
    "and dark mechanical floors as bands.")
add("john-hancock-chicago", T([(344, "s", 1.0)], tw=[(0.42, 0.5, 2, 457, "flat"), (0.58, 0.5, 2, 457, "flat")], tp=0.42,
                              c=("black", "darkgray", "black", "black", "transblack")),
    "Black tapered box with X-braced faces: 100 storeys, from 82 x 53 m at the base to about 49 x 30 m at the 344 m "
    "roof, with two antenna masts to 457 m.")
add("aon-center-chicago", T([(346, "i", 0)], c=("white", "lightgray", "white", "darkgray", "transblack")),
    "Plain square tube tower of white granite with notched corners and closely spaced vertical piers, rising sheer "
    "from its plaza to 346 m.")
add("trump-chicago", T([(85, "i", 0), (180, "s", 0.82), (270, "s", 0.68), (357, "s", 0.56)], r=("spire", 66, 0.1),
                       c=("lightgray", "white", "lightgray", "darkgray", "transclear")),
    "Stainless-steel and glass tower whose three setbacks line up with the cornices of its neighbours, roof at 357 m "
    "and a spire to 423 m.")
add("marina-city", T([(12, "i", 0)], tw=[(0.32, 0.22, 16, 179, "flat"), (0.68, 0.22, 16, 179, "flat")],
                     c=("white", "white", "lightgray", "darkgray", "transblack")),
    "Two 65-storey concrete corncob towers on the river edge with petal balconies; the lower floors are a spiral "
    "parking ramp, and a 12 m plaza and service block fill the rest of the block.")
add("tribune-tower", T([(25, "i", 0), (104, "s", 0.4), (125, "s", 0.3)], r=("cone", 16, 0.6),
                       c=("lightgray", "white", "lightgray", "darkgray", "transblack")),
    "Neo-Gothic limestone tower on Michigan Avenue: a square shaft to 104 m, then an octagonal crown ringed by "
    "flying buttresses and a lantern to 141 m; lower buildings fill the plot.")
add("hancock-boston", T([(241, "i", 0)], c=("mediumblue", "lightgray", "lightgray", "darkgray", "transclear")),
    "Minimalist rhomboid slab of blue mirror glass, 62 storeys, rising sheer to 241 m with full-height notches "
    "on the short ends.")
add("prudential-boston", T([(215, "s", 1.0), (228.6, "s", 0.55)], c=("lightgray", "darkgray", "lightgray", "darkgray", "transblack"), b=30),
    "Square modernist tower of glass and aluminium panels, 52 storeys, with a top-floor observatory and a smaller "
    "mechanical penthouse to 228.6 m.")
add("custom-house-boston", T([(20, "i", 0), (113, "s", 0.5), (123, "s", 0.55), (133, "s", 0.45)],
                             r=("pyramid", 18, 0.95), c=("white", "lightgray", "sandgreen", "lightgray", "transblack")),
    "Greek Revival custom house with Doric porticoes; a 1915 granite tower rises through its dome to a clock "
    "stage, an open colonnaded belvedere and a pyramid roof at 151 m.")
add("salesforce-tower", T([(296, "s", 1.0), (326, "s", 0.85)], tp=0.15, ct=0,
                          c=("lightgray", "white", "white", "lightgray", "transclear")),
    "Rounded-square glass tower with pale metal fins, tapering gently to about 85% at the top floor, finished with "
    "a 30 m open lattice crown lit at night; 326 m.")
add("coit-tower", T([(10, "i", 0), (60, "s", 0.5)], r=("flat", 4, 0.9), c=("white", "lightgray", "white", "lightgray", "transblack")),
    "Unpainted reinforced-concrete fluted column, 64 m, rising from a mural-lined base pavilion on Telegraph Hill "
    "to an open-arched observation crown.")
add("space-needle", T([(10, "i", 0), (60, "s", 0.28), (150, "s", 0.4), (158, "s", 0.8), (176, "s", 1.0)],
                      r=("spire", 8, 0.2), c=("white", "white", "white", "lightgray", "transblack")),
    "Futuristic observation tower: three pairs of legs pinch to a waist at 60 m and spread again under the "
    "flying-saucer top house at 158-176 m, then a spire to 184 m.")
add("us-bank-tower", T([(220, "i", 0), (260, "s", 0.85), (285, "s", 0.7), (300, "s", 0.55)], r=("flat", 10, 0.6),
                       c=("lightgray", "white", "lightgray", "darkgray", "transblack")),
    "Granite-clad cylinder with square setback blocks; the top steps in through three terraces to a glass crown "
    "ring at 310 m.")
add("comcast-center", T([(25, "i", 0), (296.7, "s", 0.62)], tp=0.2, c=("transclear", "lightgray", "lightgray", "lightgray", "transclear")),
    "Square glass obelisk with softly bevelled corners tapering toward a flat top at 297 m; a 25 m glass winter "
    "garden fills the plaza side.")
add("bank-of-america-plaza", T([(237, "s", 1.0), (262, "s", 0.6)], r=("pyramid", 26, 0.8),
                               tw=[(0.5, 0.5, 2, 311.8, "spire")], c=("darktan", "pearlgold", "pearlgold", "darkgray", "transblack")),
    "Postmodern notched square tower set at 45 degrees to the street grid, in rose granite, topped by a gold-leafed "
    "stepped lattice pyramid and an obelisk spire to 312 m.")
add("first-canadian", T([(298, "i", 0)], c=("white", "lightgray", "white", "darkgray", "transblack")),
    "Canada's tallest office tower: a sheer white-marble square shaft with notched corners, each face a shallow "
    "chevron, 72 storeys to 298 m.")
add("torre-latino", T([(150, "s", 1.0), (170, "s", 0.8), (182, "s", 0.6)], r=("spire", 22, 0.15),
                      c=("transblack", "lightgray", "lightgray", "darkgray", "transblack")),
    "Glass and steel tower, 44 storeys: the top floors step in through four terraces to an observation deck at "
    "182 m, then the telecom mast to 204 m.")
add("torre-reforma", T([(246, "i", 0)], c=("lightgray", "darkgray", "lightgray", "darkgray", "transclear")),
    "Two load-bearing exposed-concrete walls meet at an angle and a glass curtain wall closes the triangle; a sheer "
    "prism 246 m tall on the Reforma corner.")
add("gran-torre", T([(261, "s", 1.0), (300, "s", 0.85)], tp=0.15, ct=0, c=("transclear", "white", "lightgray", "lightgray", "transclear")),
    "The tallest tower in Latin America: a gently tapering chamfered glass square to 261 m with a 39 m open "
    "crown, 300 m.")
add("edificio-italia", T([(160, "i", 0), (168, "s", 0.9)], c=("white", "lightgray", "lightgray", "darkgray", "transblack"), b=20),
    "Curved concrete slab of 46 storeys rising sheer to about 160 m, with the Terraco Italia restaurant on top at "
    "168 m.")
add("copan", T([(12, "i", 0), (118.4, "s", 0.98)], c=("white", "lightgray", "lightgray", "darkgray", "transblack"), b=4),
    "Niemeyer's sinuous S-curve concrete slab, 38 storeys, rising sheer from a three-storey gallery base; horizontal "
    "brise-soleil sunshades wrap every floor.")
add("kavanagh", T([(56, "i", 0), (75, "s", 0.8), (90, "s", 0.62), (105, "s", 0.45), (120, "s", 0.3)],
                  c=("tan", "white", "lightgray", "darktan", "transblack")),
    "Art Deco rationalist concrete tower: the full plot rises to 56 m, then a cascade of setbacks steps the mass "
    "back toward the prow to a slim top at 120 m.")
add("flatiron", T([(80, "i", 0), (88, "s", 0.92)], c=("tan", "white", "darkgray", "darktan", "transblack"), b=20),
    "Triangular Beaux-Arts limestone and terracotta block on a wedge lot, 22 storeys rising sheer to a heavy cornice, "
    "the narrow prow at the north end; a small penthouse on top.")
add("gherkin", T([(25, "s", 0.95), (70, "s", 1.0), (110, "s", 0.96), (140, "s", 0.82), (165, "s", 0.62)],
                 r=("dome", 15, 0.7), c=("mediumblue", "darkblue", "transblack", "lightgray", "transclear")),
    "Bullet-shaped circular tower with a diagrid skin: widest at about the 16th floor, tapering to a glazed dome "
    "at 180 m; dark spiralling bands of glass between pale panels.")
add("transamerica", T([(212, "s", 1.0)], tp=0.6, r=("spire", 48, 0.35), c=("white", "white", "white", "lightgray", "transblack")),
    "Tall white tapering pyramid, 48 storeys, rising from a 53 m square base to a narrow spire at 260 m, with two "
    "wing shafts for the lifts and stairs.")
add("marina-bay-sands", T([(60, "i", 0), (193, "s", 0.85)], c=("lightgray", "white", "lightgray", "darkgray", "transclear")),
    "Three 55-storey hotel towers of paired leaning slabs carrying the 340 m SkyPark deck across the top at "
    "193 m.")

# --- monuments ------------------------------------------------------------------------------------------------
add("giza", T([(10, "s", 1.0)], r=("pyramid", 129, 0.97), c=("tan", "tan", "tan", "darktan", "transblack")),
    "Square limestone pyramid, base about 230 m, faces sloping at 51.8 degrees to a truncated apex at 139 m "
    "where the capstone is missing.")
add("arc", T([(40, "i", 0), (50, "s", 0.96)], c=("tan", "white", "tan", "darktan", "transblack"), b=10),
    "Neoclassical triumphal arch, 50 m high, 45 m wide and 22 m deep: the great arch pierces the long faces, smaller "
    "arches cross it, and a heavy attic sits above 40 m.")
add("parthenon", T([(1.6, "i", 0), (13.7, "i", 2), (17, "i", 2)], r=("hip", 3.5, 1.0), c=("white", "white", "lightgray", "lightgray", "transblack")),
    "Doric marble temple on a three-step stylobate, 8 by 17 columns 10.4 m tall around the cella, a 3.3 m entablature "
    "and a low gable roof along the long axis.")
add("big-ben", T([(55, "s", 0.95), (64, "s", 1.0), (73, "s", 0.92)], r=("spire", 23, 0.8),
                 c=("tan", "pearlgold", "darkgray", "tan", "transblack")),
    "Gothic Revival clock tower: brick-and-stone shaft to 55 m, the projecting clock stage with dials 7 m across, "
    "the belfry, then a cast-iron spire with a lantern to 96 m.")
add("pisa", T([(48, "s", 1.0), (56, "s", 0.7)], c=("white", "white", "white", "white", "transblack"), b=7),
    "Cylindrical white marble bell tower of eight storeys with stacked arcaded galleries, leaning about four "
    "degrees, with a narrower belfry at the top, 56 m.")
add("brandenburg", T([(20, "i", 0), (26, "i", 1)], c=("tan", "white", "tan", "tan", "transblack")),
    "Neoclassical sandstone gateway of twelve Doric columns forming five passages, carrying an entablature and attic "
    "with the Quadriga on top.")
add("taj-mahal", T([(7, "i", 0), (35, "s", 0.6)], r=("dome", 33, 0.6),
                   tw=[(0.05, 0.05, 2.5, 42, "dome"), (0.95, 0.05, 2.5, 42, "dome"), (0.05, 0.95, 2.5, 42, "dome"), (0.95, 0.95, 2.5, 42, "dome")],
                   c=("white", "white", "white", "white", "transblack")),
    "White marble mausoleum on a square plinth with four minarets at its corners; the chamfered cube with great "
    "iwans carries an onion dome on a drum to 68 m, ringed by four small chhatris.")
add("lotus-temple", T([(8, "i", 0), (12, "s", 0.8), (22, "s", 0.55)], r=("cone", 11.6, 0.8), c=("white", "white", "white", "lightgray", "transclear")),
    "Bahai house of worship: 27 free-standing white marble petals in three rings of nine on a nine-sided terrace, "
    "closing to a bud at 34 m.")
add("eiffel", T([(57, "s", 1.0), (115, "s", 0.42), (276, "s", 0.12)], r=("spire", 54, 0.5), tp=0.5,
                c=("reddishbrown", "darktan", "reddishbrown", "darkgray", "transblack")),
    "Wrought-iron lattice tower: four legs rise from a 125 m square and lean inward to the first platform at 57 m, "
    "merge into a tapering pylon past the second (115 m) to the third (276 m), then antennas to 330 m.")
add("brasilia-cathedral", T([(10, "s", 1.0), (22, "s", 0.45)], r=("cone", 11, 1.0), c=("white", "white", "transclear", "white", "transclear")),
    "Niemeyer's hyperboloid of sixteen curved concrete columns, spread 60 m at the ground, pinched near two-thirds "
    "height and flaring again to their tips at 33 m, glazed between.")

# --- churches -------------------------------------------------------------------------------------------------
add("notre-dame", T([(33, "i", 0)], r=("hip", 10, 0.9),
                    tw=[(0.12, 0.12, 7, 69, "flat"), (0.04, 0.26, 7, 69, "flat"), (0.5, 0.45, 3, 96, "spire")],
                    c=("tan", "white", "darkgray", "darktan", "transblack")),
    "French Gothic cathedral: a 128 m nave and choir with walls of about 33 m and a lead roof ridge at 43 m, two "
    "square west towers to 69 m, flying buttresses round the apse and a spire at the crossing to 96 m.")
add("sagrada", T([(45, "i", 0)], r=("hip", 15, 0.7),
                 tw=[(0.6, 0.5, 5, 185, "spire"), (0.75, 0.42, 4, 138, "spire"), (0.12, 0.3, 3, 100, "spire"),
                     (0.9, 0.62, 3, 110, "spire"), (0.3, 0.12, 3, 105, "spire")],
                 c=("tan", "white", "darktan", "darktan", "transblack")),
    "Gaudi's basilica: nave vaults 45 m high; a forest of towers rises above it, the Tower of Jesus Christ at the "
    "crossing to 172 m plus its cross, Mary over the apse, four Evangelists and twelve apostle spires on the three facades.")
add("st-peters", T([(45, "i", 0), (50, "i", 8), (88, "s", 0.3)], r=("dome", 48.5, 0.9),
                   c=("tan", "white", "lightgray", "tan", "transblack")),
    "Renaissance basilica: a 45 m body with the 115 m wide facade, a vaulted nave roof to 50 m, and Michelangelo's "
    "dome on its drum over the crossing, lantern and cross to 136.5 m.")
add("hagia-sophia", T([(20, "i", 0), (40, "s", 0.55)], r=("dome", 32, 0.55),
                      tw=[(0.1, 0.1, 2, 60, "cone"), (0.9, 0.1, 2, 60, "cone"), (0.1, 0.9, 2, 60, "cone"), (0.85, 0.85, 2, 60, "cone")],
                      c=("reddishbrown", "white", "lightgray", "tan", "transblack")),
    "Byzantine basilica: a vast central dome 31 m across rising to about 55 m on pendentives over half-domes and "
    "buttressed aisles, with four slender Ottoman minarets at the corners.")
add("cologne", T([(43, "i", 0)], r=("hip", 18, 0.8), tw=[(0.12, 0.38, 9, 157.4, "spire"), (0.12, 0.62, 9, 157.4, "spire")],
                 c=("darkgray", "lightgray", "darkgray", "darkgray", "transblack")),
    "High Gothic cathedral of dark sandstone: a 144 m nave with walls 43 m high and a roof ridge at 61 m, transepts "
    "86 m across, and twin openwork spires on the west front to 157 m.")
add("kings-chapel", T([(9, "i", 0), (24, "s", 0.85)], r=("hip", 5, 1.0),
                      tw=[(0.04, 0.15, 3, 46, "spire"), (0.04, 0.85, 3, 46, "spire"), (0.96, 0.15, 3, 46, "spire"), (0.96, 0.85, 3, 46, "spire")],
                      c=("tan", "white", "darkgray", "tan", "transblack")),
    "Perpendicular Gothic chapel, 88 m long and narrow, with side chapels between the buttresses, main walls of "
    "24 m under a low lead roof and four octagonal corner turrets with pinnacles to 46 m.")
add("hassan-ii", T([(40, "i", 0)], r=("hip", 20, 0.6), tw=[(0.05, 0.08, 13, 210, "flat")], ct=0,
                   c=("tan", "white", "darkgreen", "tan", "transblack")),
    "Great mosque on the Casablanca shore: a 200 x 100 m prayer hall under green-tiled roofs, a colonnaded courtyard, "
    "and a 210 m square minaret with a lantern at one corner.")
add("st-basils", T([(12, "i", 0), (30, "s", 0.55)], r=("cone", 37, 0.3),
                   tw=[(0.5, 0.15, 3, 45, "dome"), (0.5, 0.82, 3, 45, "dome"), (0.18, 0.5, 3, 45, "dome"), (0.8, 0.5, 3, 45, "dome")],
                   c=("red", "white", "green", "darkred", "transblack")),
    "Nine chapels on one platform: the central chapel with a tall tented roof and small onion cupola to 67 m, four "
    "large octagonal chapels on the axes with colourful onion domes, and four smaller chapels on the diagonals.")

# --- museums, civic, stations ---------------------------------------------------------------------------------
add("guggenheim-bilbao", T([(15, "i", 0), (32, "s", 0.7)], r=("dome", 18, 0.5), c=("lightgray", "white", "lightgray", "tan", "transclear")),
    "Gehry's titanium-clad museum of curving, stacked volumes around a glass atrium, on the Nervion river, rising to "
    "about 50 m.", h=50.0, why="OSM 10.5 m is a low wing; the galleries and atrium reach about 50 m")
add("guggenheim-ny", T([(28, "s", 1.0), (41.6, "s", 0.45)], c=("white", "white", "lightgray", "lightgray", "transclear"), b=3),
    "Wright's white spiral rotunda, an inverted ziggurat 28 m tall widening upward, with the small monitor rotunda "
    "beside it and the 1992 limestone annex slab rising behind to 42 m.")
add("pompidou", T([(42, "i", 0)], c=("white", "blue", "white", "lightgray", "transclear"), b=7),
    "High-tech box 166 m long and 60 m deep: six column-free floors inside an exposed white steel frame with colour-coded "
    "blue, green and red service pipes and an escalator tube on the piazza side.")
add("sydney-opera", T([(18, "i", 0)], r=("cone", 47, 0.55), tw=[(0.35, 0.3, 14, 65, "cone"), (0.65, 0.3, 12, 57, "cone")],
                      c=("tan", "white", "white", "tan", "transblack")),
    "Expressionist opera house on a pink granite podium at the harbour point: two halls side by side, each crowned "
    "by interlocking white tiled shells rising toward the water, the highest at 65 m.")
add("fallingwater", T([(4, "i", 0), (8, "s", 0.82), (11, "s", 0.55)], tw=[(0.55, 0.45, 2, 14, "flat")],
                      c=("tan", "darkred", "tan", "darktan", "transblack")),
    "Frank Lloyd Wright house over a waterfall: three cantilevered beige concrete trays stacked over the falls with "
    "sandstone walls and a stone chimney mass rising through them to 14 m.")
add("villa-savoye", T([(3.5, "s", 0.95), (7, "s", 1.0), (10.5, "s", 0.4)], c=("white", "white", "white", "darkgreen", "transblack")),
    "Le Corbusier's white box on pilotis: the main floor floats over a recessed curved ground floor, a ribbon window "
    "runs all round and a curved solarium screen stands on the roof garden.")
add("robie", T([(5, "i", 0), (8, "s", 0.7)], r=("hip", 2, 1.0), c=("reddishbrown", "tan", "darktan", "reddishbrown", "transblack"), b=0),
    "Prairie School house: long, low Roman-brick bands under sweeping cantilevered hipped roofs, a raised main storey "
    "and a small upper storey crossing it.", h=10.0, why="no OSM height; about 10 m to the upper roof")
add("colosseum", T([(48, "i", 0)], ct=50, c=("tan", "white", "tan", "darktan", "transblack"), b=12),
    "Elliptical travertine amphitheatre, 189 x 156 m, four storeys of stacked arcades to 48 m around a 87 x 55 m arena; "
    "part of the outer ring has fallen.", h=48.0, why="no OSM height; outer wall 48 m")
add("birds-nest", T([(40, "i", 0), (68.5, "s", 0.92)], ct=100, c=("lightgray", "darkgray", "lightgray", "red", "transblack")),
    "Saddle-shaped steel lattice ring, 333 x 296 m, wrapped around a 70,000-seat bowl, 68.5 m at the high points of "
    "the long sides, open over the field.")
add("harvard-stadium", T([(16, "i", 0)], c=("lightgray", "white", "lightgray", "lightgray", "transblack")),
    "Horseshoe-shaped reinforced-concrete stadium with classical arcades round the outside and a colonnade along the "
    "top, open at the north end.", h=16.0, why="no OSM height; colonnade top about 16 m")
add("us-capitol", T([(23, "i", 0), (30, "s", 0.4), (54, "s", 0.14)], r=("dome", 26, 1.0), tw=[(0.5, 0.5, 2, 87.6, "spire")],
                    c=("white", "white", "white", "lightgray", "transblack")),
    "Neoclassical capitol, 229 m long: wings and a central block to the balustrade at 23 m, and a cast-iron dome on a "
    "colonnaded drum rising to the lantern and the Statue of Freedom at 87.6 m.")
add("westminster", T([(25, "i", 0)], r=("hip", 6, 0.9),
                     tw=[(0.25, 0.93, 11, 98.5, "flat"), (0.4, 0.04, 6, 96, "spire"), (0.45, 0.45, 5, 91, "spire")],
                     c=("tan", "white", "darkgray", "tan", "transblack")),
    "Gothic Revival parliament on the Thames, 280 m long round many courtyards: Victoria Tower (98.5 m) at the south "
    "end, the Elizabeth clock tower at the north end and the central spire over the lobby.",
    h=98.5, why="OSM 78 m, but the 98.5 m Victoria Tower is inside the outline")
add("reichstag", T([(27, "i", 0)], r=("dome", 23.5, 0.3), tw=[(0.08, 0.04, 6, 40, "flat"), (0.9, 0.04, 6, 40, "flat"),
                                                                (0.08, 0.96, 6, 40, "flat"), (0.9, 0.96, 6, 40, "flat")],
                   ct=0, c=("tan", "white", "transclear", "darktan", "transblack")),
    "Neo-Renaissance parliament: sandstone ranges 27 m to the cornice round two courtyards, four corner towers to 40 m, "
    "and Foster's glass dome 40 m across over the plenary hall.")
add("grand-central", T([(30, "i", 0), (38, "s", 0.55)], r=("hip", 7.8, 0.9), c=("tan", "white", "sandgreen", "tan", "transblack")),
    "Beaux-Arts terminal head house filling the block in granite and limestone: the Main Concourse under a low vaulted "
    "roof rises above 30 m wings, and the 42nd Street facade carries the clock and sculpture to 45.8 m.")
add("st-pancras", T([(18, "i", 0)], r=("hip", 12.5, 0.4), c=("reddishbrown", "white", "mediumblue", "darkgray", "transclear")),
    "Barlow's single-span iron and glass train shed, 73 m wide and 210 m long under a pointed arch 30.5 m high, with "
    "the long flat-roofed 2007 extension to the north.")
add("stata", T([(12, "i", 0), (30, "s", 0.8), (43.1, "s", 0.55)], tw=[(0.3, 0.3, 14, 43.1, "cone"), (0.7, 0.35, 12, 40, "flat")],
               c=("lightgray", "reddishbrown", "lightgray", "darkgray", "transclear")),
    "Gehry's deconstructivist complex: a three-storey base under the Student Street carrying two clusters of tilted "
    "and skewed towers, brick, brushed steel and coloured panels, up to nine storeys (43 m).")
add("radcliffe-camera", T([(17.5, "i", 0), (24, "s", 0.7)], r=("dome", 16, 0.95), c=("tan", "white", "darkgray", "tan", "transblack")),
    "Palladian circular library: a rusticated sixteen-sided base, a drum ringed by paired Corinthian columns, and a "
    "lead dome with a lantern reaching about 40 m.", h=40.0, why="OSM 17.5 m is the drum; the dome reaches about 40 m")
add("memorial-hall", T([(20, "i", 0)], r=("hip", 12, 1.0), tw=[(0.45, 0.45, 7, 59.4, "spire")],
                       c=("reddishbrown", "tan", "darkgray", "reddishbrown", "transblack")),
    "High Victorian Gothic hall of polychrome brick: walls about 20 m with steep slate roofs to 32 m along the hall, "
    "and a tower over the transept with a steep pyramidal roof to 59.4 m.")
add("widener", T([(24, "i", 0)], ct=15, c=("reddishbrown", "white", "darkgray", "reddishbrown", "transblack")),
    "Beaux-Arts library of red brick and limestone round two light courts, with a monumental Corinthian colonnade on "
    "the broad steps facing Harvard Yard, flat-roofed at about 24 m.",
    h=24.0, why="no OSM height; about 24 m to the parapet")
add("sather", T([(55, "s", 1.0), (71, "s", 0.95)], r=("pyramid", 22.6, 1.0), c=("white", "lightgray", "darkgray", "white", "transblack")),
    "Granite campanile, 10.5 m square: a plain shaft to the clock stage at 55 m, a belfry with open arches on all four "
    "sides, a corniced top and a steep pyramidal spire with a lantern to 93.6 m.")
add("nassau-hall", T([(14, "i", 0)], r=("hip", 6, 1.0), tw=[(0.4, 0.45, 2.5, 30, "dome")], c=("tan", "white", "darkgray", "tan", "transblack")),
    "Georgian stone hall of three storeys under a hipped roof, with a central pediment and a white cupola rising "
    "to about 30 m.", h=30.0, why="no OSM height; cupola top about 30 m")
add("patneff", T([(18, "i", 0)], r=("hip", 6, 1.0), tw=[(0.5, 0.5, 5, 40, "dome")], c=("reddishbrown", "white", "darkgray", "white", "transblack")),
    "Georgian Revival administration building of red brick with white trim, crowned by a tall white domed cupola "
    "that is lit at night.", h=40.0, why="no OSM height; cupola top about 40 m")
add("cathedral-of-learning", T([(20, "i", 0), (120, "s", 0.48), (145, "s", 0.42), (163, "s", 0.36)],
                               c=("tan", "white", "tan", "tan", "transblack")),
    "Late Gothic Revival skyscraper of Indiana limestone: a tower about 60 x 30 m over four-storey wings that fill the "
    "outline, stepping in at 120 m and 145 m to a crenellated crown at 163 m.")
add("lowell-house", T([(18, "i", 0)], r=("hip", 6, 1.0), tw=[(0.45, 0.6, 4, 48, "dome")],
                      c=("reddishbrown", "white", "darkgray", "reddishbrown", "transblack")),
    "Georgian Revival residential house of red brick round two courtyards, with a blue-domed bell tower rising over "
    "the main court.", h=48.0, why="no OSM height; bell tower about 48 m")

# --- extra buildings from the 20261101-buildings-rest OSM snapshot (used only if present in --extra-buildings)
add("aqua-chicago", T([(261.8, "i", 0)], c=("white", "white", "lightgray", "darkgray", "transclear"), b=3),
    "Jeanne Gang's 82-storey residential tower: a sheer glass slab whose undulating white concrete balconies make "
    "the facade ripple like water, 262 m.")


# --- BrickSpec v2 rewrites (workstream V, visual review): replace the v1 specs judged so-so/bad on renders ----------
# teacher_v2.json holds the full v2 spec per key (masses, bridges, lean, openings, shell/ogive roofs); DROPPED are
# buildings still visually bad after 4 tries (left out of the dataset; see ../DATASET.md).
import json as _json, os as _os
V2 = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "teacher_v2.json")))
S.update(V2)
DROPPED = {"sydney-opera": "shell roofs still read as a white heap at 600 pieces (v1 and v2)"}
for _k in DROPPED:
    S.pop(_k, None)
