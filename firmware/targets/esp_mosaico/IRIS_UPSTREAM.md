# ESP-Mosaico Iris dependencies

[esp-mosaico-utils](https://github.com/esp-mosaico/esp-mosaico-utils) supplies two independently pinned inputs.

| Input | Revision | Role |
| --- | --- | --- |
| `vendor/esp-mosaico-utils` submodule | `be151ae047014e79a9c7ae0092dd203844499003` | Application recovery and boot selection, Vibe Mode 0.2.1 reference images and fonts |
| `build-mosaico-ideas-utils` | `f58f4f9e5363f908b17a8e1ea8fdf4dd77561ef1` | ESP-Iris runtime, S31 warm restart support, firmware validator, Ideas schema, display generator and archive tools |

The S31 build uses the [ESP-Iris restart hook](https://github.com/esp-mosaico/esp-mosaico-utils/blob/f58f4f9e5363f908b17a8e1ea8fdf4dd77561ef1/ESP-Iris/components/esp_iris/src/esp_iris_restart_s31.c) from the Ideas checkout. The component adapts the SDK's S31 restart translation unit at configure time. For an Iris-initiated self-reset it releases the peer core and requests a ROM digital reset after SDK shutdown, cache writeback and clock restoration. Other callers and peer-core resets retain the SDK behavior. The standard firmware does not include ESP-Iris.

The Iris application uses [ESP-IDF 7b9cc1ac](https://github.com/espressif/esp-idf/tree/7b9cc1ac79f865983f59bb8ff3ff43eb74ff1dbe) with its pinned submodules and `dependencies.iris.lock`. The adapter and host tools must agree on the `esp-mosaico/v2` product contract, Recovery ABI 2 and layout version 5. The host schema requires a software category ID. Changing the publishing tools does not replace the device runtime.

The Iris native flash manifests reference the bootloader and recovery images checked against `esp-mosaico-vibe-mode/firmware/vibe-mode/prebuilt/recovery/manifest.json`. Native flashing can overwrite the base system. An application update uses only the verified partition table and `main_app` at `0x210000`. The minimum compatible recovery version is 0.2.0. The application owns USB through ESP-Iris, reports health after display and BLE startup and leaves firmware installation to Vibe Mode.

The default ESP-IDF v6.1 build uses the original QuotaFrame partition table, bootloader, USB HS Console and BLE OTA. Its full image excludes Vibe Mode. The two applications have distinct ESP project names. Only the Iris application is accepted for the community archive. Only the standard application is accepted by the regular release assembler.

Keep upstream notices intact. ESP-Iris declares Apache-2.0 in `ESP-Iris/components/esp_iris/LICENSE`. Consult the upstream licensing notices for the remaining subtrees. Noto Sans SC is distributed under the SIL Open Font License 1.1. The project archive includes its notice.

For a pin update, review both product contracts, SDK submodules, recovery image hashes, partition policy, application health handling and host APIs. Repeat [both builds and packaging](README.md#生成社区包), exercise each artifact with its intended validator and record device acceptance separately.
