# Bundled Font Catalog

The local Studio service exposes this catalog through `GET /v1/templates` as the `fonts` array. Font identifiers are validated by the service; generation does not search host fonts or silently substitute an unavailable asset. Generated text reports include the selected identifier, family and license.

| ID | Family/style | License | Source and use |
| --- | --- | --- | --- |
| `aileron_regular` | Aileron Regular | CC0 1.0 | Pillow 13.0.0 bundled subset. Kept as the backwards-compatible default for existing recipes. The supported printable character set remains ASCII letters, digits, spaces, period, underscore and hyphen. |
| `ibm_plex_sans_regular` | IBM Plex Sans Regular, weight 400 | SIL Open Font License 1.1 | Bundled variable font, width axis 100. |
| `ibm_plex_sans_medium` | IBM Plex Sans Medium, weight 500 | SIL Open Font License 1.1 | Bundled variable font, width axis 100. |
| `ibm_plex_sans_semibold` | IBM Plex Sans SemiBold, weight 600 | SIL Open Font License 1.1 | Bundled variable font, width axis 100. |
| `ibm_plex_sans_bold` | IBM Plex Sans Bold, weight 700 | SIL Open Font License 1.1 | Bundled variable font, width axis 100. |

IBM Plex Sans is shipped unmodified from Google Fonts commit [`8409f033cd7dee08914990602f0df5f5e70e0c14`](https://github.com/google/fonts/tree/8409f033cd7dee08914990602f0df5f5e70e0c14/ofl/ibmplexsans). The bundled asset is `studio-service/meshory/fonts/IBMPlexSans-Variable.ttf` (SHA-256 `3b031aa4216174205bd8471f88a49b91f093169e9e87bd5262242bc5967fe2e3`) and its license copy is `studio-service/meshory/fonts/IBM-Plex-Sans-OFL.txt`. The upstream family metadata and license are in the [Google Fonts IBM Plex Sans directory](https://github.com/google/fonts/tree/main/ofl/ibmplexsans).

The font engine selects explicit variable-font weights and renders bounded masks. It feeds the existing closed relief and Boolean pipelines for T28, X01, X02, X03, X04, X05 and X09. X03 exposes font choice in the UI and records provenance in the result; other applicable text controls use the same selector. The UI lists licenses beside each choice. The renderer does not yet provide arbitrary Unicode or vector-outline editing; unsupported characters are rejected instead of silently replaced.

## Validation

- Service tests verify catalog metadata, exact supported weights, distinct regular/bold masks, unknown-ID rejection and API exposure without local paths.
- X01 image text and X02/X05 raised and recessed overlays verify selected IBM Plex Sans identifiers and license metadata.
- X03 generation verifies selected IBM Plex SemiBold provenance, dimensions and closed mesh topology.
- X04 3MF generation verifies IBM Plex Bold provenance and its existing separate facet-material output.
- X09 plaque generation verifies selected IBM Plex Sans SemiBold ID, family and license in its fit report.
- Existing Aileron generation tests continue to cover the default font and compatibility behavior.

No real font provider, cloud API, GPU inference or physical print is involved in this capability.
