import DefaultTheme from 'vitepress/theme-without-fonts'
import { inBrowser, onContentUpdated } from 'vitepress'
import './style.css'

// Bilder antippen = groß ansehen (Screenshots sind breiter als die Textspalte); mit der Tastatur Tab und Enter
const IMAGES = '.vp-doc img'

function mark() {
  for (const img of document.querySelectorAll<HTMLImageElement>(IMAGES)) {
    if (img.closest('a')) continue
    if (!img.complete) img.addEventListener('load', mark, { once: true })
    else if (img.naturalWidth > img.clientWidth) { img.tabIndex = 0; img.setAttribute('role', 'button') }
    else { img.removeAttribute('tabindex'); img.removeAttribute('role') }
  }
}

function zoom() {
  const box = document.createElement('dialog')
  box.className = 'zoom'
  const big = document.createElement('img')
  box.append(big)
  box.addEventListener('click', () => box.close())
  document.body.append(box)
  const open = (e: Event) => {
    const img = (e.target as Element).closest?.(`${IMAGES}[role="button"]`) as HTMLImageElement | null
    if (!img) return
    e.preventDefault()
    big.src = img.src
    big.alt = img.alt
    box.showModal()
  }
  document.addEventListener('click', open)
  document.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') open(e) })
  window.addEventListener('resize', mark)
}

export default {
  extends: DefaultTheme,
  enhanceApp() { if (inBrowser) zoom() },
  setup() { onContentUpdated(mark) },
}
