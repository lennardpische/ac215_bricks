// A tiny studio program for the tests: a house with a gable roof, a door, windows, a tree and a lamp.
module.exports = {
  key: 'small-house',
  title: 'Small House',
  design(B, Math) {
    B.title('Small House');
    B.base(32, 32, 'green');
    B.path(14, 20, 4, 12, 0, 'tan');
    B.walls(8, 8, 16, 12, 0, 12, 'reddishbrown');
    B.door(15, 19, 0, 'z', { small: true });
    for (const x of [10, 20]) B.window(x, 19, 3, 'z');
    B.gable(8, 8, 16, 12, 12, 'darkgray', { axis: 'x' });
    B.tree(4, 24, 0, { kind: 'round' });
    B.lamp(20, 24, 0);
  },
};
