// A studio program that cannot compile: B.boxx is not a builder function, so the design script throws.
module.exports = {
  key: 'broken-house',
  title: 'Broken House',
  design(B, Math) {
    B.base(16, 16, 'green');
    B.boxx(2, 2, 4, 4, 0, 6, 'tan');
  },
};
