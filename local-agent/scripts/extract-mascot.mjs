import fs from 'fs'
import { execFileSync } from 'child_process'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const root = path.join(__dirname, '..')
const asar = 'E:/xz/lingxi-desktop/resources/app.asar'
const out = path.join(root, 'src/assets/home-mascot.png')

execFileSync('npx', ['--yes', 'asar', 'extract-file', asar, 'resources/loading-mascot.png', out], {
  stdio: 'inherit',
  shell: true,
})

const buf = fs.readFileSync(out)
const w = buf.readUInt32BE(16)
const h = buf.readUInt32BE(20)
console.log(`Extracted ${out}: ${buf.length} bytes, ${w}x${h}`)

fs.copyFileSync(out, path.join(root, 'public/home-mascot.png'))
