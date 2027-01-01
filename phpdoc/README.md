# Omnia Docs - Build PHPDoc (`esn-cy/omnia-docs/phpdoc`)

Sets up PHP with the required extensions, runs [phpDocumentor](https://phpdoc.org/) using `phpdoc.dist.xml`, and
uploads the generated HTML API documentation as a workflow artefact ready to be consumed by `esn-cy/omnia-docs@v1`.

## Usage

Place a `phpdoc.dist.xml` in your `docs/` directory (configured to output HTML to `site/api`):

```yaml
jobs:
  build-phpdoc:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: esn-cy/omnia-docs/phpdoc@v1

  build:
    needs: [build-phpdoc]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - uses: esn-cy/omnia-docs@v1
        with:
          api_engine: phpdoc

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

| Input             | Default                                   | Description                                                     |
|:------------------|:------------------------------------------|:----------------------------------------------------------------|
| `docs_dir`        | `docs`                                    | Directory containing `phpdoc.dist.xml`.                         |
| `php_version`     | `8.3`                                     | PHP version to install.                                         |
| `extensions`      | `dom, iconv, mbstring, xml, intl, fileinfo` | Comma-separated PHP extensions for `shivammathur/setup-php`.  |
| `output_dir`      | `docs/site/api`                           | Path where phpDocumentor writes its HTML output.                |
| `artifact_name`   | `phpdoc-api`                              | Artefact name to upload when `upload_artifact` is `true`.       |
| `upload_artifact` | `true`                                    | Whether to upload `output_dir` as a workflow artefact.          |
| `retention_days`  | `1`                                       | Artefact retention period in days.                              |
| `args`            | `""`                                      | Optional extra CLI arguments passed to `phpdoc.phar`.           |
| `apply_theme`     | `true`                                    | Stage the shared Omnia Docs PHPDoc template (skipped if `.phpdoc/template` exists). |
| `has_coverage`    | `true`                                    | Include a Coverage link in the PHPDoc top navigation bar.       |

## Outputs

| Output          | Description                               |
|:----------------|:------------------------------------------|
| `artifact_name` | Name of the uploaded PHPDoc artefact.     |
| `output_dir`    | Path to the generated PHPDoc HTML output. |
