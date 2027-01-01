// Doku-Webseite. Inhalt: docs/en (Startsprache) und docs/de, gleiche Dateinamen in beiden Sprachen.
// Bauen: cd docs && npm ci && npm run build. Veröffentlicht wird über .github/workflows/docs.yml.
import { readFileSync } from 'node:fs'
import { posix, resolve } from 'node:path'
import { defineConfig, type DefaultTheme } from 'vitepress'

const DOCS = resolve(import.meta.dirname, '..')
const REPO = 'https://github.com/Naetschie/tablet-deck'
const icon = 'data:image/svg+xml,' + encodeURIComponent(readFileSync(resolve(DOCS, '../web/pc/icon.svg'), 'utf8'))

// Reihenfolge der Seiten; der Name kommt aus der Überschrift der Seite
const GROUPS: [de: string, en: string, pages: string[]][] = [
  ['Loslegen', 'Get started', ['start/install', 'start/first-steps']],
  ['Einrichten', 'Set up', ['setup/companion', 'setup/wifi', 'setup/more-devices', 'setup/color-scheme', 'setup/light-mode',
    'setup/sensor-helper', 'setup/second-screen', 'setup/home-screen', 'setup/sleep']],
  ['Benutzen', 'Use', ['use/bar', 'use/touchpad-sound', 'use/maps', 'use/web', 'use/pc-stats', 'use/pc-window', 'use/ai']],
  ['Im Spiel', 'In the game', ['games/game-view', 'games/layout', 'games/notes', 'games/quests', 'games/recipes', 'games/chests',
    'games/macros', 'games/saves']],
  ['Mit Freunden teilen', 'Share with friends', ['coop/start', 'coop/play', 'coop/server']],
  ['Tasten-Panels', 'Button panels', ['panels/button-panels', 'panels/editor', 'panels/generate']],
  ['Star Citizen', 'Star Citizen', ['star-citizen/setup', 'star-citizen/cockpit-live', 'star-citizen/phone', 'star-citizen/map',
    'star-citizen/extras', 'star-citizen/key-bindings', 'star-citizen/ship-colors', 'star-citizen/head-tracking']],
  ['Pflege und Hilfe', 'Maintenance and help', ['setup/troubleshooting', 'use/report-problem', 'setup/update', 'setup/hub', 'setup/uninstall']],
  ['Nachschlagen', 'Reference', ['reference/config', 'reference/files', 'reference/ports', 'reference/install-script', 'reference/sensors',
    'reference/dashboards', 'reference/telemetry']],
  ['Hintergrund', 'Background', ['background/privacy', 'background/how-it-works', 'background/cockpit-live', 'background/lenovo',
    'background/development']],
]
const title = (file: string) => readFileSync(resolve(DOCS, file), 'utf8').match(/^# (.+)$/m)![1].replace(/`/g, '')
const sidebar = (lang: 'de' | 'en'): DefaultTheme.SidebarItem[] => GROUPS.map(([de, en, pages], i) => ({
  text: lang === 'de' ? de : en,
  collapsed: i > 4,
  items: pages.map(p => ({ text: title(`${lang}/${p}.md`), link: (lang === 'de' ? '/de/' : '/') + p })),
}))

// Sprungmarken wie auf GitHub, damit dieselben Links hier und dort funktionieren (Umlaute bleiben)
const slugify = (s: string) => s.trim().toLowerCase().replace(/[^\p{L}\p{N}\p{M}_\- ]/gu, '').replace(/ /g, '-')

export default defineConfig({
  title: 'Tablet Deck',
  base: '/tablet-deck/',
  head: [['link', { rel: 'icon', href: icon }], ['meta', { name: 'theme-color', content: '#0E1114' }]],
  srcExclude: ['*.md', 'beispiele/**', 'bilder/**'],     // alte Wegweiser und lokale Notizen gehören nicht auf die Seite
  rewrites: { 'en/:rest*': ':rest*' },
  sitemap: { hostname: 'https://naetschie.github.io/tablet-deck/' },
  markdown: {
    anchor: { slugify },
    toc: { slugify },
    image: { lazyLoading: true },
    config(md) {
      // Links aus docs/ heraus zeigen auf GitHub
      md.core.ruler.push('repo-links', state => {
        const file = (state.env.realPath ?? state.env.path ?? '').replace(/\\/g, '/')
        const rel = posix.relative(DOCS.replace(/\\/g, '/'), file)
        for (const block of state.tokens) for (const t of block.children ?? []) {
          const href = t.type === 'link_open' ? t.attrGet('href') : null
          if (!href?.startsWith('../')) continue
          const target = posix.join('docs', posix.dirname(rel), href)
          if (!target.startsWith('docs/')) t.attrSet('href', `${REPO}/blob/main/${target}`)
        }
      })
    },
  },
  themeConfig: {
    logo: { src: icon, alt: '' },
    socialLinks: [{ icon: 'github', link: REPO }],
    search: {
      provider: 'local',
      options: {
        locales: {
          de: {
            translations: {
              button: { buttonText: 'Suchen', buttonAriaLabel: 'Suchen' },
              modal: {
                displayDetails: 'Ausführliche Liste', resetButtonTitle: 'Suche leeren', backButtonTitle: 'Suche schließen',
                noResultsText: 'Nichts gefunden für',
                footer: { selectText: 'öffnen', navigateText: 'wechseln', closeText: 'schließen' },
              },
            },
          },
        },
      },
    },
  },
  locales: {
    root: {
      label: 'English', lang: 'en',
      description: 'An Android tablet as a control panel for your Windows PC: game panels, maps, touchpad, sound and PC stats.',
      themeConfig: {
        sidebar: sidebar('en'),
        nav: [{ text: 'Install', link: '/start/install' }, { text: 'Star Citizen', link: '/star-citizen/setup' },
          { text: 'Changes', link: `${REPO}/blob/main/CHANGELOG.en.md` }],
        outline: { level: [2, 3] },
        editLink: { pattern: `${REPO}/edit/main/docs/:path`, text: 'Edit this page on GitHub' },
      },
    },
    de: {
      label: 'Deutsch', lang: 'de',
      description: 'Ein Android-Tablet als Bedienfeld für deinen Windows-PC: Spiel-Panels, Karten, Touchpad, Ton und PC-Werte.',
      themeConfig: {
        sidebar: sidebar('de'),
        nav: [{ text: 'Installieren', link: '/de/start/install' }, { text: 'Star Citizen', link: '/de/star-citizen/setup' },
          { text: 'Änderungen', link: `${REPO}/blob/main/CHANGELOG.md` }],
        outline: { level: [2, 3], label: 'Auf dieser Seite' },
        editLink: { pattern: `${REPO}/edit/main/docs/:path`, text: 'Diese Seite auf GitHub bearbeiten' },
        docFooter: { prev: 'Zurück', next: 'Weiter' },
        darkModeSwitchLabel: 'Aussehen', lightModeSwitchTitle: 'Helles Aussehen', darkModeSwitchTitle: 'Dunkles Aussehen',
        sidebarMenuLabel: 'Inhalt', returnToTopLabel: 'Nach oben', langMenuLabel: 'Sprache wechseln', skipToContentLabel: 'Zum Inhalt springen',
        notFound: { title: 'Seite nicht gefunden', quote: 'Diese Seite gibt es nicht oder nicht mehr. Die Suche oben hilft weiter.',
          linkLabel: 'Zur Startseite', linkText: 'Zur Startseite' },
      },
    },
  },
})
