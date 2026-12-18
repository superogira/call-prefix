PROJECT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VPATH := $(PROJECT)
BUILD ?= build
PYTHON ?= python3
CROSS ?= arm-none-eabi-
HOST_CC ?= cc
VERSION := 1.1.4
APP_NAME := Call.Prefix
APP := $(BUILD)/$(APP_NAME).app
SDK := $(PROJECT)/sdk
SOURCE := $(PROJECT)/src
CFILES := $(SOURCE)/main.c $(SOURCE)/lookup.c
CFLAGS_ARM := -mcpu=cortex-m0plus -mthumb -Os -std=c11 -ffreestanding \
             -fno-builtin -fno-common -ffunction-sections -fdata-sections \
             -Wall -Wextra -Werror
LDFLAGS_ARM := -nostdlib -nostartfiles -T $(SOURCE)/app.ld \
              -Wl,--gc-sections,--build-id=none,--no-warn-rwx-segments

.PHONY: all test
all: $(APP)

$(BUILD)/ranges.inc $(BUILD)/labels.bin &: data/allocations.tsv scripts/gen_db.py
	$(PYTHON) -I $(PROJECT)/scripts/gen_db.py $< $(BUILD)

$(BUILD)/Callsign.elf: $(CFILES) src/lookup.h src/app.ld sdk/app_api.h $(BUILD)/ranges.inc Makefile
	$(CROSS)gcc $(CFLAGS_ARM) -fstack-usage -I$(SDK) -I$(BUILD) $(LDFLAGS_ARM) \
	    -Wl,-Map=$(BUILD)/Callsign.map $(CFILES) -lgcc -o $@

$(BUILD)/Callsign.bin: $(BUILD)/Callsign.elf
	$(CROSS)objcopy -O binary $< $@

$(APP): $(BUILD)/Callsign.bin $(BUILD)/labels.bin sdk/pack_app.py sdk/app_api.h sdk/app_overlay.h Makefile
	$(PYTHON) -I $(SDK)/pack_app.py $< $@ --name $(APP_NAME) --ver $(VERSION) \
	    --api-min 2 --vma 0x20000280 --assets $(BUILD)/labels.bin

$(BUILD)/test_lookup.so: src/lookup.c src/lookup.h $(BUILD)/ranges.inc
	$(HOST_CC) -O2 -std=c11 -Wall -Wextra -Werror -I$(BUILD) -shared -fPIC $< -o $@

$(BUILD)/host/app_api.h: sdk/app_api.h tests/host_sdk.py
	$(PYTHON) -I $(PROJECT)/tests/host_sdk.py $< $@

$(BUILD)/test_ui: tests/test_ui.c $(CFILES) src/lookup.h $(BUILD)/host/app_api.h $(BUILD)/ranges.inc
	$(HOST_CC) -O2 -std=c11 -Wall -Wextra -Werror -I$(BUILD)/host -I$(BUILD) $(CFILES) $< -o $@

test: $(APP) $(BUILD)/test_lookup.so $(BUILD)/test_ui
	$(PYTHON) -I $(PROJECT)/tests/test_lookup.py $(PROJECT)/data/allocations.tsv \
	    $(BUILD)/test_lookup.so $(BUILD)/labels.bin
	$(BUILD)/test_ui $(BUILD)/labels.bin
	$(PYTHON) -I $(PROJECT)/tests/check_app.py $(APP) $(BUILD)/Callsign.bin $(BUILD)/labels.bin
	$(CROSS)size -A $(BUILD)/Callsign.elf
