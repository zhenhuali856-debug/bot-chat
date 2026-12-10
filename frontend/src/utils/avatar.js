/**
 * 角色头像工具：判断图片头像、本地图片压缩、矢量头像自动生成
 */

export function isImageAvatar(avatar) {
  if (!avatar || typeof avatar !== 'string') return false
  const s = avatar.trim()
  return (
    s.startsWith('data:image/') ||
    s.startsWith('http://') ||
    s.startsWith('https://') ||
    s.startsWith('/')
  )
}

const PALETTES = [
  ['#4c1d95', '#2563eb', '#c4b5fd'],
  ['#7c2d12', '#d97706', '#fde68a'],
  ['#064e3b', '#0d9488', '#99f6e4'],
  ['#831843', '#db2777', '#fbcfe8'],
  ['#1e293b', '#475569', '#e2e8f0'],
  ['#7f1d1d', '#dc2626', '#fecaca']
]

export function generateCharacterSvgAvatar(name = '角', roleType = '配角', seed = 0) {
  const cleanName = (name || '角').trim()
  const ch = cleanName.charAt(0) || '角'
  let hash = seed
  for (let i = 0; i < cleanName.length; i++) {
    hash = (hash * 31 + cleanName.charCodeAt(i)) % 997
  }
  if (roleType === '反派') hash += 5
  else if (roleType === '主角') hash += 1

  const [c1, c2, accent] = PALETTES[Math.abs(hash) % PALETTES.length]
  const svg = `
<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="${c1}" />
      <stop offset="100%" stop-color="${c2}" />
    </linearGradient>
  </defs>
  <rect width="160" height="160" rx="34" fill="url(#g)" />
  <circle cx="132" cy="28" r="36" fill="${accent}" fill-opacity="0.16" />
  <circle cx="26" cy="136" r="44" fill="#ffffff" fill-opacity="0.08" />
  <circle cx="80" cy="80" r="56" fill="none" stroke="${accent}" stroke-opacity="0.28" stroke-width="1.5" />
  <text x="80" y="96" text-anchor="middle" font-family="'PingFang SC','Microsoft YaHei',sans-serif" font-size="62" font-weight="700" fill="#ffffff">${ch}</text>
</svg>`.trim()

  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
}

export function compressImageToDataUrl(file, maxSize = 180) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('读取图片文件失败'))
    reader.onload = () => {
      const img = new Image()
      img.onerror = () => reject(new Error('无效的图片格式'))
      img.onload = () => {
        const canvas = document.createElement('canvas')
        canvas.width = maxSize
        canvas.height = maxSize
        const ctx = canvas.getContext('2d')
        const side = Math.min(img.width, img.height)
        const sx = (img.width - side) / 2
        const sy = (img.height - side) / 2
        ctx.drawImage(img, sx, sy, side, side, 0, 0, maxSize, maxSize)
        resolve(canvas.toDataURL('image/jpeg', 0.85))
      }
      img.src = reader.result
    }
    reader.readAsDataURL(file)
  })
}

