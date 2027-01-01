# Omnia Docs — Generate Hub (`esn-cy/omnia-docs/hub`)

Scans public repositories in a GitHub organisation that have GitHub Pages enabled and a `docs/zensical.toml` file,
fetches each project's metadata and `assets/images/logo.svg`, and generates a Zensical card-directory landing page.

## Usage

Run `esn-cy/omnia-docs/hub@v1` before `esn-cy/omnia-docs@v1` (with `clone_wiki: false`):

```yaml
name: Deploy Documentation Hub

on:
  push:
    branches: [ main ]
  schedule:
    - cron: "0 4 * * *"
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0

      - uses: esn-cy/omnia-docs/hub@v1
        with:
          domain: docs.example.org

      - uses: esn-cy/omnia-docs@v1
        with:
          clone_wiki: false

  deploy:
    needs: [build]
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deploy.outputs.page_url }}
    steps:
      - id: deploy
        uses: esn-cy/omnia-docs/deploy@v1
```

## Inputs

| Input      | Default                                                               | Description                                                                         |
|:-----------|:----------------------------------------------------------------------|:------------------------------------------------------------------------------------|
| `org`      | `""`                                                                  | GitHub organisation to scan (defaults to repository owner).                         |
| `domain`   | `""`                                                                  | Root docs domain for fallback project URLs (defaults to `<org>.github.io`).         |
| `docs_dir` | `docs`                                                                | Directory containing `zensical.toml` where the hub Markdown and logos are written.  |
| `output`   | `.wiki/Home.md`                                                       | Output Markdown path relative to `docs_dir`.                                        |
| `title`    | `Documentation Hub`                                                   | Page heading for the generated hub.                                                 |
| `intro`    | `Browse documentation and API references for all published projects.` | Introductory paragraph for the generated hub.                                       |
| `token`    | `${{ github.token }}`                                                 | GitHub token used to query the GitHub API.                                          |

## Outputs

| Output        | Description                                                       |
|:--------------|:------------------------------------------------------------------|
| `output_file` | Path to the generated hub Markdown file (`<docs_dir>/<output>`).  |
