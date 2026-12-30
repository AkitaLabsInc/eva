import { Typography } from "@nous-research/ui/ui/components/typography/index";
import type { StatusResponse } from "@/lib/api";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils";
import { versionLabel } from "@/lib/version-label";
import { PluginSlot } from "@/plugins";

export function SidebarFooter({ status }: SidebarFooterProps) {
  const { t } = useI18n();
  return (
    <div
      className={cn(
        "flex shrink-0 items-center justify-between gap-2",
        "px-5 py-2.5",
        "border-t border-current/10",
      )}
    >
      <PluginSlot
        name="footer-left"
        fallback={
          <Typography
            className="font-mono-ui text-xs tabular-nums tracking-[0.08em] text-text-tertiary lowercase"
          >
            {status ? versionLabel(status.version, status.display_version) : "—"}
          </Typography>
        }
      />

      <PluginSlot
        name="footer-right"
        fallback={
          <Typography className="font-mono-ui text-xs text-muted-foreground">{t.app.brand}</Typography>
        }
      />
    </div>
  );
}

interface SidebarFooterProps {
  status: StatusResponse | null;
}
