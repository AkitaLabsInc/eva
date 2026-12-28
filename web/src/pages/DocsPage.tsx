import { useLayoutEffect } from "react";
import { ArrowUpRight, ExternalLink } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePageHeader } from "@/contexts/usePageHeader";
import { cn } from "@/lib/utils";
import { PluginSlot } from "@/plugins";

const DOCS_ROOT = "https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/";
const EVA_DOCS_URL = DOCS_ROOT + "index.mdx";

const DS_BUTTON_OUTLINED_LINK_CN = cn(
  "group relative inline-grid grid-cols-[auto_1fr_auto] items-center",
  "px-[.9em_.75em] py-[1.25em] gap-2",
  "leading-0 font-bold tracking-[0.2em] uppercase",
  "text-midground bg-transparent shadow-midground",
  "shadow-[inset_-1px_-1px_0_0_#00000080,inset_1px_1px_0_0_#ffffff80]",
);

export default function DocsPage() {
  const { t } = useI18n();
  const { setEnd } = usePageHeader();
  const { nav } = t.app;
  const guides = [
    [nav.chat, "eva", "getting-started/quickstart.mdx"],
    [nav.config, "eva setup", "user-guide/configuration.mdx"],
    [nav.models, "eva model", "integrations/providers.md"],
    [nav.profiles, "eva profile", "user-guide/profiles.md"],
    [nav.skills, "eva skills", "user-guide/features/skills.md"],
    [nav.plugins, "eva plugins", "user-guide/features/plugin-catalog.md"],
    [nav.cron, "eva cron", "user-guide/features/cron.md"],
    [nav.logs, "eva logs", "reference/cli-commands.md"],
  ];

  useLayoutEffect(() => {
    setEnd(
      <a
        href={EVA_DOCS_URL}
        target="_blank"
        rel="noopener noreferrer"
        className={DS_BUTTON_OUTLINED_LINK_CN}
      >
        <ExternalLink className="size-3.5" />
        {t.app.openDocumentation}
      </a>,
    );
    return () => {
      setEnd(null);
    };
  }, [setEnd, t]);

  return (
    <div
      className={cn(
        "flex min-h-0 w-full min-w-0 flex-1 flex-col",
        "pt-1 sm:pt-2",
      )}
    >
      <PluginSlot name="docs:top" />
      <section className="mx-auto w-full max-w-3xl overflow-auto px-4 py-8">
        <h1 className="mb-6 text-xl font-semibold">Eva · {nav.documentation}</h1>
        <div className="grid gap-3 sm:grid-cols-2">
          {guides.map(([label, command, path]) => (
            <a
              key={path}
              href={DOCS_ROOT + path}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center justify-between rounded-lg border border-current/15 p-4 hover:bg-midground/10 focus-visible:outline"
            >
              <span className="flex flex-col gap-1">
                <strong>{label}</strong>
                <code className="text-sm text-midground">{command}</code>
              </span>
              <ArrowUpRight className="size-4" aria-hidden />
            </a>
          ))}
        </div>
      </section>
      <PluginSlot name="docs:bottom" />
    </div>
  );
}
