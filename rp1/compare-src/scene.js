import * as T from 'three'
import { unzlibSync } from 'fflate'
import { V, rad, regionsOf, axes, tag, pose, moves, sample } from './motion.js'
const clamp = T.MathUtils.clamp
const palette = {
  white: 0xd4ddea,
  dark: 0x293447,
  steel: 0x637791,
  blue: 0x215de3,
  bolt: 0x384456,
  alloy: 0xc18a47,
  silver: 0xa8bacd,
  soft: 0xb8c6db,
  glass: 0x1e3555,
  pcb: 0x354d61,
}
const cache = new Map()
function decode(data) {
  const h = new DataView(data.buffer, data.byteOffset),
    n = h.getUint32(0, true),
    cnt = h.getUint32(4, true),
    width = h.getUint32(8, true)
  const pos = new Float32Array(3 * n),
    norm = new Int8Array(3 * n),
    idx = new Uint32Array(cnt)
  for (let i = 0; i < 3; i++) {
    const lo = h.getFloat32(12 + 4 * i, true),
      scale = h.getFloat32(24 + 4 * i, true) / 65535
    for (let j = 0; j < n; j++) {
      pos[3 * j + i] = lo + h.getUint16(36 + 2 * (i * n + j), true) * scale
      norm[3 * j + i] = data[36 + 6 * n + i * n + j]
    }
  }
  let v = 0
  for (let j = 0; j < cnt; j++) {
    let x = 0
    for (let k = width - 1; k >= 0; k--)
      x = (x << 8) | data[36 + 9 * n + k * cnt + j]
    v += (x >>> 1) ^ -(x & 1)
    idx[j] = v
  }
  const g = new T.BufferGeometry()
  g.setAttribute('position', new T.BufferAttribute(pos, 3))
  g.setAttribute('normal', new T.BufferAttribute(norm, 3, true))
  g.setIndex(new T.BufferAttribute(idx, 1))
  g.computeBoundingBox()
  return [g, 36 + 9 * n + width * cnt]
}
export async function geometry(id) {
  if (!cache.has(id))
    cache.set(
      id,
      (async () => {
        const res = await fetch('models/' + id + '.bin')
        if (!res.ok) throw Error('HTTP ' + res.status)
        let data = unzlibSync(new Uint8Array(await res.arrayBuffer())),
          meshes = []
        while (data.length) {
          const [g, len] = decode(data)
          data = data.subarray(len)
          meshes.push(g)
        }
        return meshes
      })().catch((e) => {
        cache.delete(id)
        throw e
      }),
    )
  return cache.get(id)
}
const X = V(1, 0, 0),
  Y = V(0, 1, 0),
  Z = V(0, 0, 1)
// RP1's supplied calf mesh includes the two moving crank/rod groups.
function rods(m, r) {
  const [, i, num] = m.name.match(/^b(4|10)_(\d+)$/),
    left = i === '4',
    j = +num,
    s = left ? 'L' : 'R'
  const pitch = r.joints[s + 'ap'].deg * rad,
    roll = r.joints[s + 'ar'].deg * rad
  const long = (left ? [14, 6, 10, 8] : [13, 4, 7, 9]).includes(j),
    short = (left ? [12, 7, 3, 9] : [12, 6, 10, 8]).includes(j)
  if (!long && !short) return
  const y = 15 * (left ? 1 : -1) * (long ? -1 : 1),
    p0 = r.joints[s + 'ap'].link.position,
    C = V(-37.39, 0, long ? 209.663 : 138.663).add(p0)
  const B = V(-27.5, y, 18.4)
    .applyAxisAngle(X, roll)
    .add(V(0, 0, -19))
    .applyAxisAngle(Y, pitch)
    .add(p0)
  const diff = C.clone().sub(B),
    A = 52 * diff.y,
    D = -52 * diff.z,
    F = diff.lengthSq() + 676 - (long ? 210.636 : 139.941) ** 2
  const arg = -F / Math.hypot(A, D),
    th =
      Math.atan2(D, A) +
      (y < 0 ? -1 : 1) * Math.acos(clamp(arg, -1, 1)) -
      (y < 0 ? -Math.PI : 0)
  const start = C.clone().add(V(0, Math.sign(y) * 26, 0)),
    end = p0.clone().add(V(-27.5, y, -0.6))
  const now = V(0, Math.sign(y) * 26, 0)
    .applyAxisAngle(X, -th)
    .add(C)
  if (j === 12 || j === (left ? 14 : 13)) {
    m.quaternion.setFromUnitVectors(
      end.clone().sub(start).normalize(),
      B.clone().sub(now).normalize(),
    )
    m.position.copy(now).sub(start.applyQuaternion(m.quaternion))
  } else if (j === 8 || j === 9) m.position.copy(B).sub(end)
  else {
    m.quaternion.setFromAxisAngle(X, -th)
    m.position.copy(C).sub(C.clone().applyQuaternion(m.quaternion))
  }
}
function shadow() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 128
  const ctx = canvas.getContext('2d'),
    g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64)
  g.addColorStop(0, 'rgba(28,52,89,.32)')
  g.addColorStop(0.46, 'rgba(28,52,89,.12)')
  g.addColorStop(1, 'rgba(28,52,89,0)')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, 128, 128)
  return new T.Mesh(
    new T.PlaneGeometry(),
    new T.MeshBasicMaterial({
      map: new T.CanvasTexture(canvas),
      transparent: true,
      depthWrite: false,
      side: T.DoubleSide,
    }),
  )
}
function groupFor(k) {
  return regionsOf[k?.replace(/^[LR]/, '')]
}
const activeKey = (k, g, s) =>
  groupFor(k) === g && (!/^[LR]/.test(k) || k[0] === s)
const mid = (pts) =>
  pts.reduce((a, p) => a.add(p), V()).divideScalar(pts.length || 1)
const circle = (p, r, c) =>
  '<circle cx="' +
  p.x +
  '" cy="' +
  p.y +
  '" r="' +
  r +
  '" fill="' +
  c +
  '" stroke="white" stroke-width="1.6"/>'
const line = (p, q, c, w = 2, dash = '') =>
  '<line x1="' +
  p.x +
  '" x2="' +
  q.x +
  '" y1="' +
  p.y +
  '" y2="' +
  q.y +
  '" stroke="' +
  c +
  '" stroke-width="' +
  w +
  '" stroke-dasharray="' +
  dash +
  '" stroke-linecap="round"/>'
export const colors = ['#1966ed', '#e06721', '#099578']
export function fresh() {
  return { yaw: 58, tilt: 9, zoom: 1, x: 0, y: 0 }
}
const foot = (r, s) => r.axis(s + 'ap').p
function shift(r, move) {
  if (move !== 3) return V()
  const f = mid([foot(r, 'L'), foot(r, 'R')])
  return r.footRef.clone().sub(f)
}
function mark(r, g, s) {
  const axis = (k) => r.axis(tag(k, s))
  if (g === 'hip' || g === 'knee') return foot(r, s)
  if (g === 'ankle') {
    const a = axis('ar')
    return V(0.1, 0, -0.03)
      .multiplyScalar(r.height)
      .applyQuaternion(
        r.joints[s + 'ar'].link.getWorldQuaternion(new T.Quaternion()),
      )
      .add(a.p)
  }
  if (g === 'waist') return axis('sp').p
  if (g === 'head') {
    const j = r.joints.np || r.joints.ny
    if (!j) return null
    return V(0.084, 0, 0.038)
      .multiplyScalar(r.height)
      .applyQuaternion(j.link.getWorldQuaternion(new T.Quaternion()))
      .add(axis(j.key).p)
  }
  if (g === 'wrist') {
    const last = r.joints[s + 'ws'] || r.joints[s + 'tw'],
      first = axis('tw')
    return r.probe.clone().applyMatrix4(last.link.matrixWorld)
  }
  return axis('tw').p
}
function orbit(node, change, pick) {
  let points = new Map(),
    travel = 0,
    start
  const span = () => {
    const [a, b] = points.values()
    return b ? Math.hypot(a.x - b.x, a.y - b.y) : 0
  }
  node.oncontextmenu = (e) => e.preventDefault()
  node.onpointerdown = (e) => {
    node.setPointerCapture(e.pointerId)
    points.set(e.pointerId, e)
    travel = points.size > 1 ? 10 : 0
    start = e
  }
  node.onpointermove = (e) => {
    const prev = points.get(e.pointerId)
    if (!prev) return
    const x = e.x - prev.x,
      y = e.y - prev.y,
      before = span()
    travel += Math.hypot(x, y)
    points.set(e.pointerId, e)
    if (points.size === 2 && before > 0)
      change({ zoom: span() / before, x: x / 2, y: y / 2 })
    else if (e.buttons !== 1 || e.shiftKey) change({ x, y })
    else change({ yaw: -x * 0.36, tilt: y * 0.31 })
  }
  node.onlostpointercapture = node.onpointercancel = (e) =>
    points.delete(e.pointerId)
  node.onpointerup = (e) => {
    points.delete(e.pointerId)
    if (travel < 5 && start?.button === 0) pick(e)
  }
  node.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault()
      change({ zoom: Math.exp(-e.deltaY * 0.0013) })
    },
    { passive: false },
  )
}
export class Pane {
  constructor(el, color, change, choose) {
    this.el = el
    this.color = color
    this.view = fresh()
    const sc = (this.scene = new T.Scene()),
      cam = (this.cam = new T.OrthographicCamera(-1, 1, 1, -1, 1, 18000))
    cam.up.copy(Z)
    this.svg = el.querySelector('svg.overlay')
    this.clip = new T.Plane()
    const canvas = el.querySelector('canvas')
    if (canvas.getContext('webgl2', { antialias: true, alpha: true })) {
      this.renderer = new T.WebGLRenderer({
        canvas,
        alpha: true,
        antialias: true,
      })
      this.renderer.localClippingEnabled = true
    }
    sc.add(new T.HemisphereLight(0xf5f8ff, 0xb2c4da, 1.3))
    for (const [c, i, pos] of [
      [0xfff9f1, 2.06, [3, -3, 7]],
      [0xe7f3ff, 1.2, [-4, 4, 2]],
      [0xeef4ff, 0.4, [2, 4, -1]],
    ]) {
      let l = new T.DirectionalLight(c, i)
      l.position.set(...pos)
      sc.add(l)
    }
    const grid = (this.grid = new T.GridHelper(5200, 52, 0x97acc8, 0xb0c2da))
    grid.rotation.x = Math.PI / 2
    grid.material.transparent = true
    grid.material.opacity = 0.235
    grid.material.depthWrite = false
    this.shades = [shadow(), shadow()]
    sc.add(grid, ...this.shades)
    orbit(
      el,
      (d) => change(this, d),
      (e) => {
        if (!this.r) return
        const ray = new T.Raycaster(),
          b = el.getBoundingClientRect()
        ray.setFromCamera(
          {
            x: ((e.x - b.left) * 2) / b.width - 1,
            y: 1 - ((e.y - b.top) * 2) / b.height,
          },
          cam,
        )
        const hit = ray
          .intersectObjects(this.meshes, false)
          .find(
            (h) =>
              h.object.visible &&
              !h.object.material.transparent &&
              (!this.cut || this.clip.distanceToPoint(h.point) >= 0),
          )
        if (hit) choose(hit.object.userData.key)
      },
    )
  }
  install(r, spec, geometry) {
    if (this.r) {
      this.scene.remove(this.r.model)
      for (const m of this.meshes) m.material.dispose()
    }
    this.r = r
    this.meshes = []
    this.traceKey = null
    this.samples = null
    let i = 0
    for (const n of spec.nodes) {
      const parent = r.links[n.name]
      let key = parent.userData.key
      if (!key) {
        if (/head/.test(n.name)) key = 'ny'
        else if (/hand|foot/.test(n.name))
          key =
            (n.name.startsWith('left') ? 'L' : 'R') +
            (/hand/.test(n.name) ? 'tw' : 'ar')
        else key = 'wy'
      }
      for (const part of n.parts) {
        const dark =
          /ankle_roll|hip_pitch|shoulder_pitch|rubber|head_yaw|neck_yaw/.test(
            n.name,
          )
        let c = palette[part.c] || palette.white
        if (part.c === 'white' && r.id !== 'rp1' && dark)
          c = r.id === 't2' ? 0x43516a : 0x495972
        const mat = new T.MeshPhongMaterial({
          color: c,
          specular: 0x323945,
          shininess: 43,
          side: T.DoubleSide,
        })
        const m = new T.Mesh(geometry[i++], mat)
        m.name = part.key || n.name
        let partKey = key
        if (/^b14_(1|4|9)$/.test(m.name)) partKey = 'ny'
        if (/^b(4_(1|2|6|7|12|14)|10_(1|2|4|6|12|13))$/.test(m.name))
          partKey = (m.name.startsWith('b4_') ? 'L' : 'R') + 'ap'
        m.userData = { key: partKey, c }
        if (part.p) m.position.fromArray(part.p)
        if (part.r) m.rotation.set(...part.r, 'ZYX')
        this.meshes.push(m)
        parent.add(m)
      }
    }
    if (i !== geometry.length) throw Error('模型数据不一致')
    this.scene.add(r.model)
    r.set()
    const bounds = new T.Box3().setFromObject(r.model, true)
    r.height = bounds.max.z - bounds.min.z
    r.floor = bounds.min.z
    r.footRef = mid([foot(r, 'L'), foot(r, 'R')])
    this.grid.position.z = r.floor - 1
    this.trace = []
    this.moving = this.meshes.filter((m) => /^b(4|10)_/.test(m.name))
  }
  prepare(c) {
    const { mode, area, side, move } = c,
      r = this.r
    const sig = [mode, area, side, move].join('/')
    if (sig === this.traceKey) return
    this.traceKey = sig
    this.trace = []
    this.setOverlap(null)
    if (this.cloud) {
      this.scene.remove(this.cloud)
      this.cloud.geometry.dispose()
      this.cloud.material.dispose()
      this.cloud = null
      this.samples = null
    }
    r.set()
    if (mode === 'space') {
      const arm = area === 'shoulder'
      const pts = sample(r, side, arm)
      this.samples = pts
      this.cloud = new T.Points(
        new T.BufferGeometry().setFromPoints(pts),
        new T.PointsMaterial({
          color: this.color,
          transparent: true,
          opacity: 0.68,
          size: 3,
          sizeAttenuation: false,
          depthWrite: false,
        }),
      )
      this.scene.add(this.cloud)
      this.spans = new T.Box3().setFromPoints(pts).getSize(V())
    } else if (mode === 'move') {
      if (area === 'wrist') {
        const w = r.axis(side + 'tw').p
        const delta = w
          .clone()
          .sub(r.axis(side + 'el').p)
          .normalize()
          .multiplyScalar(0.11 * r.height)
        const across = V(0, side === 'L' ? 1 : -1, 0).multiplyScalar(
          0.036 * r.height,
        )
        r.probe = (
          r.joints[side + 'ws'] || r.joints[side + 'tw']
        ).link.worldToLocal(w.add(delta).add(across))
      }
      for (let step = 0; step <= 48; step++) {
        r.set(pose(move, side, step / 48))
        const p = move === 3 ? r.axis(side + 'hp').p : mark(r, area, side)
        if (p) this.trace.push(p.add(shift(r, move)))
      }
      r.set()
    }
  }
  setOverlap(points) {
    if (points === this.voxels) return
    this.voxels = points
    if (this.overlap) {
      this.scene.remove(this.overlap)
      this.overlap.geometry.dispose()
      this.overlap.material.dispose()
      this.overlap = null
    }
    if (points) {
      const group = (this.overlap = new T.Points(
        new T.BufferGeometry().setFromPoints(points),
        new T.PointsMaterial({
          color: 0xe46e18,
          transparent: true,
          opacity: 0.9,
          size: 5,
          sizeAttenuation: false,
          depthTest: false,
          depthWrite: false,
        }),
      ))
      group.renderOrder = 10
      this.scene.add(group)
    }
  }
  ready() {
    if (!this.pending) return true
    const gl = this.renderer.getContext()
    if (gl.clientWaitSync(this.pending, 0, 0) === gl.TIMEOUT_EXPIRED)
      return false
    gl.deleteSync(this.pending)
    this.pending = null
    return true
  }
  draw(c, maxH) {
    const r = this.r
    if (!r) return
    const { mode, area, side, move } = c
    this.prepare(c)
    const joint = mode === 'joint',
      space = mode === 'space'
    r.set(c.values, c.zero)
    for (const m of this.moving) rods(m, r)
    const lift = shift(r, mode === 'move' ? move : -1)
    const w = this.el.clientWidth,
      h = this.el.clientHeight
    if (!w || !h) return
    if (w !== this.w || h !== this.h) {
      this.w = w
      this.h = h
      this.renderer?.setPixelRatio(Math.min(1.75, devicePixelRatio))
      this.renderer?.setSize(w, h, false)
    }
    const cam = this.cam,
      v = this.view
    const az = v.yaw * rad,
      alt = v.tilt * rad
    const dir = V(
      Math.cos(az) * Math.cos(alt),
      Math.sin(az) * Math.cos(alt),
      Math.sin(alt),
    )
    const right = V().crossVectors(Z, dir).normalize(),
      up = V().crossVectors(dir, right)
    const sz = c.actual ? maxH : r.height
    let visibleH = sz * 1.15
    let center = V(0, 0, r.floor + sz * 0.5)
    let keys = Object.keys(axes[area])
      .map((k) => tag(k, side))
      .filter((k) => r.joints[k])
    const points = keys.map((k) => r.axis(k).p)
    const anchor = keys.length
      ? mid(points)
      : V(0, 0, r.floor + r.height * 0.91)
    if (joint && c.focus) {
      visibleH =
        sz *
        {
          hip: 0.43,
          waist: 0.48,
          knee: 0.4,
          ankle: 0.32,
          head: 0.4,
          shoulder: 0.42,
          wrist: 0.36,
          elbow: 0.36,
        }[area]
      center.copy(anchor)
    }
    if (space) {
      const b = new T.Box3().setFromObject(this.cloud)
      center = b.getCenter(V()).lerp(center, 0.5)
      visibleH = sz * 1.35
    }
    if (mode === 'move' && move === 6) {
      center.z += sz * 0.09
      visibleH *= 1.2
    }
    const widthScale = space
      ? area === 'shoulder'
        ? 0.78
        : 1.18
      : joint && c.focus
        ? 0.43
        : c.zero
          ? 1.14
          : mode === 'move' && move === 1
            ? 0.96
            : mode === 'move' && [5, 6, 10].includes(move)
              ? 0.84
              : 0.71
    const zoom = Math.min(h / visibleH, w / (widthScale * sz)) * v.zoom
    center
      .addScaledVector(right, (-v.x * w) / zoom)
      .addScaledVector(up, (v.y * h) / zoom)
      .sub(lift)
    cam.left = -w / (2 * zoom)
    cam.right = -cam.left
    cam.top = h / (2 * zoom)
    cam.bottom = -cam.top
    cam.position.copy(center).addScaledVector(dir, 6500)
    cam.lookAt(center)
    cam.updateProjectionMatrix()
    cam.updateMatrixWorld()
    this.grid.visible = !joint && !space && !c.zero
    this.grid.position.copy(V(0, 0, r.floor - 1).sub(lift))
    this.shades.forEach((m, i) => {
      const p = foot(r, i ? 'R' : 'L'),
        f = clamp(1 - (p.z + lift.z - r.footRef.z) / 180, 0.04, 1)
      m.visible = this.grid.visible
      m.position.set(p.x + 35, p.y, r.floor - lift.z)
      m.scale.set(r.height * 0.32, r.height * 0.19, 1)
      m.material.opacity = f
    })
    this.cut = c.cut
    this.clip.normal.copy(dir).negate()
    this.clip.constant = anchor.dot(dir) + c.depth * r.height * 0.0025
    const tint = new T.Color(this.color)
    for (const m of this.meshes) {
      const a = m.userData,
        active = activeKey(a.key, area, side)
      const arm = ['shoulder', 'elbow', 'wrist'].includes(groupFor(a.key))
      const fadeArm =
        joint && c.focus && ['hip', 'knee', 'waist'].includes(area) && arm
      const mat = m.material,
        fade = (c.ghost && keys.length > 0 && !active) || fadeArm
      m.visible = !(joint && c.isolate && keys.length && !active)
      if (mat.transparent !== fade || !!mat.clippingPlanes !== c.cut) {
        mat.transparent = fade
        mat.depthWrite = !fade
        mat.opacity = fade ? 0.105 : 1
        mat.clippingPlanes = c.cut ? [this.clip] : null
        mat.needsUpdate = true
      }
      mat.color.setHex(a.c)
      if (joint && active) mat.color.lerp(tint, 0.35)
    }
    if (this.renderer) {
      this.renderer.render(this.scene, cam)
      const gl = this.renderer.getContext()
      this.pending = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)
      gl.flush()
    }
    const project = (p) => {
      const q = p.clone().project(cam)
      return { x: ((1 + q.x) * w) / 2, y: ((1 - q.y) * h) / 2 }
    }
    let art = ''
    if (!this.renderer) {
      for (const link of r.nodes)
        if (link.parent !== r.model && !link.name.includes('imu')) {
          const p = project(link.getWorldPosition(V())),
            q = project(link.parent.getWorldPosition(V()))
          art += line(p, q, '#7489a9', 7) + circle(p, 4, this.color)
        }
      art +=
        '<text x="12" y="24" fill="#465d77" font-size="11">WebGL 不可用 · 骨架模式</text>'
    }
    const stroke = this.color
    if (c.trace && mode === 'move' && this.trace.length) {
      const pts = this.trace.map((p) => project(p.clone().sub(lift)))
      const path = pts.map((a) => a.x + ',' + a.y).join(' ')
      const now = project(
        move === 3 ? r.axis(side + 'hp').p : mark(r, area, side),
      )
      if (Math.hypot(pts[0].x - pts.at(-1).x, pts[0].y - pts.at(-1).y) > 2) {
        art +=
          '<polyline points="' +
          path +
          '" stroke="white" fill="none" stroke-width="3.5" opacity=".88"/><polyline points="' +
          path +
          '" stroke="' +
          stroke +
          '" fill="none" stroke-width="2.1" stroke-dasharray="5 4"/>'
        art +=
          circle(pts[0], 3, stroke) +
          circle(pts.at(-1), 3, stroke) +
          circle(now, 5, stroke)
      }
    }
    if (c.axis && !space) {
      if (joint && c.arc) {
        const k = tag(c.key, side),
          j = r.joints[k]
        if (j) {
          const { p, d } = r.axis(k)
          // Project an angular sector perpendicular to the selected physical shaft.
          const ref = (Math.abs(d.dot(Z)) > 0.9 ? X : Z).clone().negate()
          ref
            .addScaledVector(d, -ref.dot(d))
            .normalize()
            .multiplyScalar(r.height * 0.087)
          const point = (a) => project(ref.clone().applyAxisAngle(d, a).add(p))
          const chain = Array.from({ length: 49 }, (_, i) =>
            point(j.lim[0] + (i / 48) * (j.lim[1] - j.lim[0])),
          )
          const o = project(p)
          art +=
            '<polygon points="' +
            [o, ...chain].map((v) => v.x + ',' + v.y).join(' ') +
            '" fill="' +
            stroke +
            '" fill-opacity=".15" stroke="' +
            stroke +
            '" stroke-width="1.2" stroke-dasharray="3 2"/>'
          art +=
            line(o, point(j.deg * rad), stroke, 2.5) +
            circle(point(j.deg * rad), 4, stroke)
        }
      }
      keys.forEach((k, i) => {
        const { p, d } = r.axis(k),
          len = r.height * (joint ? 0.117 : 0.085),
          col = joint
            ? colors[
                Object.keys(axes[area]).findIndex((raw) => tag(raw, side) === k)
              ]
            : stroke
        const a = project(p.clone().addScaledVector(d, -len * 0.72)),
          b = project(p.clone().addScaledVector(d, len))
        const ang = Math.atan2(b.y - a.y, b.x - a.x)
        art +=
          line(a, b, 'white', 4.6) +
          line(a, b, col, 2.7) +
          circle(project(p), 4, col)
        art +=
          '<path fill="' +
          col +
          '" transform="translate(' +
          b.x +
          ' ' +
          b.y +
          ') rotate(' +
          ang / rad +
          ')" d="M7 0 -5 -4 -5 4Z"/>'
      })
      if (joint && ['hip', 'shoulder'].includes(area)) {
        if (c.ideal) {
          const p = points[0],
            o = project(p),
            len = r.height * 0.066
          art +=
            '<circle cx="' +
            o.x +
            '" cy="' +
            o.y +
            '" r="' +
            len * zoom * 0.68 +
            '" fill="#e7f5fe" fill-opacity=".4" stroke="#14283c" stroke-dasharray="4 3"/>'
          for (const d of [X, Y, Z])
            art += line(
              project(p.clone().addScaledVector(d, -len)),
              project(p.clone().addScaledVector(d, len)),
              '#14283c',
              1.6,
              '4 3',
            )
        }
        const gap = r.gap(side, area),
          a = project(gap.p),
          b = project(gap.q)
        art += line(a, b, 'white', 4) + line(a, b, '#17273e', 2, '3 3')
        const tx = clamp((a.x + b.x) / 2 + Math.min(100, w * 0.25), 44, w - 44),
          ty = clamp((a.y + b.y) / 2 - 52, 20, h - 25)
        art += line(
          { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 },
          { x: tx, y: ty },
          '#42516b',
          1,
        )
        art +=
          '<g transform="translate(' +
          tx +
          ' ' +
          ty +
          ')"><rect x="-37" y="-13" width="74" height="26" rx="6" fill="#17273e"/><text y="4" text-anchor="middle" font-size="12" fill="white">' +
          gap.distance.toFixed(1) +
          ' mm</text></g>'
      }
    }
    if (c.labels && !space && !joint && keys.length && w >= 215) {
      let p = project(r.axis(tag(c.base, side))?.p || points[0]),
        sg = p.x > w * 0.54 ? -1 : 1
      const x = clamp(p.x + sg * Math.min(w * 0.27, 122), 43, w - 43),
        y = clamp(p.y - 44, 24, h - 24)
      const t = c.badge
      art +=
        line(p, { x: x, y }, stroke, 1.1) +
        circle(p, 5, stroke) +
        '<g transform="translate(' +
        x +
        ' ' +
        y +
        ')"><rect x="-38" y="-14" width="76" height="28" rx="7" stroke="' +
        stroke +
        '" stroke-opacity=".3" fill="white"/><text text-anchor="middle" y="4" fill="' +
        stroke +
        '" font-size="12" font-weight="600">' +
        t +
        '</text></g>'
    }
    this.svg.innerHTML = art
  }
}
