# Security and privacy

Use the GitHub Security tab to submit a private vulnerability report if private reporting is available. Otherwise open a minimal issue requesting a private contact channel. Keep exploit details, tokens, recordings and personal settings out of public issues. Include the affected commit, package versions, whether Harbor was active, expected behavior and a safe reproduction using an isolated account.

## Boundaries

- Read installer changes before running them. Install as your normal user. The optional package step uses sudo for a full Arch upgrade. Test lock, unlock and suspend before relying on this setup.
- Treat your own application groups, Hyprland files and local checkpoints as executable configuration. Review shared JSON first. Import only through the profile or pack UI. Never replace your settings directory with an untrusted archive.
- Keep the entire TIDE configuration directory private. It may include absolute paths, saved groups, music history, notes and service preferences. Checkpoints deliberately retain older values. Delete obsolete copies separately.
- Mission Control and Harbor previews expose visible content to anyone watching or sharing your desktop. Disable live previews before sharing. TIDE privacy mode limits TIDE features, with no control over other programs or screen-sharing software.
- OCR copies selected pixels to a local recognizer. Review the resulting text before submitting it. The optional assistant calls your Ollama service. A model name filter cannot guarantee offline operation. Check your server and provider configuration before sending sensitive text. TIDE does not execute model responses.
- Microphone and desktop audio recording are separate, explicit choices. Check the selected source first. Get permission from everyone whose conversation may be recorded. Protect exported files.
- This preview has no signed update service. Use a trusted checkout. Third-party tools, artwork and packs have separate authors and policies.
