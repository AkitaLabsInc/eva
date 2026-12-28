import type { StatusResponse } from "@/lib/api";
import { MemoryPressureBanner } from "@/components/MemoryPressureBanner";
import { MultiplexStandaloneBanner } from "@/components/MultiplexStandaloneBanner";
import { ProfileScopeBanner } from "@/components/ProfileScopeBanner";

export function ShellNotices({ status }: { status: StatusResponse | null }) {
  return (
    <>
      <ProfileScopeBanner />
      <MemoryPressureBanner status={status} />
      <MultiplexStandaloneBanner status={status} />
    </>
  );
}
