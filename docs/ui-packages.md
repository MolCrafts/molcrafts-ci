# Dashboard UI packages

The React dashboard imports its Fluent controls, icons and styles directly from
Microsoft Fluent UI. The pinned versions are `@fluentui/react-components`
9.75.3 and `@fluentui/react-icons` 2.0.347. The dashboard owns its layout
and its teal brand ramp in `site/src/styles/brand.ts`. One color-mode
preference selects the theme for the document body, root provider, drawers
and chart chrome. The document stylesheet reads Fluent variables and resets
browser typography and spacing defaults (C3.7).

## Vendored packages

The four 0.2.0-alpha.0 tarballs come from `release-artifacts/packages/` in
`molcrafts-ui`. The manifest records the repository, base commit `b631552`,
state `uncommitted-working-tree`, and each package’s name, filename, version
and SHA-256 from the producer’s `SHA256SUMS`. [Provenance manifest](../site/vendor/ui/provenance.json)

| Package | Role |
| --- | --- |
| `@molcrafts/ui` | Renders dashboard errors through the shared `@molcrafts/ui/react-error` entry |
| `@molcrafts/ui-vega` | Chart rendering and theme integration |
| `@molcrafts/ui-vega-lite` | Compiles the dashboard's trend specifications for Vega |
| `@molcrafts/ui-conformance` | Development command that checks the dashboard against the Fluent UI constitution |

The site installs these archives as local `file:` dependencies. Both chart
packages use the dashboard's Fluent installation through their peer dependencies.

## Replacing the artifacts

1. Copy the four matching producer archives into `site/vendor/ui` and remove the superseded archives.
2. Record the producer's working-tree state, base revision, versions, filenames and SHA-256 hashes from the producer’s `SHA256SUMS` in the manifest. Update the artifact verifier's expected release and revision along with the dependency paths.
3. From `site`, run `npm install --package-lock-only ./vendor/ui/*.tgz` to refresh the lockfile even when the filenames and versions are unchanged. Run `npm ci` and `npm run verify:ui`. The verifier checks archive contents, licensing, hashes, lockfile integrity and installed code.
4. Run `molci check site browser` at the repository root. The site gate includes Biome formatting and lint, Knip dependency and export checks, static conformance, type checking, unit tests and the build. Browser tests exercise the dashboard with Chromium. The server address is defined in `site/server-address.ts`. Set `MOLCI_SITE_HOST` or `MOLCI_SITE_PORT` to override either value.
