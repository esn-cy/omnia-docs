# Omnia Docs - Deploy Pages (`esn-cy/omnia-docs/deploy`)

Configures GitHub Pages and deploys the `github-pages` artefact uploaded by `esn-cy/omnia-docs@v1`.

Running deployment in a dedicated job (`needs: [build]`) with `cancel-in-progress: false` avoids artefact propagation
and mid-flight cancellation race conditions.

## Usage

```yaml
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
      - uses: esn-cy/omnia-docs@v1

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

| Input             | Default               | Description                                                       |
|:------------------|:----------------------|:------------------------------------------------------------------|
| `artifact_name`   | `github-pages`        | Name of the GitHub Pages artefact to deploy.                      |
| `configure_pages` | `true`                | Whether to run `actions/configure-pages` before deploying.        |
| `timeout`         | `600000`              | Time in milliseconds after which to cancel the deployment.        |
| `token`           | `${{ github.token }}` | GitHub token used to configure and deploy GitHub Pages.           |

## Outputs

| Output     | Description                   |
|:-----------|:------------------------------|
| `page_url` | Deployed GitHub Pages URL.    |
