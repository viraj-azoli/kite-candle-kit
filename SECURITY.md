# Security and privacy

Use [GitHub private vulnerability reporting](https://github.com/viraj-azoli/kite-candle-kit/security/advisories/new) for suspected vulnerabilities or accidental disclosures. Include the affected version and a small reproduction using invented data. If a credential was exposed, revoke it at the provider before reporting. Do not send its value.

Use public issues only for ordinary bugs and feature requests. Remove names, local paths, account identifiers, credentials, order details and real market data from reports. Reproduce problems with [the synthetic CSV](https://github.com/viraj-azoli/kite-candle-kit/blob/main/examples/minutes.csv) when possible.

The library runs locally. It reads rows you supply and the CLI writes aggregate prices, volumes and timestamps to standard output. Protect that output like the input. Review logs before sharing them.

Security fixes target the latest release. Each release should be built from a clean checkout and verified before upload. See [release checks](CONTRIBUTING.md#release-checks).
