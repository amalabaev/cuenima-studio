# Privacy and vulnerability reports

Use a trusted local checkout, a separate working directory and a local Python environment. Review launchers and model sources before installation. Only load models, prompts and scene files from trusted sources. Never commit personal voice profiles, recordings, transcripts, tokens, absolute paths or runtime caches. A Git ignore rule cannot protect changes to an already tracked file. Inspect the staged diff.

Use authorized voices and fictional examples. Tell listeners when they hear synthesis. Avoid public uploads of raw audio and full logs. Keep local services on loopback and treat session URLs like credentials.

For sensitive issues use the repository's private **Report a vulnerability** option if enabled. If it is unavailable, ask for a private channel using a general issue without technical details. Provide the affected revision, platform, impact and a minimal synthetic example privately. There is no guaranteed response time for this experimental alpha.

**En français** — Retire les chemins privés, les voix et les liens de session de tes rapports. Pour un problème de sécurité, utilise le signalement privé du dépôt s’il est activé. À défaut, demande un canal privé sans exposer le problème.
