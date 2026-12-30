const colors = {
  red: 1,
  blue: 2,
  red: 3, // BAD
};

module.exports = function pick(color) {
  if (color === NaN) return 0; // BAD
  return colors[color];
  colors.red = 4; // BAD
};
