# Optional Skills

Eva Market includes optional skills you can enable individually.

These skills ship with the Eva repository but are not copied to
`~/.eva/skills/` during setup. They are discoverable via the Skills Hub:

```bash
eva skills browse               # browse all skills, official shown first
eva skills browse --source official  # browse only official optional skills
eva skills search <query>       # finds optional skills labeled "official"
eva skills install <identifier> # copies to ~/.eva/skills/ and activates
```

## Why optional?

Some skills are useful but not broadly needed by every user:

- **Niche integrations** — specific paid services, specialized tools
- **Experimental features** — promising but not yet proven
- **Heavyweight dependencies** — require significant setup (API keys, installs)

By keeping them optional, we keep the default skill set lean while still
providing curated, tested, official skills for users who want them.
