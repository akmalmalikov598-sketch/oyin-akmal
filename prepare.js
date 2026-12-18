// Rebuild the app's required folders from the flat ZIP contents.
const fs = require('node:fs');
const path = require('node:path');
const root = __dirname;
const files = [
  ['src__server__index.js', 'src/server/index.js'],
  ['src__server__game.js', 'src/server/game.js'],
  ['src__server__auth.js', 'src/server/auth.js'],
  ['public__index.html', 'public/index.html'],
  ['public__style.css', 'public/style.css'],
  ['public__js__main.js', 'public/js/main.js']
];
for (const [flat, nested] of files) {
  const source = path.join(root, flat);
  if (!fs.existsSync(source)) throw new Error(`Missing project file: ${flat}`);
  const target = path.join(root, nested);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.copyFileSync(source, target);
}
console.log('UZ ARENA files prepared.');
