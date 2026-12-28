import { RowButton } from '@/components/ui/row-button'
import { useI18n } from '@/i18n'
import { Check, ChevronRight, Globe, Terminal } from '@/lib/icons'
import { PROVIDER_DISPLAY_NAMES } from '@/lib/model-status-label'
import type { OAuthProvider } from '@/types/hermes'

// Titles live in PROVIDER_DISPLAY_NAMES (shared with the model pill); this is
// only the featured order. Both Anthropic entries sit at the bottom: the API-key
// path first, then the subscription OAuth path (only works with extra usage credits).
const PROVIDER_ORDER: Record<string, number> = {
  'openai-codex': 1,
  'minimax-oauth': 2,
  'qwen-oauth': 3,
  'xai-oauth': 4,
  anthropic: 5,
  'claude-code': 6
}

export const providerTitle = (p: OAuthProvider) => PROVIDER_DISPLAY_NAMES[p.id] ?? p.name
const orderOf = (p: OAuthProvider) => PROVIDER_ORDER[p.id] ?? 99

export const sortProviders = (providers: OAuthProvider[]) =>
  providers.filter(p => !['nous', 'nous-api'].includes(p.id)).sort((a, b) => orderOf(a) - orderOf(b) || a.name.localeCompare(b.name))

// The free tier is an identity without an account: never "Connected", never the account's name.
function FreeTierTag() {
  const { t } = useI18n()

  return (
    <span className="inline-flex items-center gap-1 bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
      {t.onboarding.freeTier}
    </span>
  )
}

function ConnectedTag() {
  const { t } = useI18n()

  return (
    <span className="inline-flex items-center gap-1 bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
      <Check className="size-3" />
      {t.onboarding.connected}
    </span>
  )
}

const PROVIDER_ROW_CLASS =
  'group flex w-full items-center justify-between gap-3 rounded-[6px] px-3 py-2.5 text-left transition-colors hover:bg-(--ui-control-hover-background)'

export function KeyProviderRow({ onClick, pitch, title }: { onClick: () => void; pitch: string; title: string }) {
  return (
    <RowButton className={PROVIDER_ROW_CLASS} onClick={onClick}>
      <div className="min-w-0">
        <span className="text-[length:var(--conversation-text-font-size)] font-semibold">{title}</span>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">{pitch}</p>
      </div>
      <ChevronRight className="size-4 text-muted-foreground transition group-hover:text-foreground" />
    </RowButton>
  )
}

export function FireworksProviderRow({ onClick }: { onClick: () => void }) {
  const { t } = useI18n()

  return <KeyProviderRow onClick={onClick} pitch={t.onboarding.fireworksPitch} title="Fireworks AI" />
}

/** Onboarding row for the managed local runtime: no account, no key — the
 *  destination is the Local Models pane where install/download live. */
export function LocalModelsProviderRow({ onClick }: { onClick: () => void }) {
  const { t } = useI18n()

  return (
    <KeyProviderRow onClick={onClick} pitch={t.onboarding.localModelsPitch} title={t.onboarding.localModelsTitle} />
  )
}

export function OpenRouterProviderRow({ onClick }: { onClick: () => void }) {
  const { t } = useI18n()

  return (
    <button
      className="group flex w-full items-center justify-between gap-4 rounded-xl border border-primary/40 bg-primary/[0.07] px-4 py-3.5 outline-offset-2 focus-visible:outline-2 focus-visible:outline-primary text-left transition-colors hover:bg-primary/10"
      onClick={onClick}
      type="button"
    >
      <Globe className="size-5 shrink-0 text-primary" />
      <div className="min-w-0 grow">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[length:var(--conversation-text-font-size)] font-semibold">OpenRouter</span>
          <span className="rounded-full bg-primary px-2 py-0.5 text-[0.64rem] font-semibold uppercase tracking-[0.16em] text-primary-foreground">
            {t.onboarding.recommended}
          </span>
        </div>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">{t.onboarding.openRouterPitch}</p>
      </div>
      <ChevronRight className="size-4 shrink-0 text-primary transition group-hover:translate-x-0.5" />
    </button>
  )
}

export function OllamaProviderRow({ onClick }: { onClick: () => void }) {
  const { t } = useI18n()

  return (
    <button
      className="group flex w-full items-center gap-4 rounded-xl border border-current/15 bg-background/40 px-4 py-3.5 text-left outline-offset-2 transition-colors hover:border-primary/40 hover:bg-primary/[0.06] focus-visible:outline-2 focus-visible:outline-primary"
      onClick={onClick}
      type="button"
    >
      <Terminal className="size-5 shrink-0 text-primary" />
      <div className="min-w-0 grow">
        <span className="text-[length:var(--conversation-text-font-size)] font-semibold">Ollama</span>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">{t.onboarding.ollamaPitch}</p>
      </div>
      <ChevronRight className="size-4 shrink-0 text-primary transition group-hover:translate-x-0.5" />
    </button>
  )
}

/** Signed-in account email for a provider row, from the status the backend
 *  reports. Falls back to an email-shaped source label. */
/** Signed in: a token that is no free-tier identity, and for an external CLI a login that is actually there. */
export function providerSignedIn(provider: Pick<OAuthProvider, 'status'>): boolean {
  const status = provider.status

  return Boolean(status?.logged_in) && status?.free_tier !== true && status?.auth_verified !== false
}

export function connectedAccountEmail(provider: Pick<OAuthProvider, 'status'>): null | string {
  const direct = provider.status?.email?.trim() || provider.status?.account_email?.trim()

  if (direct) {
    return direct
  }

  const label = provider.status?.source_label?.trim()

  return label && label.includes('@') ? label : null
}

export function ProviderRow({
  onSelect,
  provider
}: {
  onSelect: (provider: OAuthProvider) => void
  provider: OAuthProvider
}) {
  const { t } = useI18n()
  const freeTier = provider.status?.free_tier === true
  const loggedIn = providerSignedIn(provider)
  const Trail = provider.flow === 'external' && !provider.cli_login ? Terminal : ChevronRight
  const email = connectedAccountEmail(provider)

  return (
    <RowButton className={PROVIDER_ROW_CLASS} onClick={() => onSelect(provider)}>
      <Globe className="size-5 shrink-0 text-primary" />
      <div className="min-w-0 grow">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[length:var(--conversation-text-font-size)] font-semibold">
            {freeTier
              ? t.freeTier.providerRowTitle
              : !loggedIn && provider.sign_in_label
                ? provider.sign_in_label
                : providerTitle(provider)}
          </span>
          {freeTier ? <FreeTierTag /> : loggedIn ? <ConnectedTag /> : null}
        </div>
        {loggedIn && email ? <p className="mt-0.5 truncate text-xs font-medium text-foreground/85">{email}</p> : null}
        <p className="mt-1 text-xs leading-5 text-muted-foreground">
          {(loggedIn && provider.subtitle) ||
            (provider.cli_login ? t.onboarding.cliSignIn.rowSubtitle : t.onboarding.flowSubtitles[provider.flow])}
        </p>
      </div>
      <Trail className="size-4 text-muted-foreground transition group-hover:text-foreground" />
    </RowButton>
  )
}
