import {
  names,
  regions,
  labels,
  axes,
  regionsOf,
  rig,
  pose,
  moves,
  bilateral,
  tag,
} from './motion.js'
import { Pane, geometry, fresh, colors } from './scene.js'
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)],
  icons = ICONS
function icon(i) {
  if (!icons[i]) throw Error('找不到图标 ' + i)
  return icons[i].replace('<svg ', '<svg aria-hidden="true" ')
}
const btn = (id, i, t, active = false, cls = '') =>
  '<button ' +
  ([
    'axis',
    'focus',
    'link',
    'actual',
    'trace',
    'ghost',
    'isolate',
    'cut',
    'play',
  ].includes(id)
    ? 'aria-pressed="' + active + '" '
    : '') +
  'class="icon ' +
  cls +
  (active ? ' on' : '') +
  '" aria-label="' +
  t +
  '" data-tip="' +
  t +
  '" data-click="' +
  id +
  '">' +
  icon(i) +
  '</button>'
const opt = (id, t, on = false) =>
  '<button class="opt ' +
  (on ? 'on' : '') +
  '" data-click="' +
  id +
  '" aria-pressed="' +
  on +
  '">' +
  t +
  '</button>'
const sep = '<span class="sep"></span>'
const ext = (url, title) =>
  '<a target="_blank" rel="noopener noreferrer" href="' +
  url +
  '">' +
  title +
  icon('ArrowUpRight') +
  '</a>'
const block = (title, content, extra = '') =>
  '<section><div class="row"><h2>' +
  title +
  '</h2>' +
  extra +
  '</div>' +
  content +
  '</section>'
const note = (t) => '<p class="note">' + t + '</p>'
const num = (n) => (Math.abs(n) < 0.049 ? '0' : Number(n.toFixed(1))) + '°'
const fmt = (arr) => arr.map(num).join(' ～ ')
const badge = (i) =>
  '<span class="badge ' + (i ? 'b' : 'a') + '">' + 'AB'[i] + '</span>'
const tabs = {
  move: ['Activity', '动作对比'],
  joint: ['Axis3d', '关节结构'],
  space: ['Orbit', '运动空间'],
  params: ['Table2', '机型参数'],
}
const angles = {
  iso: ['斜', 58, 9],
  front: ['前', 0, 0],
  side: ['侧', 90, 0],
  back: ['后', 180, 0],
  top: ['顶', 0, 89.9],
}
let ids = ['rp1', 'g1'],
  spec,
  metrics,
  panes,
  loading = false,
  token = 0
let mode = 'move',
  move = 0,
  area = 'hip',
  side = 'L',
  key = 'hp',
  progress = 0.72,
  speed = 1,
  play = false,
  direction = 1,
  zero = false
let values = {},
  offsets = {},
  linked = true,
  actual = false,
  ghost = false,
  axis = false,
  trace = true,
  focus = true,
  isolate = false,
  cut = false,
  depth = 0,
  view = 'iso',
  dirty = true
let prev = 0,
  timer,
  arc = false,
  ideal = false,
  overlap = false,
  shared = null
const src = 'https://github.com/sorelferris/solid-craft/tree/main/rp1/'
function notice(t) {
  $('#notice').textContent = t
  $('#notice').classList.add('show')
  clearTimeout(timer)
  timer = setTimeout(() => $('#notice').classList.remove('show'), 2600)
}
function choices() {
  return Object.keys(axes[area]).filter((k) =>
    panes.some((p) => p.r?.joints[tag(k, side)]),
  )
}
function controlRange(k) {
  const lim = panes.flatMap((p) => {
    const j = p.r?.joints[tag(k, side)]
    return !j ? [] : zero ? j.lim.map((d) => d * j.sign) : j.control
  })
  return [
    Math.floor(Math.min(0, ...lim) * 10) / 10,
    Math.ceil(Math.max(0, ...lim) * 10) / 10,
  ]
}
function resetCamera(k = 'iso') {
  view = k
  for (const p of panes)
    p.view = { ...fresh(), yaw: angles[k][1], tilt: angles[k][2] }
  dirty = true
}
function camera(p, d) {
  for (const q of linked ? panes : [p]) {
    const v = q.view
    v.yaw += d.yaw || 0
    v.tilt = Math.max(-89.9, Math.min(89.9, v.tilt + (d.tilt || 0)))
    v.zoom = Math.min(12, Math.max(0.27, v.zoom * (d.zoom || 1)))
    v.x += (d.x || 0) / q.el.clientWidth
    v.y += (d.y || 0) / q.el.clientHeight
  }
  if (view && (d.yaw || d.tilt)) {
    view = ''
    $('#views .on')?.classList.remove('on')
  }
  dirty = true
}
function pick(k) {
  if (loading || !k) return
  const short = k.replace(/^[LR]/, '')
  if (/^[LR]/.test(k)) side = k[0]
  if (mode !== 'joint') switchMode('joint', regionsOf[short], short, true)
  else {
    const prev = area
    area = regionsOf[short]
    key = short
    if (prev !== area) resetCamera()
    refresh()
  }
}
function header() {
  $('#brand').innerHTML = icon('Boxes')
  $('nav').innerHTML = Object.entries(tabs)
    .map(([k, [i, label]]) => opt('mode:' + k, icon(i) + label, k === mode))
    .join('')
  $('#system').innerHTML =
    btn('copy', 'Link2', '复制当前对比链接') +
    btn('help', 'CircleHelp', '使用说明与来源') +
    btn('full', 'Maximize', '切换全屏')
  $('#swap').innerHTML = btn('swap', 'ArrowLeftRight', '交换左右机型')
}
function picker() {
  $$('.picker').forEach((el, i) => {
    const id = ids[i],
      n = names[id]
    el.innerHTML =
      badge(i) +
      '<label class="choice"><strong>' +
      n[0] +
      '</strong>' +
      icon('ChevronDown') +
      '<select aria-label="选择机型 ' +
      'AB'[i] +
      '" data-model="' +
      i +
      '">' +
      Object.entries(names)
        .map(
          ([k, a]) =>
            '<option value="' +
            k +
            '" ' +
            (k === id ? 'selected' : '') +
            '>' +
            a[0] +
            ' · ' +
            a[1].split(' · ')[0] +
            '</option>',
        )
        .join('') +
      '</select></label><small>' +
      Object.keys(metrics[id].joints).length +
      ' DOF</small>'
  })
}
async function pair() {
  const request = ++token
  play = false
  loading = true
  picker()
  $('#panel').innerHTML = '<div class="pending">正在同步关节数据…</div>'
  $('#dock').innerHTML = ''
  $('#tools').innerHTML = ''
  $('#views').innerHTML = ''
  for (const el of $$('.load')) {
    el.hidden = false
    el.textContent = '载入模型…'
  }
  try {
    const data = await Promise.all(ids.map(geometry))
    if (request !== token) return
    panes.forEach((p, i) => {
      const id = ids[i]
      if (p.r?.id !== id) p.install(rig(id, spec[id]), spec[id], data[i])
      p.el.querySelector('.load').hidden = true
    })
    loading = false
    if (mode === 'joint') {
      for (const k of Object.keys(offsets)) {
        const lim = panes.flatMap((p) => {
          const j = p.r.joints[k]
          return !j ? [] : zero ? j.lim.map((d) => d * j.sign) : j.control
        })
        offsets[k] = Math.max(
          Math.min(0, ...lim),
          Math.min(Math.max(0, ...lim), offsets[k]),
        )
      }
    }
    refresh()
  } catch (e) {
    if (request !== token) return
    console.error(e)
    for (const el of $$('.load')) {
      el.hidden = false
      el.innerHTML = opt('retry', '载入失败，点击重试')
    }
    $('#panel').innerHTML = note('模型未能载入。请检查网络或本地 HTTP 服务。')
  }
}
function toolbar() {
  $('#views').innerHTML = Object.entries(angles)
    .map(([k, a]) => opt('view:' + k, a[0], view === k))
    .join('')
  $('#tools').innerHTML =
    btn('resetView', 'Scan', '恢复视角') +
    btn('link', linked ? 'Link2' : 'Unlink2', '同步视角', linked) +
    btn('actual', 'Ruler', '相同比例尺 · 比较真实尺寸', actual) +
    sep +
    (mode === 'space' ? '' : btn('axis', 'Axis3d', '显示关节转轴', axis)) +
    (mode === 'move' ? btn('trace', 'Spline', '显示运动轨迹', trace) : '') +
    (mode === 'joint'
      ? btn('focus', 'Focus', '聚焦当前关节', focus) +
        btn('isolate', 'BoxSelect', '仅显示关节所属连杆', isolate)
      : '') +
    btn('ghost', 'Layers', '淡化其他连杆', ghost) +
    (mode === 'space' ? '' : btn('cut', 'ScanLine', '沿视线剖切', cut))
}
function dock() {
  const label = moves[move][0]
  let t = ''
  if (mode === 'move') {
    t =
      btn(
        'play',
        play ? 'Pause' : 'Play',
        play ? '暂停' : '播放',
        play,
        'primary',
      ) +
      '<strong>' +
      label +
      '</strong><input type="range" aria-label="动作进度" id="phase" min="0" max="1000" value="' +
      Math.round(progress * 1000) +
      '"><output id="percent"></output>' +
      opt('speed', speed + '×') +
      btn('reset', 'RotateCcw', '返回起始姿态')
  } else if (mode === 'joint') {
    t =
      '<b>' +
      regions[area] +
      '</b><div class="seg">' +
      opt('homepose', '自然姿态', !zero) +
      opt('zero', '机械零位', zero) +
      '</div>' +
      btn('reset', 'RotateCcw', '重置角度')
  } else
    t =
      '<b>末端采样</b><div class="seg">' +
      opt('space:shoulder', '腕心', area === 'shoulder') +
      opt('space:hip', '踝心', area === 'hip') +
      '</div>'
  $('#dock').innerHTML = t
}
function axisSliders() {
  const active = choices()
  if (!active.length) return note('两台机型都没有该部位的独立转轴。')
  return active
    .map((k) => {
      const [l, h] = controlRange(k),
        val = offsets[tag(k, side)] || 0
      return (
        '<div class="slide"><div class="row"><button data-click="axiskey:' +
        k +
        '" class="axislabel ' +
        (key === k ? 'selected' : '') +
        '"><i style="background:' +
        colors[Object.keys(axes[area]).indexOf(k)] +
        '"></i>' +
        labels[k] +
        '</button><output id="q' +
        k +
        '">' +
        num(val) +
        '</output></div><input aria-label="' +
        labels[k] +
        '相对角" data-axis="' +
        k +
        '" type="range" min="' +
        l +
        '" max="' +
        h +
        '" value="' +
        val +
        '" step="0.1"><div class="row small"><span>' +
        num(l) +
        '</span><span>' +
        num(h) +
        '</span></div></div>'
      )
    })
    .join('')
}
function insight() {
  const rows = panes.map((p) => p.r)
  if (['hip', 'shoulder'].includes(area)) {
    const [a, b] = rows.map((r) => r.gaps[area].toFixed(1))
    return (
      regions[area] +
      '俯仰轴与侧摆轴的间距，A 为 ' +
      a +
      ' mm，B 为 ' +
      b +
      ' mm。' +
      (area === 'hip' ? '虚线追踪踝心。' : '虚线追踪腕心。')
    )
  }
  if (area === 'waist' && move === 4)
    return (
      rows
        .map(
          (r, i) =>
            'AB'[i] +
            (r.joints.wp ? ' 有独立腰部俯仰轴' : ' 缺少独立腰部俯仰轴'),
        )
        .join('，') + '。此处固定骨盆，不做代偿。'
    )
  return moves[move][5]
}
function panel() {
  const leftRight =
    '<div class="seg">' +
    opt('side:L', '左侧', side === 'L') +
    opt('side:R', '右侧', side === 'R') +
    '</div>'
  const list =
    '<div class="tiles">' +
    moves
      .map(([name, i], n) => opt('move:' + n, icon(i) + name, n === move))
      .join('') +
    '</div>'
  const groups =
    '<div class="regions">' +
    Object.entries(regions)
      .map(([k, n]) => opt('area:' + k, n, k === area))
      .join('') +
    '</div>'
  const lr =
    bilateral(area) && (mode !== 'move' || !moves[move][4])
      ? leftRight
      : '<small>' + (bilateral(area) ? '双侧联动' : '中轴') + '</small>'
  const cutbar = cut
    ? block(
        '剖切深度',
        '<input type="range" min="-100" max="100" id="depth" value="' +
          depth +
          '" aria-label="剖切深度">',
        btn('cut', 'X', '退出剖切'),
      )
    : ''
  let html = ''
  if (mode === 'move') {
    html =
      block('示范动作', list, lr) +
      cutbar +
      block(
        '关节读数',
        '<div id="readings"></div>',
        '<small>模型原始角度</small>',
      ) +
      block(
        '观察要点',
        note(insight()) +
          opt('analyse', '查看' + regions[area] + '结构' + icon('ArrowRight')),
      )
  } else if (mode === 'joint') {
    html =
      block('关节位置', groups, lr) +
      cutbar +
      block(
        '角度调节',
        axisSliders() +
          (choices().length
            ? '<div class="extras">' +
              opt('arc', icon('ChartPie') + '角度扇形', arc && axis) +
              (['hip', 'shoulder'].includes(area)
                ? opt('ideal', icon('Crosshair') + '共点参考', ideal && axis)
                : '') +
              '</div>' +
              ((arc || ideal) && axis
                ? note(
                    (arc ? '扇形表示选中轴的原始限位和当前角度。' : '') +
                      (ideal && ['hip', 'shoulder'].includes(area)
                        ? '虚线在俯仰轴原点模拟理想球关节。'
                        : ''),
                  )
                : ' ')
            : ''),
        '<small>' + (zero ? '相对机械零位' : '相对自然姿态') + '</small>',
      ) +
      block('轴线与限位', '<div id="readings"></div>') +
      note('角度按动作方向联动，超出限位的关节停在边界。点击模型可切换关节。')
  } else {
    html =
      block(
        '可达空间',
        note(
          '按各机型的转轴和独立限位，采样 1,600 组姿态。固定骨盆和腰，' +
            (area === 'hip'
              ? '观察踝俯仰轴的原点。'
              : '观察最靠近肘部的腕轴原点。'),
        ),
        lr,
      ) +
      block(
        '采样跨度',
        '<div id="readings"></div><div class="extras">' +
          opt('overlap', icon('Blend') + '显示重叠区域', overlap) +
          '</div>' +
          (overlap
            ? note(
                '橙色点表示两台机器人都采到的 80 mm 立方格中心。以骨盆原点对齐，按实际尺寸统计。',
              )
            : ' '),
        '<small>毫米</small>',
      ) +
      block(
        '采样范围',
        note(
          area === 'hip'
            ? '髋部三轴、屈膝和可用的小腿旋转轴。'
            : '肩部三轴与屈肘轴。腕部旋转不计入采样。',
        ) +
          note(
            '点云是运动学估算，未剔除自碰撞、穿地、失衡和过载姿态。范围不等同于实际工作空间。',
          ),
      )
  }
  $('#panel').innerHTML = html
}
function table(rows, first = '动作轴') {
  return (
    '<table><thead><tr><th>' +
    first +
    '</th><th>' +
    badge(0) +
    '</th><th>' +
    badge(1) +
    '</th></tr></thead><tbody>' +
    rows +
    '</tbody></table>'
  )
}
function row(t, v) {
  return (
    '<tr><td>' +
    t +
    '</td>' +
    v.map((x) => '<td>' + x + '</td>').join('') +
    '</tr>'
  )
}
function readouts() {
  const dual = (fn) => panes.map((p, i) => fn(p.r, p, i))
  const jnt = (r, k) => r.joints[tag(k, side)]
  let html = ''
  if (mode === 'space') {
    html = table(
      ['前后 X', '左右 Y', '上下 Z']
        .map((label, i) =>
          row(
            label,
            dual((r, p) => p.spans.getComponent(i).toFixed(0)),
          ),
        )
        .join(''),
      '方向',
    )
    if (overlap)
      html += note(
        '共同采样格 ' +
          shared.points.length +
          ' 个，占两机采样格并集的 ' +
          shared.percent +
          '%。',
      )
  } else {
    const ks = mode === 'move' ? Object.keys(moves[move][3]) : choices()
    html = table(
      ks
        .map((k) =>
          row(
            labels[k],
            dual((r) => {
              const j = jnt(r, k)
              return !j
                ? '<span class="muted">无此轴</span>'
                : '<span title="' +
                    j.raw +
                    '" class="' +
                    (j.clipped ? 'limit' : '') +
                    '">' +
                    num(j.deg) +
                    (j.clipped ? ' 限' : '') +
                    '</span>'
            }),
          ),
        )
        .join(''),
    )
    if (ks.some((k) => panes.some((p) => jnt(p.r, k)?.clipped)))
      html += note('“限”表示已到该轴的模型限位。')
    if (mode === 'joint') {
      if (!ks.length) html = ''
      if (['hip', 'shoulder'].includes(area))
        html += table(
          row(
            '轴间距',
            dual((r) => r.gap(side, area).distance.toFixed(1)),
          ),
          '前两轴 · mm',
        )
      html +=
        '<div class="raw">' +
        dual((r, p, i) => {
          const j = jnt(r, key)
          return (
            '<div>' +
            badge(i) +
            '<span>' +
            (j
              ? j.raw + '<br>' + fmt(j.lim)
              : '无独立' + (labels[key] || regions[area]) + '轴') +
            '</span></div>'
          )
        }).join('') +
        '</div>'
      if (area === 'ankle' && ids.includes('rp1'))
        html += ext('../RP1-Explorer.html#ankles', '查看 RP1 并联踝连杆')
    }
  }
  const el = $('#readings')
  if (el && el.innerHTML !== html) el.innerHTML = html
}
function refresh() {
  if (loading) return
  header()
  picker()
  $('main').hidden = mode === 'params'
  $('#specs').hidden = mode !== 'params'
  if (mode === 'params') {
    parameters()
    return
  }
  if (mode === 'joint' && !choices().includes(key))
    key = choices()[0] || Object.keys(axes[area])[0]
  toolbar()
  panel()
  dock()
  dirty = true
}
function compareSpace() {
  const [a, b] = panes.map((p) => p.samples)
  if (shared?.a === a && shared?.b === b) return
  const cells = (pts) =>
    new Set(
      pts.map((p) =>
        p
          .toArray()
          .map((v) => Math.floor(v / 80))
          .join(','),
      ),
    )
  const u = cells(a),
    v = cells(b),
    points = [...u]
      .filter((k) => v.has(k))
      .map((k) =>
        a[0].clone().fromArray(k.split(',').map((i) => Number(i) * 80 + 40)),
      )
  shared = {
    a,
    b,
    points,
    percent: ((points.length / new Set([...u, ...v]).size) * 100).toFixed(1),
  }
}
function draw() {
  if (loading || mode === 'params') return
  values =
    mode === 'move'
      ? pose(move, side, progress)
      : mode === 'space'
        ? {}
        : offsets
  const max = Math.max(...panes.map((p) => p.r.height))
  if (mode === 'space') {
    for (const p of panes) p.prepare({ mode, area, side, move })
    if (overlap) compareSpace()
    for (const p of panes) p.setOverlap(overlap ? shared.points : null)
  }
  for (const [i, p] of panes.entries()) {
    const base = Object.keys(moves[move][3]).find(
        (k) => regionsOf[k] === moves[move][2],
      ),
      j = p.r.joints[tag(base, side)]
    const text = j
      ? labels[base] +
        ' ' +
        num(Math.min(values[tag(base, side)] || 0, j.control[1]))
      : '无此轴'
    p.draw(
      {
        mode,
        area,
        side,
        move,
        values,
        focus,
        ghost,
        axis,
        key,
        arc,
        ideal,
        base,
        cut,
        depth,
        trace,
        actual,
        zero,
        isolate,
        labels: trace,
        badge: text,
      },
      max,
    )
    const status =
      mode === 'space'
        ? '1,600 个采样点'
        : mode === 'move'
          ? Object.keys(moves[move][3]).every((k) => !p.r.joints[tag(k, side)])
            ? '缺少对应轴 · 保持原姿'
            : (actual ? '真实比例' : '等身显示') +
              ' · ' +
              (p.r.height / 1000).toFixed(2) +
              ' m'
          : Object.keys(axes[area]).filter((k) => p.r.joints[tag(k, side)])
              .length +
            ' 轴 · ' +
            regions[area]
    const el = $$('.status')[i]
    if (el.textContent !== status) el.textContent = status
  }
  readouts()
  if (mode === 'move') {
    $('#percent').value = Math.round(progress * 100) + '%'
    $('#phase').value = Math.round(progress * 1000)
  }
}
function switchMode(next, region, chosen, keep = false) {
  play = false
  mode = next
  $('aside').scrollTop = 0
  area =
    region ||
    (next === 'move' ? moves[move][2] : next === 'space' ? 'shoulder' : area)
  offsets = keep ? { ...values } : {}
  key = chosen || Object.keys(axes[area])[0]
  zero = false
  isolate = cut = false
  axis = next === 'joint'
  ghost = next === 'space'
  focus = true
  depth = 0
  resetCamera()
  refresh()
}
function parameters() {
  const ordered = [...new Set([...ids, ...Object.keys(names)])]
  const jointCount = (r, groups) =>
    Object.keys(r.joints).filter(
      (k) =>
        !k.startsWith('R') && groups.includes(regionsOf[k.replace(/^L/, '')]),
    ).length
  const entries = [
    ['总自由度', (r) => Object.keys(r.joints).length],
    ['颈部', (r) => jointCount(r, ['head'])],
    ['单臂', (r) => jointCount(r, ['shoulder', 'elbow', 'wrist'])],
    ['单腿', (r) => jointCount(r, ['hip', 'knee', 'ankle'])],
    ['腰部', (r) => jointCount(r, ['waist'])],
    ['腰部俯仰', (r) => (r.joints.wp ? fmt(r.joints.wp.lim) : '无')],
    ['髋轴间距', (r) => r.gaps.hip.toFixed(1) + ' mm'],
    ['肩轴间距', (r) => r.gaps.shoulder.toFixed(1) + ' mm'],
    ['膝关节', (r) => fmt(r.joints.Lkn.lim)],
    ['踝部俯仰', (r) => fmt(r.joints.Lap.lim)],
    ['踝部侧摆', (r) => fmt(r.joints.Lar.lim)],
    [
      '查看模型',
      (r) =>
        [0, 1]
          .map((i) =>
            opt('use:' + i + ':' + r.id, '放入 ' + 'AB'[i], ids[i] === r.id),
          )
          .join(' '),
    ],
    [
      '原始资料',
      (r) => ext(spec[r.id].source, r.id === 'rp1' ? 'MJCF' : 'URDF'),
    ],
  ]
  $('#specs').innerHTML =
    '<div class="sheet"><div class="row"><h1>六款机型</h1>' +
    opt('mode:move', icon('ArrowLeft') + '回到对比') +
    '</div><div class="scroll"><table><thead><tr><th>结构参数</th>' +
    ordered
      .map(
        (id) =>
          '<th>' + names[id][0] + '<small>' + names[id][1] + '</small></th>',
      )
      .join('') +
    '</tr></thead><tbody>' +
    entries
      .map(([k, f]) =>
        row(
          k,
          ordered.map((id) => f(metrics[id])),
        ),
      )
      .join('') +
    '</tbody></table></div>' +
    note(
      '不计浮动基座和手指。轴间距为机械零位下左侧俯仰轴与侧摆轴的最短距离，不代表全部三轴共点。关节限位按模型原始坐标列出，不能用角度正负判断动作方向。',
    ) +
    '<div class="facts">' +
    ordered
      .map(
        (id) =>
          '<article><b>' +
          names[id][0] +
          '</b>' +
          note(names[id][2]) +
          '</article>',
      )
      .join('') +
    '</div>' +
    ext('../motors/RP1-motors.html', 'RP1 电机与成本研究') +
    note('其他机型暂缺同口径的关节采购与成本数据。') +
    '</div>'
}
function help() {
  $('#help').innerHTML =
    '<div class="row"><h2>操作与数据说明</h2>' +
    btn('close', 'X', '关闭') +
    '</div>' +
    note(
      '拖动旋转，滚轮或双指缩放，右键或双指平移。点连杆进入结构页。选中视窗后可用方向键和加减键调整视角。',
    ) +
    note(
      '动作从各机型的垂臂参考姿势出发，按人体方向映射并截取到各自限位。数值表保留原始关节坐标。下蹲时以双踝中点对齐，其余动作固定骨盆。姿态由正向运动学生成，未验证碰撞、平衡和实际载荷。',
    ) +
    note(
      '虚线表示指定点的运动轨迹。抬腿与屈膝追踪踝心，下蹲追踪髋部，抬臂与屈肘追踪腕心，弯腰和转体追踪肩部。头、手、足的方向用固定局部参考点示意。',
    ) +
    note(
      '结构页的彩色线表示原始正向转轴。轴间距为俯仰与侧摆两轴的公垂线长度。默认等身显示，尺子按钮切换为统一比例尺。身高按垂臂姿态的可视网格估算。模型经减面及重新配色，剖切为开放截面。',
    ) +
    '<h3>模型来源与许可</h3>' +
    Object.entries(names)
      .map(
        ([k, n]) =>
          '<div class="row">' +
          ext(spec[k].source, n[0]) +
          (k === 'rp1'
            ? ext('../RP1-Explorer.html', '结构浏览器')
            : ext('models/' + k + '.txt', '许可')) +
          '</div>',
      )
      .join('') +
    note(
      'Open Sprite 的派生网格按 AGPL-3.0 提供，转换脚本与原始模型版本公开。各来源的许可分别适用。',
    ) +
    ext(src + 'compare-src', '查看源码与转换步骤') +
    '　' +
    ext('libraries.txt', '第三方库')
  $('dialog').showModal()
}
function address() {
  const params = new URLSearchParams({
    a: ids[0],
    b: ids[1],
    mode,
    move,
    area,
    side,
    t: Math.round(progress * 1000),
    zero: +zero,
    q: JSON.stringify(offsets),
    key,
  })
  return location.origin + location.pathname + '?' + params
}
function startAddress() {
  const q = new URLSearchParams(location.search)
  for (const i of [0, 1])
    if (Object.hasOwn(names, q.get('ab'[i]))) ids[i] = q.get('ab'[i])
  if (Object.hasOwn(tabs, q.get('mode'))) mode = q.get('mode')
  if (q.get('side') === 'R') side = 'R'
  if (Number.isInteger(+q.get('move')) && moves[+q.get('move')])
    move = +q.get('move')
  if (q.has('t') && +q.get('t') >= 0 && +q.get('t') <= 1000)
    progress = +q.get('t') / 1000
  if (mode === 'move') area = moves[move][2]
  if (mode === 'space') {
    area = q.get('area') === 'hip' ? 'hip' : 'shoulder'
    ghost = true
  }
  if (mode === 'joint') {
    if (Object.hasOwn(regions, q.get('area'))) area = q.get('area')
    if (Object.hasOwn(axes[area], q.get('key'))) key = q.get('key')
    axis = true
    zero = q.get('zero') === '1'
    try {
      for (const [k, v] of Object.entries(JSON.parse(q.get('q') || '{}')))
        if (
          /^[LR]?[a-z]+$/.test(k) &&
          Object.hasOwn(regionsOf, k.replace(/^[LR]/, '')) &&
          Number.isFinite(v) &&
          Math.abs(v) <= 360
        )
          offsets[k] = v
    } catch {}
  }
}
function action(s) {
  const [a, k, id] = s.split(':')
  if (a === 'retry') {
    pair()
    return
  }
  if (a === 'swap') {
    ids.reverse()
    if (!linked) [panes[0].view, panes[1].view] = [panes[1].view, panes[0].view]
    pair()
    return
  }
  if (a === 'help' && spec) {
    help()
    return
  }
  if (a === 'close') {
    $('dialog').close()
    return
  }
  if (a === 'full') {
    if (document.fullscreenElement) document.exitFullscreen()
    else if (document.documentElement.requestFullscreen)
      document.documentElement
        .requestFullscreen()
        .catch(() => notice('当前浏览器不支持全屏'))
    else notice('当前浏览器不支持全屏')
    return
  }
  if (a === 'copy') {
    if (!navigator.clipboard) {
      prompt('对比链接', address())
      return
    }
    navigator.clipboard
      .writeText(address())
      .then(() => notice('已复制机型和动作链接'))
      .catch(() => prompt('对比链接', address()))
    return
  }
  if (loading) return
  switch (a) {
    case 'mode':
      switchMode(k)
      return
    case 'use':
      ids[+k] = id
      pair()
      return
    case 'analyse':
      switchMode(
        'joint',
        area,
        Object.keys(moves[move][3]).find((k) => regionsOf[k] === area),
        true,
      )
      return
    case 'move':
      move = +k
      area = moves[move][2]
      progress = 0.8
      direction = -1
      play = false
      cut = false
      resetCamera()
      refresh()
      return
    case 'space':
    case 'area':
      area = k
      key = Object.keys(axes[k])[0]
      cut = false
      resetCamera()
      refresh()
      return
    case 'side':
      side = k
      refresh()
      return
    case 'axiskey':
      key = k
      panel()
      break
    case 'reset':
      progress = 0
      direction = 1
      play = false
      offsets = {}
      refresh()
      return
    case 'homepose':
    case 'zero':
      zero = a === 'zero'
      offsets = {}
      refresh()
      return
    case 'play':
      if (!play && progress >= 0.999) direction = -1
      play = !play
      dock()
      break
    case 'speed':
      speed = speed === 1 ? 0.5 : speed === 0.5 ? 1.5 : 1
      dock()
      break
    case 'view':
      resetCamera(k)
      break
    case 'resetView':
      resetCamera()
      break
    case 'actual':
      actual = !actual
      if (overlap && !actual) {
        overlap = false
        panel()
      }
      resetCamera(view || 'iso')
      notice(actual ? '同一比例尺 · 保留实际身高差' : '等身显示 · 各自适应窗口')
      break
    case 'link':
      linked = !linked
      if (linked) panes[1].view = { ...panes[0].view }
      break
    case 'ghost':
      ghost = !ghost
      break
    case 'isolate':
      isolate = !isolate
      break
    case 'axis':
      axis = !axis
      panel()
      break
    case 'arc':
      arc = !arc || !axis
      axis = true
      panel()
      break
    case 'ideal':
      ideal = !ideal || !axis
      axis = true
      panel()
      break
    case 'overlap':
      overlap = !overlap
      if (overlap) {
        actual = true
        resetCamera()
      }
      panel()
      break
    case 'trace':
      trace = !trace
      break
    case 'focus':
      focus = !focus
      resetCamera()
      break
    case 'cut':
      cut = !cut
      depth = 0
      panel()
      break
  }
  toolbar()
  dirty = true
}
function listen() {
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-click]')
    if (b) {
      $('#tip').hidden = true
      action(b.dataset.click)
    }
  })
  document.addEventListener('change', (e) => {
    if (e.target.dataset.model != null) {
      ids[+e.target.dataset.model] = e.target.value
      pair()
    }
  })
  document.addEventListener('input', (e) => {
    const t = e.target
    if (t.id === 'phase') {
      progress = +t.value / 1000
      play = false
      direction = progress >= 0.999 ? -1 : 1
      const b = $('[data-click=play]')
      b.innerHTML = icon('Play')
      b.setAttribute('aria-label', '播放')
      b.setAttribute('aria-pressed', 'false')
      b.dataset.tip = '播放'
    }
    if (t.id === 'depth') depth = +t.value
    if (t.dataset.axis) {
      key = t.dataset.axis
      offsets[tag(key, side)] = +t.value
      $('#q' + key).value = num(+t.value)
      $$('.axislabel').forEach((b) =>
        b.classList.toggle('selected', b.dataset.click === 'axiskey:' + key),
      )
    }
    dirty = true
  })
  document.addEventListener('pointerover', (e) => {
    const b = e.target.closest('[data-tip]'),
      el = $('#tip')
    if (!b || e.pointerType === 'touch' || $('dialog').open) {
      el.hidden = true
      return
    }
    el.textContent = b.dataset.tip
    el.hidden = false
    const r = b.getBoundingClientRect()
    el.style.left =
      Math.max(
        6,
        Math.min(
          innerWidth - el.offsetWidth - 6,
          r.left + r.width / 2 - el.offsetWidth / 2,
        ),
      ) + 'px'
    el.style.top =
      (r.bottom > innerHeight - 48 ? r.top - 35 : r.bottom + 7) + 'px'
  })
  document.addEventListener('pointerout', (e) => {
    if (e.target.closest('[data-tip]')) $('#tip').hidden = true
  })
  for (const p of panes) {
    new ResizeObserver(() => (dirty = true)).observe(p.el)
    p.el.onkeydown = (e) => {
      const d = {
        ArrowLeft: { yaw: -10 },
        ArrowRight: { yaw: 10 },
        ArrowUp: { tilt: 8 },
        ArrowDown: { tilt: -8 },
        '+': { zoom: 1.2 },
        '-': { zoom: 0.83 },
      }[e.key]
      if (d) {
        e.preventDefault()
        camera(p, d)
      }
    }
  }
}
function loop(t) {
  requestAnimationFrame(loop)
  if (play && !loading && !document.hidden) {
    progress += direction * speed * Math.min((t - prev) / 2600, 0.1)
    if (progress >= 1 || progress <= 0) {
      progress = Math.max(0, Math.min(1, progress))
      direction *= -1
    }
    dirty = true
  }
  prev = t
  if (dirty && panes.every((p) => p.ready())) {
    dirty = false
    draw()
  }
}
async function start() {
  startAddress()
  header()
  const res = await fetch('models/spec.json')
  spec = await res.json()
  metrics = Object.fromEntries(
    Object.entries(spec).map(([id, data]) => [id, rig(id, data)]),
  )
  panes = $$('.stage').map(
    (el, i) => new Pane(el, i ? '#028477' : '#145bf4', camera, pick),
  )
  listen()
  requestAnimationFrame(loop)
  await pair()
}
if (location.protocol !== 'file:')
  start().catch((e) => {
    console.error(e)
    for (const el of $$('.load'))
      el.innerHTML =
        '<button onclick="location.reload()">载入失败，重新加载</button>'
  })
