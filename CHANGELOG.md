# Changelog

**Repository:** `dpn-file-scan-service`  
**Description:** `Tracks all notable changes, version history, and roadmap toward 1.0.0 following Semantic Versioning.`

<!-- SPDX-License-Identifier: OGL-UK-3.0 -->

--- 

All notable changes to this repository will be documented in this file.

This project follows **Semantic Versioning (SemVer)** ([semver.org](https://semver.org/)), using the format:

`[MAJOR].[MINOR].[PATCH]`
- **MAJOR** (`X.0.0`) – Incompatible API/feature changes that break backward compatibility.
- **MINOR** (`0.X.0`) – Backward-compatible new features, enhancements, or functionality changes.
- **PATCH** (`0.0.X`) – Backward-compatible bug fixes, security updates, or minor corrections.
- **Pre-release versions** – Use suffixes such as `-alpha`, `-beta`, `-rc.1` (e.g., `2.1.0-beta.1`).
- **Build metadata** – If needed, use `+build` (e.g., `2.1.0+20260314`).

---

## How to Update This Changelog

1. When making changes, update this file under the **Unreleased** section.
2. Before a new release, move changes from **Unreleased** to a new dated section with a version number.
3. Follow **Semantic Versioning** rules to categorise changes correctly.
4. If pre-release versions are used, clearly mark them as `-alpha`, `-beta`, or `-rc.X`.

---

## Release 2.1.2 - December 2026

### Added
- GitHub Actions: added `IMAGE_REGISTRY` (`ghcr.io/energy-dsi`) to the Azure environment configs
- Azure file scan values: OTEL OAuth settings (`otelOauthEnabled`, client ID, token endpoint and client secret from Key Vault `KC-SERVICE-CLIENT-SECRET`)

### Fixed
- Azure file scan values: the truststore password is now read from the Key Vault secret `UNIVERSAL-DPN-CERT-PASSWORD` (previously `TRUSTSTORE-PASSWORD`)
- File scan CD workflow passes the extra Helm arguments (`EXTRA_ARGS`) through to the deployment

### Removed
- None

## Release 2.1.1 - November 2026

### Added

- None

### Fixed

- AWS: Config file hot fix for the File Scan Service AWS deployment - updated the AWS CD and prerequisites workflows, and added a service account, secret provider class and deployment settings with value files
- fixed container log structure 

### Removed

- None

---

## Release 2.1.0 - October 2026

### Added

- Added Keycloak oAuth based authentication for connecting to OTEL.

### Fixed

- None

### Removed

- None

---

## Release 2.0.0 - September 2026

### Added

- Added multi-cloud support with a new AWS S3 provider and GCP provider scaffolding, selectable via `CLOUD_PROVIDER_TYPE` at startup.
- Migrated OTEL export from insecure gRPC to HTTPS, with PEM/PKCS#12/JKS truststore support and configurable truststore path/password.

### Fixed

- Moved to wheel-based packaging and deployment for the Docker image.
- Fixed and improved unit test coverage across cloud provider and processing modules.
- Updated Helm charts across all environments for OTEL, truststore, and OAuth configuration.

### Removed

- None

---

## Release 1.0.0 - July 2026

- Azure native file scan service using Azure Defender For Storage
- Azure Service Bus Topic and Subscription listener, continuous message polling, PEEK_LOCK message processing and message completion after successful processing.
- Azure Blob Storage authentication using Azure Service Principal, source blob download, destination blob upload, blob copy operation, blob deletion.
- Automated parsing of Microsoft Defender Malware Scan events, processing for clean files, processing for malicious files, structured event logging.
- Distributed tracing, metrics collection, structured logging.
- Span creation for Message parsing, Blob copy, Blob deletion, Message processing, Clean file processing, Malicious file processing.

---

## Maintained by the National Energy System Operator (NESO)

Copyright 2026 NESO.  This work is licensed under the Open Government Licence 3.0 (OGL). This work has been developed by NESO using content licensed by the Department for Business and Trade (UK) under the OGL.   
 
Licensed under the Open Government Licence v3.0.

For full licensing terms, [OGL_LICENSE.md](./OGL_LICENSE.md)

