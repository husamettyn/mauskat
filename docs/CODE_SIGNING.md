# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

> Status: not active yet. Until the application is accepted, Windows downloads from GitHub are unsigned.

- **Who:** author, reviewer and approver is [@husamettyn](https://github.com/husamettyn). Everyone else contributes through pull requests, and each one is reviewed before it is merged.
- **What:** only `Pounceling.exe`, built by [`package.yml`](../.github/workflows/package.yml) from a tagged commit of this repository. Qt and Python libraries inside the package keep the signatures of their own publishers.
- **When:** every signing request is approved by hand.
- **Privacy:** this program does not transfer any information to other systems. See [PRIVACY.md](PRIVACY.md).

## Check a download yourself

Every release lists `SHA256SUMS.txt` and carries a signed statement of the commit and workflow that built it:

```bash
gh attestation verify Pounceling-Windows-x64.zip --repo husamettyn/pounceling
```

## Switching signing on (maintainer)

The workflow already contains every step. Each one starts as soon as its values exist under **Settings > Secrets and variables > Actions**.

| Route | Cost | Values |
|---|---|---|
| **Microsoft Store**, no Windows warning at all | Free for individuals | Variables `STORE_NAME`, `STORE_PUBLISHER`, `STORE_PUBLISHER_NAME` from Partner Center > Product identity |
| **SignPath Foundation**, for the download on GitHub | Free for open source | Variable `SIGNPATH_ORGANIZATION_ID`, secret `SIGNPATH_API_TOKEN` |
| **Apple Developer ID** and notarization | 99 USD a year | Variable `MAC_SIGN_IDENTITY`, secrets `MAC_CERTIFICATE_P12` (base64), `MAC_CERTIFICATE_PASSWORD`, `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_APP_PASSWORD` |

**Microsoft Store.** Register at [storedeveloper.microsoft.com](https://storedeveloper.microsoft.com) as an individual (ID card and a selfie), reserve the name, copy the three values, run the `package` workflow and upload the `store-package` artifact. Microsoft signs it after certification.

**SignPath.** Needs a public repository with a first unsigned release and two-factor login on GitHub. Apply at [signpath.org](https://signpath.org). After acceptance create the project `pounceling` with the policy `release-signing`, paste [`.signpath/artifact-configuration.xml`](../.signpath/artifact-configuration.xml), and remove the status note above. New certificates can still show a SmartScreen warning until enough people have downloaded the file.

**Apple.** Export the *Developer ID Application* certificate as `.p12`. Without it the app is signed ad hoc: it runs, but macOS asks for confirmation in System Settings > Privacy & Security the first time.
