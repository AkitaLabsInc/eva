const menu = document.querySelector('.menu')
const navigation = document.querySelector('nav')
const links = [...navigation.querySelectorAll('a')]
const sections = links.map(link => document.querySelector(link.hash))

function markSection() {
  const bottom = window.scrollY + window.innerHeight >= document.body.offsetHeight - 2
  const active = bottom
    ? sections.length - 1
    : sections.findLastIndex(section => section.getBoundingClientRect().top <= 112)
  links.forEach((link, index) => {
    if (index === active) link.setAttribute('aria-current', 'location')
    else link.removeAttribute('aria-current')
  })
}

menu.onclick = () => menu.setAttribute('aria-expanded', String(menu.getAttribute('aria-expanded') !== 'true'))
document.addEventListener('click', event => {
  if (!menu.contains(event.target)) menu.setAttribute('aria-expanded', 'false')
})
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    menu.setAttribute('aria-expanded', 'false')
    menu.focus()
  }
})
window.addEventListener('scroll', markSection, { passive: true })
markSection()

const filters = document.querySelector('.filters')
filters.hidden = false
filters.addEventListener('click', event => {
  const button = event.target.closest('button')
  if (!button) return
  for (const choice of filters.children) choice.setAttribute('aria-pressed', String(choice === button))
  const category = button.dataset.category
  for (const item of document.querySelectorAll('[data-group]')) {
    item.hidden = category !== 'all' && item.dataset.group !== category
  }
})

// The example stays readable inline even when scripts or dialogs are unavailable.
const dialog = document.querySelector('dialog')
const sample = document.querySelector('.sample')
const conversation = document.querySelector('.conversation')
const examples = [
  [
    conversation.querySelector('.question').textContent,
    conversation.querySelector('.reply p').textContent,
    conversation.querySelector('.trace').textContent
  ],
  [
    'Was it the backup again?',
    'In April, you moved the backup to 03:00 because it slowed the dashboard. Last night the dashboard was back up by then.',
    'Recalled from the April maintenance notes'
  ],
  [
    'Did our other hosts see the same thing?',
    'Two agents checked their local journals in parallel. The lab stayed online. The office dashboard also stopped at 02:14.',
    'Eva Swarm · 2 of 2 hosts reported'
  ]
]
let example = 0
function showExample(index) {
  example = index % examples.length
  const [question, answer, detail] = examples[example]
  const item = conversation.cloneNode(true)
  item.querySelector('.question').textContent = question
  item.querySelector('.reply p').textContent = answer
  item.querySelector('.trace').lastChild.textContent = detail
  sample.replaceChildren(item)
}
document.querySelector('#demo').onclick = event => {
  if (!dialog.showModal) return
  event.preventDefault()
  showExample(0)
  dialog.showModal()
}
document.querySelector('.next').onclick = () => showExample(example + 1)
document.querySelector('.close').onclick = () => dialog.close()
sample.setAttribute('aria-live', 'polite')
dialog.addEventListener('click', event => {
  if (event.target !== dialog) return
  const box = dialog.getBoundingClientRect()
  if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom)
    dialog.close()
})

// Draw a stable star field around the portrait and fine wave lines at the horizon.
const sky = document.querySelector('#sky')
const pen = sky.getContext('2d')
function drawSky() {
  const { width, height, left, top } = sky.getBoundingClientRect()
  const face = document.querySelector('.portrait').getBoundingClientRect()
  const pixel = Math.min(2, window.devicePixelRatio)
  sky.width = width * pixel
  sky.height = height * pixel
  pen.scale(pixel, pixel)
  let seed = 109
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  const mobile = width <= 790
  for (let i = 0; i < (width * height) / 1950; i++) {
    const x = random() * width
    const y = random() * height
    const dx = (x + left - face.left) / face.width - 0.5
    const dy = (y + top - face.top) / face.width - 0.5
    if (Math.hypot(dx, dy) < 0.44) continue
    const quiet = mobile ? y > face.height : x < width * 0.49 && y < height * 0.8
    const intensity = (quiet ? 0.23 : 0.83) * random()
    const radius = 0.25 + random() ** 4 * 1.05
    pen.fillStyle = 'rgba(174,213,255,' + intensity + ')'
    pen.beginPath()
    pen.arc(x, y, radius, 0, Math.PI * 2)
    pen.fill()
    if (intensity > 0.64 && radius > 0.78) {
      pen.fillRect(x - 4, y - 0.35, 8, 0.7)
      pen.fillRect(x - 0.35, y - 5, 0.7, 10)
    }
  }
  const amplitude = mobile ? 26 : Math.min(105, height * 0.15)
  const horizon = height - amplitude * 0.57
  for (let strand = 0; strand < 44; strand++) {
    const n = strand / 43
    pen.beginPath()
    for (let x = 0; x <= width + 3; x += 3) {
      const t = x / width
      const wave = Math.cos(7.2 * t + n * 1.6) * 0.54 + Math.sin(12 * t - n * 2.9) * 0.43
      pen.lineTo(x, horizon + amplitude * (wave + n * 0.63 - 0.28))
    }
    pen.lineWidth = strand % 6 === 0 ? 1 : 0.65
    pen.strokeStyle = 'rgba(103,170,255,' + (0.055 + 0.18 * (1 - n) ** 3) + ')'
    pen.stroke()
  }
}
if (pen) new ResizeObserver(drawSky).observe(sky)
