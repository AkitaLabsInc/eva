import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Codicon } from '@/components/ui/codicon'
import { useI18n } from '@/i18n'
import { openExternalLink } from '@/lib/external-link'
import { PLUGIN_DEVELOPER_DOCS_URL, SKILLS_DEVELOPER_DOCS_URL, SUBMIT_MOD_URL } from '@/lib/plugin-catalog'

import type { CatalogKind } from './catalog-data'

/** One banner for every catalog. The artwork, copy and docs links are shared; the page supplies its own management actions. */
export function CatalogDeveloper({ kind, actions }: { kind: CatalogKind; actions?: ReactNode }) {
  const { t } = useI18n()
  const d = t.catalog.developer

  return (
    <section data-catalog-section="developer">
      <div className="catalog-developer">
        <div aria-hidden className="catalog-developer-art" />
        <div className="catalog-developer-content">
          <div className="catalog-developer-label">{d.heading}</div>
          <h2>{d.title}</h2>
          <p className="text-sm text-(--ui-text-secondary)">{d.pitch}<br />{d.pitchFollowUp}</p>
          <div className="catalog-developer-ctas">
            <Button onClick={() => void openExternalLink(SUBMIT_MOD_URL)} size="sm" variant="default">
              {d.submit}<Codicon name="arrow-up-right" />
            </Button>
            <Button onClick={() => void openExternalLink(kind === 'plugins' ? PLUGIN_DEVELOPER_DOCS_URL : SKILLS_DEVELOPER_DOCS_URL)} size="sm" variant="secondary">
              {d.docs}<Codicon name="arrow-up-right" />
            </Button>
          </div>
        </div>
      </div>
      {actions && <div className="catalog-developer-management">{actions}</div>}
    </section>
  )
}
