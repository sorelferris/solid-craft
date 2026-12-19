import assert from 'node:assert/strict'
import fs from 'node:fs'
import { inflateSync } from 'node:zlib'
import { rig, pose, moves, sample } from './motion.js'
const root = '../compare/models/'
const spec = JSON.parse(fs.readFileSync(root + 'spec.json'))
const fixtures = {
  rp1: [24, 60.672, 20.249],
  g1: [29, 30, 13.831],
  g1plus: [31, 30, 13.831],
  t2: [31, 58.925, 10.7],
  sprite: [31, 30, 11],
  lite: [34, 0, 0],
}
function near(x, y, eps = 0.001) {
  assert.ok(Math.abs(x - y) < eps, x + ' vs ' + y)
}
for (const [id, [dof, hip, shoulder]] of Object.entries(fixtures)) {
  const data = spec[id],
    r = rig(id, data),
    js = Object.values(r.joints)
  assert.equal(js.length, dof)
  near(r.gaps.hip, hip)
  near(r.gaps.shoulder, shoulder)
  let buf = inflateSync(fs.readFileSync(root + id + '.bin'))
  for (const part of data.nodes.flatMap((n) => n.parts)) {
    const n = buf.readUInt32LE(0),
      m = buf.readUInt32LE(4),
      w = buf.readUInt32LE(8)
    assert.ok(n > 0 && m > 0 && m % 3 === 0 && [2, 4].includes(w))
    let idx = 0
    const offset = 36 + 9 * n
    for (let k = 0; k < m; k++) {
      let x = 0
      for (let l = w - 1; l >= 0; l--) x = x * 256 + buf[offset + m * l + k]
      idx += (x >>> 1) ^ -(x & 1)
      assert.ok(idx >= 0 && idx < n)
    }
    assert.ok(offset + w * m <= buf.length)
    buf = buf.subarray(offset + w * m)
  }
  assert.equal(buf.length, 0)
  const fixed = r.axis('Lhp').p,
    ref = r.axis('Lsp').p
  r.set({ wp: 20 })
  assert.equal(r.axis('Lsp').p.x - ref.x > 30, !!r.joints.wp)
  for (const s of ['L', 'R']) {
    r.set()
    const p = r.axis(s + 'ap').p,
      hand = r.axis(s + 'tw').p
    r.set({ [s + 'kn']: 60 })
    assert.ok(r.axis(s + 'ap').p.x < p.x - 140)
    r.set(pose(0, s, 0.8))
    assert.ok(r.axis(s + 'ap').p.x > p.x + 100)
    r.set({ [s + 'sp']: 45, [s + 'el']: 40 })
    assert.ok(r.axis(s + 'tw').p.x > hand.x + 200)
    for (let i = 0; i < moves.length; i++)
      for (const f of [0, 0.2, 0.5, 0.9, 1]) {
        r.set(pose(i, s, f))
        near(r.axis('Lhp').p.distanceTo(fixed), 0)
        for (const j of js) {
          assert(j.deg >= j.lim[0] && j.deg <= j.lim[1])
          near(r.axis(j.key).d.length(), 1)
        }
      }
    for (const arm of [false, true]) {
      const pts = sample(r, s, arm)
      assert.equal(pts.length, 1600)
      assert(pts.every((p) => Number.isFinite(p.length())))
    }
  }
  // Mechanical zero and hanging reference must be independently controllable.
  for (const j of js) {
    r.set({}, true)
    near(j.deg, 0)
    const x = j.lim[1] > 2 ? 1 : -1
    r.set({ [j.key]: x * j.sign }, true)
    near(j.deg, x)
    r.set({ [j.key]: 500 })
    assert(j.clipped)
  }
  console.log(id, dof, 'axes, meshes, frames, limits and sampling passed')
}
