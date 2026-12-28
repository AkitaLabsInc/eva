import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';
import { navigationLabel } from './navigation-data';
import { localizedHref, publicHref, type Locale } from './urls';

export function layoutOptions(locale: Locale): BaseLayoutProps {
  return {
    nav: {
      url: localizedHref('/', locale),
      title: <><img src={publicHref('/img/logo.png')} alt="" width={28} height={28} /><span>Eva</span></>,
    },
    githubUrl: 'https://github.com/sh4un-dot-com/hermes-agent',
    links: [
      { text: navigationLabel('Docs', locale), url: localizedHref('/', locale) },
      { text: navigationLabel('Skills', locale), url: localizedHref('/user-guide/features/skills', locale) },
      { text: navigationLabel('Plugins', locale), url: localizedHref('/developer-guide/plugins', locale) },
      { text: navigationLabel('Download', locale), url: localizedHref('/getting-started/installation', locale) },
    ],
    themeSwitch: { enabled: true },
  };
}
