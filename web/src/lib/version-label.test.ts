import { describe, expect, it } from "vitest";

import { versionLabel } from "./version-label";

describe("versionLabel", () => {
  it("prefixes a release version with v", () => {
    expect(versionLabel("1.2.3")).toBe("v1.2.3");
    expect(versionLabel("1.2.3", "1.2.3+4")).toBe("v1.2.3+4");
  });

  it("leaves a tagless checkout's git identity bare", () => {
    expect(versionLabel("unknown", "git.dd7a06c")).toBe("git.dd7a06c");
  });

  it("never renders vunknown when no identity is known", () => {
    expect(versionLabel("unknown")).toBe("unknown");
    expect(versionLabel(undefined)).toBe("unknown");
    expect(versionLabel("v1.2.3")).toBe("v1.2.3");
  });
});
