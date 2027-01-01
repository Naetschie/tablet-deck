import DefaultTheme from 'vitepress/theme-without-fonts'
import { inBrowser } from 'vitepress'
import './style.css'

// Bilder antippen = groß ansehen (Screenshots sind breiter als die Textspalte)
function zoom() {
  const box = document.createElement('dialog')
  box.className = 'zoom'
  const big = document.createElement('img')
  box.append(big)
  box.addEventListener('click', () => box.close())
  document.body.append(box)
  document.addEventListener('click', e => {
    const img = (e.target as Element).closest?.('.vp-doc img') as HTMLImageElement | null
    if (!img || img.closest('a') || img.naturalWidth <= img.clientWidth) return
    big.src = img.src
    big.alt = img.alt
    box.showModal()
  })
}

export default {
  extends: DefaultTheme,
  enhanceApp() { if (inBrowser) zoom() },
}
