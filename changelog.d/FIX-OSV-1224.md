### Security

- The advisory gate `make osv` passes again after new advisories in build and test tools, none of
  which ships: the Node development tools override axios to 1.22.0 (GHSA-26pv-57r2-4g6r,
  GHSA-6746-99mh-37fc) and take es-toolkit 1.54.0 (GHSA-mc5p-3gj7-h877), and the Grafana panel
  plugin overrides parse5 to 8.1.1 (GHSA-wp8c-jm64-5g84) and takes postcss-selector-parser 7.2.1
  (GHSA-67xj-gfww-g738). wcmatch GHSA-5fhc-4v76-7q52 is accepted until 2027-02-28, because
  Semgrep cannot use the fixed release and none of its path patterns here reaches the slow match.
