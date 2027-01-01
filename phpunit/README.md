# Omnia Docs — Build PHPUnit Coverage (`esn-cy/omnia-docs/phpunit`)

Sets up PHP with a coverage driver (`xdebug` or `pcov`), caches and installs Composer dependencies, runs PHPUnit with
`--coverage-html`, and uploads the generated HTML coverage report as a workflow artefact ready to be consumed by
`esn-cy/omnia-docs@v1`.

## Usage

```yaml
jobs:
  build-phpdoc:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: esn-cy/omnia-docs/phpdoc@v1

  build-coverage:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: esn-cy/omnia-docs/phpunit@v1

  build:
    needs: [build-phpdoc, build-coverage]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - uses: esn-cy/omnia-docs@v1
        with:
          api_engine: phpdoc
          coverage_engine: phpunit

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

| Input             | Default                                                                      | Description                                                               |
|:------------------|:-----------------------------------------------------------------------------|:--------------------------------------------------------------------------|
| `php_version`     | `8.3`                                                                        | PHP version to install.                                                   |
| `extensions`      | `dom, gd, iconv, intl, json, mbstring, openssl, pdo, simplexml, xml, fileinfo` | Comma-separated PHP extensions for `shivammathur/setup-php`.            |
| `coverage_driver` | `xdebug`                                                                     | PHP coverage driver (`xdebug` or `pcov`).                                 |
| `config`          | `phpunit.xml`                                                                | Path to PHPUnit XML configuration file.                                   |
| `phpunit_bin`     | `./vendor/bin/phpunit`                                                       | Path to the PHPUnit executable.                                           |
| `output_dir`      | `reports/coverage`                                                           | Directory where PHPUnit writes the HTML coverage report.                  |
| `artifact_name`   | `phpunit-coverage`                                                           | Artefact name to upload when `upload_artifact` is `true`.                 |
| `upload_artifact` | `true`                                                                       | Whether to upload `output_dir` as a workflow artefact.                    |
| `retention_days`  | `1`                                                                          | Artefact retention period in days.                                        |
| `install_deps`    | `true`                                                                       | Whether to cache and run `composer install` before running PHPUnit.       |
| `composer_args`   | `--prefer-dist --no-progress --no-interaction`                               | Arguments passed to `composer install` when `install_deps` is `true`.     |
| `args`            | `""`                                                                         | Optional extra CLI arguments passed to PHPUnit.                           |
| `docs_dir`        | `docs`                                                                       | Directory containing `zensical.toml` for theme metadata.                  |
| `apply_theme`     | `true`                                                                       | Apply the shared Omnia Docs coverage header, dark mode, and CSS.          |
| `has_api`         | `true`                                                                       | Include an API link in the coverage top navigation bar.                   |

## Outputs

| Output          | Description                                             |
|:----------------|:--------------------------------------------------------|
| `artifact_name` | Name of the uploaded PHPUnit coverage artefact.         |
| `output_dir`    | Path to the generated PHPUnit HTML coverage report.     |
