# Phase 3 Thai person-name release v1.0.0

**Status: Phase 3 closed (2026-12-18).**

The versioned bundle contains the frozen selective feed-forward OpenVINO INT8 graph and weights with the original tokenizer. The archive SHA-256 is `8980a3b02f779629bb072c5a9255c654f65971c39e3d66bf72ecc2e8177059c5`. The [bundle manifest](../../.team/releases/thai-name-openvino-int8-1.0.0/manifest.json) and the archive's `SHA256SUMS` record the individual checksums.

| File | SHA-256 |
| --- | --- |
| `teacher-int8.xml` | `37d1bab5cbf338938e6d8c41d1285674ca3c066fefe60f5ed39e8528d534a2af` |
| `teacher-int8.bin` | `43bc3f53b1c2043d33ebd1d37c2db241588dcc73e67355807830e61eb56acbe8` |
| `tokenizer.json` | `3ea251a6f9de46ffefc765003d09fc8985f0a08d6ae07748b0e41383db843bae` |

## Clean CPU Docker verification

Built `veri:person-name-int8-1.0.0` from a clean clone at `b6c1f619efd5bafc15ee18c1fc1925f7bb2a76ff` using the extracted, verified bundle as the named model context. The image ID is `sha256:325028156e35bd0b57fe001c507776595ab7ed1814fb3cf1aeb27d0da852051c`. On the local Docker environment with 2 CPUs available to the container, startup and `/healthz` passed. HTTP smoke tests verified `strict_pdpa` masking with the expected span and mask map, and `monitor` reporting `LOG_ONLY` with the original text intact. [Verification record](../../.team/releases/thai-name-openvino-int8-1.0.0/verification.json)

To build from the pinned source, set `$releaseBundle` to the ZIP path, then run these commands in a clean checkout.

```powershell
git switch --detach b6c1f619efd5bafc15ee18c1fc1925f7bb2a76ff
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $releaseBundle).Hash -ine '8980a3b02f779629bb072c5a9255c654f65971c39e3d66bf72ecc2e8177059c5') { throw 'Model bundle checksum mismatch' }
$modelContext = Join-Path ([System.IO.Path]::GetTempPath()) ("veri-person-name-1.0.0-" + [guid]::NewGuid())
Expand-Archive -LiteralPath $releaseBundle -DestinationPath $modelContext
docker build --target person-name --build-context "person_name_model=$modelContext" -t veri:person-name-int8-1.0.0 .
```

## Accepted p95 exception

The Phase 2 CPU Docker benchmark measured **52.28 ms** and **54.56 ms** p95 on short passages, and **433.05 ms** p95 on a 1,948-character passage. All exceeded the original **<25 ms** target. The project user accepted those specific readings for that benchmark. The release verification covered build, startup, and HTTP behavior. Training is on hold. [Phase 2 closure](thai-person-name-pilot.md#phase-2-closure)

## Publication and closure

The v1.0.0 archive and checksum sidecar are available on GitHub Releases. A disposable Python Docker container downloaded the public assets into an empty directory with no mounted files or GitHub credentials. The archive SHA-256 and all three file checksums matched the pinned manifest. Training remains on hold. [GitHub release](https://github.com/kantapong-lab/veri/releases/tag/v1.0.0) · [Download bundle](https://github.com/kantapong-lab/veri/releases/download/v1.0.0/veri-thai-name-openvino-int8-1.0.0.zip) · [Checksum sidecar](https://github.com/kantapong-lab/veri/releases/download/v1.0.0/veri-thai-name-openvino-int8-1.0.0.zip.sha256)
