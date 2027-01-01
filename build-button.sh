#!/bin/sh
set -eu
cd "$(dirname "$0")"
make -C src/telink -f tools.mk sdk toolchain
echo '77ca35173fc9d6c4fc8a6f6a97bd601d66c7a607a5c89e3012c138736ae0c049  telink_tools/downloads/V3.7.2.0.zip' | sha256sum -c -
make -C src/telink -j3 ../../build/telink/bin/tlc_switch.bin \
  DEVICE_TYPE=end_device NVM_MIGRATIONS_VERSION=1 VERSION_STR=1.1.3-led50-01 \
  FILE_VERSION=0x11033001 IMAGE_TYPE=45637 OTA_IMAGE_TYPE=45637 OTA_MANUFACTURER_ID=4417 \
  'CONFIG_STR=sj7jbgks;TS0043-MB;SD2u;ID4;SC2u;IC4;SC3u;ID7;BTB5;M;'
out=build/telink/bin/TS0043-MB-1.1.3-led50-01.zigbee
python3 src/telink/make_ota.py create-ota --manufacturer-id 4417 --image-type 45637 build/telink/bin/tlc_switch.bin "$out"
python3 verify-button.py "$out"
if [ -f "ota/$(basename "$out")" ]; then
    cmp "$out" "ota/$(basename "$out")"
    echo "Rebuild matches the published image."
fi
