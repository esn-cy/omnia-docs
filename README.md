<!--suppress HtmlDeprecatedAttribute -->
<h1 align="center">
    <img src="./assets/images/logo.svg" width="200" alt="Omnia Logo"/><br>
    Omnia Docs
</h1>

**Omnia Docs** (`esn-cy/omnia-docs`) is the centralised documentation pipeline for ESN Cyprus repositories. It provides
a reusable GitHub Actions workflow, shared Zensical theme defaults, a GitHub Wiki preprocessor, and an automated
documentation hub generator for PHP/Drupal, Kotlin Multiplatform, and Wiki-only projects.

All project documentation is published under `https://docs.esncy.org/<repo-name>/` via GitHub Pages, with the root hub
hosted at [docs.esncy.org](https://docs.esncy.org/).

## Components

* **Reusable Deploy Workflow ([docs-deploy.yml](.github/workflows/docs-deploy.yml))**: Clones the caller repository's
  GitHub Wiki, merges shared Zensical defaults, builds the static site, optionally generates API references (PHPDoc or
  Dokka), and deploys to GitHub Pages.
* **Wiki Preprocessor ([prepare_wiki.py](scripts/prepare_wiki.py))**: Converts GitHub Wiki Markdown, `_Sidebar.md`,
  relative links, and invisible `<!-- api-ref -->` blocks into a Zensical-ready site while automatically falling back to
  the default Omnia logo if a project does not supply its own.
* **Hub Generator ([generate_hub.py](scripts/generate_hub.py))**: Scans public organisation repositories with GitHub
  Pages enabled and a `docs/zensical.toml` file, fetches each project's metadata and logo (`assets/images/logo.svg`),
  and builds a clean card directory for the root hub at `docs.esncy.org`.
* **Shared Theme Defaults ([zensical.base.toml](templates/zensical.base.toml))**: Applies consistent Omnia branding,
  typography (`Lato` + `JetBrains Mono`), light/dark colour palettes, and Markdown extensions unless overridden by the
  caller repository.

## Usage in a Project Repository

### 1. Add a minimal `docs/zensical.toml`

Shared theme settings, palettes, and extensions from `templates/zensical.base.toml` are merged automatically:

```toml
[project]
site_url = "https://docs.esncy.org/omnia-kmp/"
site_name = "Omnia KMP Library Documentation"
site_description = "Documentation and API reference for Omnia KMP Library."
site_author = "ESN Cyprus"
copyright = "Copyright &copy; 2026 ESN Cyprus"
repo_url = "https://github.com/esn-cy/omnia-kmp"
repo_name = "esn-cy/omnia-kmp"
```

> **Project Logo:** Place a square SVG logo at `assets/images/logo.svg` in your repository so it is used both in your
> site header and on the root documentation hub. If omitted, the default Omnia logo is used.

### 2. Add `.github/workflows/docs-deploy.yml`

**Kotlin Multiplatform + Dokka (`omnia-kmp`):**

```yaml
name: Deploy Documentation

on:
  push:
    branches: [ master ]
  gollum:
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

jobs:
  deploy:
    uses: esn-cy/omnia-docs/.github/workflows/docs-deploy.yml@master
    with:
      api_engine: dokka
      runner: macos-latest
```

**PHP + PHPDoc (`omnia`, `omnia-shop`):**

```yaml
jobs:
  deploy:
    uses: esn-cy/omnia-docs/.github/workflows/docs-deploy.yml@master
    with:
      api_engine: phpdoc
```

**Root Documentation Hub (`esn-cy/esn-cy.github.io`):**

Discovers all public organisation repositories with GitHub Pages enabled and a `docs/zensical.toml`, then generates the
landing page at `docs.esncy.org`:

```yaml
on:
  push:
    branches: [ master ]
  schedule:
    - cron: "0 4 * * *"
  workflow_dispatch:

jobs:
  deploy:
    uses: esn-cy/omnia-docs/.github/workflows/docs-deploy.yml@master
    with:
      generate_hub: true
      hub_domain: docs.esncy.org
```

## Workflow Inputs

| Input            | Default                         | Description                                                                               |
|:-----------------|:--------------------------------|:------------------------------------------------------------------------------------------|
| `api_engine`     | `none`                          | API reference generator: `none`, `phpdoc`, or `dokka`.                                    |
| `runner`         | `ubuntu-latest`                 | GitHub Actions runner (use `macos-latest` for KMP repos with iOS SwiftPM dependencies).   |
| `docs_dir`       | `docs`                          | Directory containing `zensical.toml` (and `phpdoc.dist.xml` for PHP).                     |
| `dokka_task`     | `:dokkaGeneratePublicationHtml` | Gradle Dokka HTML task when `api_engine` is `dokka`.                                      |
| `java_version`   | `11`                            | JDK version when `api_engine` is `dokka`.                                                 |
| `php_version`    | `8.3`                           | PHP version when `api_engine` is `phpdoc`.                                                |
| `python_version` | `3.13`                          | Python version for Zensical.                                                              |
| `pipeline_ref`   | `master`                          | Git ref of `esn-cy/omnia-docs` to use for shared scripts and templates.                   |
| `generate_hub`   | `false`                         | Generate the root org documentation hub index page.                                       |
| `hub_org`        | `""`                            | GitHub organization to scan when `generate_hub` is `true` (defaults to repository owner). |
| `hub_domain`     | `docs.esncy.org`                | Root docs domain used for fallback project URLs when `generate_hub` is `true`.            |

## Wiki `<!-- api-ref -->` Blocks

Invisible HTML comment blocks in Wiki pages remain hidden on GitHub Wiki and are expanded by `prepare_wiki.py` into
Zensical `API Reference` admonitions linking directly into the generated API docs:

**Dokka (`api_engine: dokka`):**

```markdown
<!-- api-ref
omnia-ui:org.esncy.omnia.library.ui.status.Status | Core status interface
omnia-auth:org.esncy.omnia.library.auth.TokenViewModel#startLogin | Starts a PKCE login flow
-->
```

**PHPDoc (`api_engine: phpdoc`):**

```markdown
<!-- api-ref
Drupal\omnia\Service\StripeService | Core Stripe wrapper
Drupal\omnia\Service\StripeService::createPaymentIntent() | Creates a PaymentIntent
-->
```
