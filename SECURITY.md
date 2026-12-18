# Security

**Report privately.** Please do not open a public issue for a security problem. Use GitHub's private reporting: the repository's **Security** tab, then **Report a vulnerability**.

**Never commit keys.** API keys and database URLs belong only in `backend/.env` (git-ignored) or your host's secret settings. A key that was ever committed or shared must be revoked at the provider.

The app has no sign-in. Do not expose a server holding your keys to the public internet.
