const fs = require('node:fs'),
  esbuild = require('esbuild')
const files = ['app.js', 'motion.js', 'scene.js']
const wanted = files.map((f) => fs.readFileSync(f, 'utf8')).join('\n')
const icons = {}
function svg([t, attrs, children]) {
  return (
    '<' +
    t +
    ' ' +
    Object.entries(attrs || {})
      .map(([key, value]) => key + '="' + value + '"')
      .join(' ') +
    '>' +
    (children || []).map(svg).join('') +
    '</' +
    t +
    '>'
  )
}
for (const [name, node] of Object.entries(require('lucide'))) {
  if (Array.isArray(node) && new RegExp('[\'"]' + name + '[\'"]').test(wanted))
    icons[name] = svg(node)
}
esbuild.buildSync({
  entryPoints: ['app.js'],
  target: 'es2022',
  // Escape newlines in bundled GLSL strings to preserve shader whitespace in Git.
  supported: { 'template-literal': false },
  bundle: true,
  minify: true,
  legalComments: 'inline',
  outfile: '../compare/app.js',
  define: { ICONS: JSON.stringify(icons) },
})
let licenses = ''
for (const s of ['three', 'lucide', 'fflate'])
  licenses +=
    s + '\n' + fs.readFileSync('node_modules/' + s + '/LICENSE', 'utf8') + '\n'
fs.writeFileSync('../compare/libraries.txt', licenses)
