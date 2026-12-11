// Lets WebPPL programs read the CSVs written by analysis/preprocess.py:
//   csvio.readCSV('path') -> array of row objects; numeric fields become numbers,
//   blank fields become null, everything else stays a string.
// (The CSVs have no quoted fields containing commas.)
var fs = require('fs');

module.exports = {
  // environment variable as a string (dflt if unset); lets runs set options such as TOL
  env: function (name, dflt) { return process.env[name] === undefined ? dflt : process.env[name]; },
  readCSV: function (path) {
    var lines = fs.readFileSync(path, 'utf8').trim().split(/\r?\n/);
    var header = lines[0].split(',');
    return lines.slice(1).map(function (line) {
      var cells = line.split(',');
      var row = {};
      header.forEach(function (h, i) {
        var v = cells[i];
        row[h] = v === '' ? null : (isNaN(Number(v)) ? v : Number(v));
      });
      return row;
    });
  }
};
