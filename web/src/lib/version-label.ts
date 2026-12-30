/** Decorate a release version with `v`, but leave unknown and tagless-checkout `git.<sha>`
 *  identities bare (mirrors `hermes_cli.version_info.version_label`). */
export function versionLabel(
  version?: string | null,
  displayVersion?: string | null,
): string {
  const value = displayVersion || version;

  if (!value || value === "unknown") {
    return "unknown";
  }

  return value.startsWith("git.") || value.startsWith("v") ? value : `v${value}`;
}
