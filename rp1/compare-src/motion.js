import { Group, Vector3, Quaternion, Euler, MathUtils } from 'three'
export const V = (...a) => new Vector3(...a),
  rad = Math.PI / 180
export const names = {
  rp1: [
    'RoboParty RP1',
    '24 轴 · 五轴臂',
    '固定头部，腰部可侧倾和旋转。腕部只支持绕前臂轴旋转。',
  ],
  g1: [
    'Unitree G1',
    '29 轴 · Mode 15',
    '头部固定。三轴腰部支持单独前屈，前臂末端配置三轴腕。',
  ],
  g1plus: [
    'Unitree G1+',
    '31 轴 · G1 PL',
    'G1 的双轴颈部版本。腿和腰的转轴布局与此处的 G1 一致。',
  ],
  t2: [
    'Booster T2',
    '31 轴 · 七轴臂',
    '躯干为模型根节点。对比时反算骨盆坐标。上臂轴向旋转对应 elbow_pitch，屈肘对应 elbow_yaw。',
  ],
  sprite: [
    'Open Sprite',
    '31 轴 · v5 run002',
    '倾斜式髋部，双腕和头部各有三轴。腰部缺少独立俯仰轴。',
  ],
  lite: [
    'Berkeley Lite V2 Pro',
    '34 轴 · lite_pro',
    '双腿各七轴，小腿轴向旋转关节位于膝旁。使用固定骨盆版本，不含外接手指。',
  ],
}
export const regions = {
  hip: '髋部',
  knee: '膝部',
  ankle: '脚踝',
  waist: '腰部',
  shoulder: '肩部',
  elbow: '肘部',
  wrist: '手腕',
  head: '头颈',
}
export const axes = {
  hip: { hp: '前抬', hr: '外展', hy: '外旋' },
  knee: { kn: '屈膝', sy: '小腿旋转' },
  ankle: { ap: '背屈', ar: '侧摆' },
  waist: { wp: '前屈', wr: '侧倾', wy: '左转' },
  shoulder: { sp: '前举', sr: '外展', syaw: '外旋' },
  elbow: { el: '屈肘' },
  wrist: { tw: '前臂旋转', wb: '腕部前折', ws: '腕部侧偏' },
  head: { ny: '左转', np: '低头', nr: '侧倾' },
}
export const regionsOf = Object.fromEntries(
  Object.entries(axes).flatMap(([g, d]) =>
    Object.keys(d).map((key) => [key, g]),
  ),
)
export const labels = Object.assign({}, ...Object.values(axes))
export const bilateral = (g) => !['waist', 'head'].includes(g)
export const tag = (key, side) => (bilateral(regionsOf[key]) ? side + key : key)
// q = reference + sign * control, in degrees. Arm aliases describe function in the hanging pose.
function bindings(k) {
  const rp = k === 'rp1',
    t = k === 't2',
    l = k === 'lite',
    s = k === 'sprite',
    g = k.startsWith('g1')
  const map = {}
  for (const side of ['L', 'R']) {
    const a = side === 'L' ? 1 : -1,
      prefix = side === 'L' ? 'left_' : 'right_'
    function bind(key, raw, sign = 1, base = 0) {
      map[side + key] = [prefix + raw, sign, base]
    }
    bind('hp', 'hip_pitch', rp || s ? -a : -1)
    bind('hr', 'hip_roll', a)
    bind('hy', 'hip_yaw', rp || s ? -a : a)
    bind('kn', t || l ? 'knee_pitch' : 'knee', rp ? -a : s ? a : 1)
    if (l) bind('sy', 'ankle_yaw', a)
    bind('ap', 'ankle_pitch', s ? 1 : -1)
    bind('ar', 'ankle_roll', s ? -a : a)
    bind('sp', 'shoulder_pitch', rp || s ? -a : -1)
    bind('sr', 'shoulder_roll', a, (t || l ? -80 : 10) * a)
    bind(
      'syaw',
      t ? 'elbow_pitch' : 'shoulder_yaw',
      t ? -1 : rp || s ? -a : a,
      l ? -10 * a : 0,
    )
    bind(
      'el',
      t ? 'elbow_yaw' : l ? 'elbow_pitch' : 'elbow',
      rp ? a : s || t ? -a : -1,
      rp ? -78 * a : g ? 78 : s ? -12 * a : t ? -10 * a : -10,
    )
    bind(
      'tw',
      rp ? 'wrist' : t ? 'wrist_pitch' : g ? 'wrist_roll' : 'wrist_yaw',
      t ? a : l ? -1 : 1,
    )
    if (!rp) {
      bind(
        'wb',
        t ? 'wrist_yaw' : l ? 'wrist_roll' : 'wrist_pitch',
        t ? -a : s ? 1 : -1,
      )
      bind('ws', g ? 'wrist_yaw' : l ? 'wrist_pitch' : 'wrist_roll', s ? -a : a)
    }
  }
  map.wr = ['waist_roll', t ? -1 : 1, 0]
  map.wy = ['waist_yaw', rp || s || t ? -1 : 1, 0]
  if (!rp && !s) map.wp = ['waist_pitch', t ? -1 : 1, 0]
  if (k !== 'g1' && !rp) {
    map.ny = [t ? 'aa_head_yaw' : s ? 'head_yaw' : 'neck_yaw', s ? -1 : 1, 0]
    map.np = [s || t ? 'head_pitch' : 'neck_pitch', s ? -1 : 1, 0]
    if (l || s) map.nr = [s ? 'head_roll' : 'neck_roll', s ? -1 : 1, 0]
  }
  return map
}

// Each row: name, icon, tracked area, control strokes (relative degrees), mirrored, description.
export const moves = [
  [
    '前抬腿',
    'Footprints',
    'hip',
    { hp: 78, kn: 68, ap: 8 },
    false,
    '髋部前抬并屈膝，观察踝心在骨盆坐标系中的轨迹。',
  ],
  [
    '侧抬腿',
    'MoveHorizontal',
    'hip',
    { hr: 55, kn: 8 },
    false,
    '比较腿部外展时，脚踝在左右和前后方向的偏移。',
  ],
  [
    '单独屈膝',
    'FoldVertical',
    'knee',
    { kn: 105 },
    false,
    '固定大腿，对比小腿向后折叠的轨迹。正负号取决于原始转轴方向。',
  ],
  [
    '双腿下蹲',
    'ChevronsDown',
    'knee',
    { hp: 54, kn: 87, ap: 33, sp: 50, el: 12 },
    true,
    '按固定比例协调髋、膝和踝。骨盆为观察基准，未求解足底接触。',
  ],
  [
    '弯腰前倾',
    'ArrowDownRight',
    'waist',
    { wp: 42 },
    false,
    '固定骨盆，仅驱动腰部俯仰。缺少该轴的机型保持原姿势。',
  ],
  [
    '转动躯干',
    'RotateCw',
    'waist',
    { wy: 75 },
    false,
    '固定骨盆，向左转动躯干。观察肩部随躯干转动的路径。',
  ],
  [
    '举过头顶',
    'ArrowUp',
    'shoulder',
    { sp: 155, sr: 8 },
    true,
    '双臂前举。各机型的肩轴倾角不同，手腕轨迹也不同。',
  ],
  [
    '屈肘收臂',
    'BicepsFlexed',
    'elbow',
    { el: 112 },
    false,
    '保持肩部角度，用肘关节带动前臂，比较腕部的运动。',
  ],
  [
    '翻转手腕',
    'Hand',
    'wrist',
    { tw: 90, wb: 32, ws: 18 },
    false,
    '依次叠加前臂旋转、腕部前折与侧偏。缺失的轴不参与运动。',
  ],
  [
    '转头低头',
    'ScanFace',
    'head',
    { ny: 52, np: 17 },
    false,
    '仅驱动颈部，固定头的机型不会随指令转动。',
  ],
  [
    '双臂环抱',
    'BringToFront',
    'shoulder',
    { sp: 60, sr: 8, syaw: -68, el: 75 },
    true,
    '用双肩和肘部合成环抱姿态，观察腕部的靠近过程。',
  ],
  [
    '踝部背屈',
    'MoveUpRight',
    'ankle',
    { ap: 32, ar: 9 },
    false,
    '抬起脚尖并侧摆。RP1 可切换到原结构浏览器观察双连杆。',
  ],
]
export function pose(move, side, t) {
  const [, , , strokes, both] = moves[move],
    result = {}
  for (const [key, d] of Object.entries(strokes)) {
    for (const s of both ? ['L', 'R'] : [side]) result[tag(key, s)] = t * d
  }
  return result
}

function transform(node, data) {
  node.position.fromArray(data.p || [0, 0, 0])
  if (data.r) node.quaternion.setFromEuler(new Euler(...data.r, 'ZYX'))
  return node
}
export function rig(id, spec) {
  const model = new Group(),
    base = new Group(),
    links = {},
    joints = {},
    byName = {},
    nodes = []
  model.add(base)
  for (const item of spec.nodes) {
    const link = transform(new Group(), item)
    link.name = item.name
    links[item.name] = link
    nodes.push(link)
    if (item.id)
      byName[item.id.replace(/_joint$/, '')] = {
        link,
        raw: item.id,
        axis: V(...item.axis).normalize(),
        q0: link.quaternion.clone(),
        lim: item.lim.map((r) => r / rad),
      }
  }
  for (const item of spec.nodes)
    (item.parent ? links[item.parent] : base).add(links[item.name])
  for (const [key, [name, sign, ref]] of Object.entries(bindings(id))) {
    const j = byName[name]
    if (!j) throw Error(id + ' / ' + name)
    j.key = key
    j.sign = sign
    j.ref = ref
    j.control = j.lim.map((x) => (x - ref) * sign).sort((x, y) => x - y)
    j.link.userData.key = key
    joints[key] = j
  }
  const list = Object.values(joints)
  if (new Set(list).size !== Object.keys(byName).length)
    throw Error('未映射关节 ' + id)
  const delta = new Quaternion()
  function set(values = {}, zero = false) {
    for (const j of list) {
      const val = (zero ? 0 : j.ref) + j.sign * (values[j.key] || 0)
      j.deg = MathUtils.clamp(val, ...j.lim)
      j.clipped = Math.abs(val - j.deg) > 0.001
      j.link.quaternion
        .copy(j.q0)
        .multiply(delta.setFromAxisAngle(j.axis, j.deg * rad))
    }
    if (id === 't2') {
      base.quaternion.identity()
      base.position.setScalar(0)
      const hip = links.waist_yaw_link

      base.quaternion.copy(hip.quaternion)
      const a = hip.parent,
        b = a.parent
      base.quaternion
        .premultiply(a.quaternion)
        .premultiply(b.quaternion)
        .invert()
      base.position
        .copy(hip.position)
        .applyQuaternion(a.quaternion)
        .add(a.position)
        .applyQuaternion(b.quaternion)
        .add(b.position)
        .applyQuaternion(base.quaternion)
        .negate()
    }
    model.updateMatrixWorld(true)
  }
  function axis(key) {
    const j = joints[key]
    if (!j) return null
    return {
      p: V().setFromMatrixPosition(j.link.matrixWorld),
      d: j.axis.clone().transformDirection(j.link.matrixWorld),
    }
  }
  function gap(s, region) {
    const [a, b] = Object.keys(axes[region]).map((k) => axis(tag(k, s)))
    if (!a || !b) return null
    const d = b.p.clone().sub(a.p),
      u = a.d,
      v = b.d,
      r = u.dot(v)
    if (1 - r * r < 1e-9) return null
    const t = (d.dot(u) - r * d.dot(v)) / (1 - r * r)
    const p = a.p.addScaledVector(u, t),
      q = b.p.addScaledVector(v, t * r - d.dot(v))
    return { p, q, distance: p.distanceTo(q) }
  }
  set({}, true)
  const gaps = Object.fromEntries(
    ['hip', 'shoulder'].map((r) => [r, gap('L', r).distance]),
  )
  set()
  return { id, model, links, joints, nodes, set, axis, gap, gaps }
}

// Deterministic Halton samples. Joint limits only, no collision or load check.
export function sample(rig, side, arm, count = 1600) {
  const keys = (
    arm ? ['sp', 'sr', 'syaw', 'el'] : ['hp', 'hr', 'hy', 'kn', 'sy']
  )
    .map((k) => side + k)
    .filter((k) => rig.joints[k])
  const result = [],
    primes = [2, 3, 5, 7, 11]
  for (let n = 1; n <= count; n++) {
    const a = {}
    keys.forEach((k, i) => {
      const [lo, hi] = rig.joints[k].control,
        p = primes[i]
      let x = n,
        f = 1,
        t = 0
      while (x) {
        f /= p
        t += f * (x % p)
        x = Math.floor(x / p)
      }
      a[k] = lo + (hi - lo) * t
    })
    rig.set(a)
    result.push(rig.axis(side + (arm ? 'tw' : 'ap')).p)
  }
  rig.set()
  return result
}
