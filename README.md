# Call.Prefix

Call.Prefix is a small offline app for Quansheng radios. Enter a callsign prefix to see the country, territory, or organization associated with its ITU allocation. The app does not transmit or change radio settings.

**Works with:** Quansheng **UV-K1** and **UV-K5 V3** running [F4HWN Fusion v7.0.0](https://github.com/armel/uv-k1-k5v3-firmware-custom/releases/tag/v7.0.0). The `.app` is not a firmware image. Factory firmware and the v7 Service edition do not support this overlay; other releases have not been verified.

## Install

1. Download **[Call.Prefix-install.zip](https://github.com/superogira/call-prefix/releases/latest/download/Call.Prefix-install.zip)** from [GitHub Releases](https://github.com/superogira/call-prefix/releases) and extract `Call.Prefix.app`. The release also includes a source ZIP and SHA-256 checksums.
2. With the radio running Fusion in normal mode, connect it to [UV Studio](https://armel.github.io/uvstudio/) in a desktop browser that supports Web Serial, such as Chrome or Edge.
3. Choose **Apps → Community → Install a .app**, select `Call.Prefix.app`, and install it in a free slot. If Fusion and its matching firmware assets are already installed, there is no need to reflash.
4. On the radio, press **F**, then **7**. Select **Call.Prefix**, then press **MENU**. The app screen is titled **CALLSIGN PREFIX**.

## Use

| Key | Action |
| --- | --- |
| **Tap `2`–`9`** | Cycle the letters on that key, then its digit: `2` cycles `A → B → C → 2`. Pause about 0.8 seconds or tap a different key to advance. |
| **Hold `2`–`9`** | Enter that digit directly after about 0.4 seconds. Tap `0` or `1` directly. The third slot accepts only letters. |
| **Arrows** | Change the selected character. Hold to repeat. |
| **MENU** | Move to the next slot immediately. From the third slot, return to the first. |
| **`*`** | Erase from the selected slot onward. If it is empty, erase the previous character. |
| **EXIT** | Return to the Apps menu. |

Try **`HS` → Thailand**: tap `4` twice, then `7` four times. For **`E2` → Thailand**, tap `3` twice, then hold `2` or tap it four times. Results update as you type. Long names are shown in two bold lines.

Enter **one to three series characters**, not a full callsign. If a prefix is shared, the app shows **Add another char**: `3D` can be Eswatini or Fiji; `3DA` and `3DN` distinguish them. **Not allocated** means no match in the included ITU table.

## Data and limitations

The app includes 308 allocation ranges from [ITU Radio Regulations 2024, Appendix 42](https://www.itu.int/pub/R-REG-RR-2024), cross-checked against [ITU GLAD](https://www.itu.int/gladapp/Allocation/CallSigns) on 18 December 2026. See [data sources](data/SOURCES.txt) and the [audit of the original table](data/AUDIT.txt).

An ITU allocation is not a station's physical location, a licence check, or a DXCC result. The app does not interpret on-air exceptions such as `3D2`, portable suffixes, or full callsigns.

## Build from source

Install GNU Make 4.3+, Python 3, `arm-none-eabi-gcc` and ARM binutils. A host C compiler is needed for tests.

```sh
make
make test
```

The output is `build/Call.Prefix.app`. This builds only the overlay, using the bundled [F4HWN v7.0.0 overlay SDK](https://github.com/armel/uv-k1-k5v3-firmware-custom/wiki/Writing-an-overlay-app). The test suite checks every supported prefix, simulates keypad and display behavior, and verifies the app header and CRCs. The current build has passed these checks but has not yet been tested on a physical radio.

## License

The app code and scripts are [Apache-2.0](LICENSE). The bundled F4HWN SDK retains its [license](sdk/LICENSE) and [notice](sdk/NOTICE). ITU allocation facts and names are attributed separately in [data/SOURCES.txt](data/SOURCES.txt); the software license does not cover ITU publications. This is an independent project and is not affiliated with Quansheng, F4HWN, or the ITU.
