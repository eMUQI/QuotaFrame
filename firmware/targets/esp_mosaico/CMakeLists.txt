cmake_minimum_required(VERSION 3.16)

option(QUOTAFRAME_MOSAICO_IRIS "Build the Vibe Mode managed application" OFF)
set(MOSAICO_UTILS_ROOT "${CMAKE_CURRENT_LIST_DIR}/vendor/esp-mosaico-utils")

set(EXTRA_COMPONENT_DIRS
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_json"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/esp-mosaico-bsp"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usb_hs_console"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_core"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_fonts"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_panel_state"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_protocol"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_ble"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/usage_ota"
    "${CMAKE_CURRENT_LIST_DIR}/../../components/esp_desktop_buddy_folder_push")

if(QUOTAFRAME_MOSAICO_IRIS)
    set(MOSAICO_VIBE_ROOT "${MOSAICO_UTILS_ROOT}/esp-mosaico-vibe-mode")
    # The retained recovery bundle predates Iris's S31 digital reset for PSRAM XIP.
    set(MOSAICO_IDEAS_UTILS_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../build-mosaico-ideas-utils"
        CACHE PATH "Pinned ESP-Iris runtime and Ideas tools checkout")
    set(MOSAICO_IRIS_COMPONENT "${MOSAICO_IDEAS_UTILS_ROOT}/ESP-Iris/components/esp_iris")
    if(NOT EXISTS "${MOSAICO_IRIS_COMPONENT}/cmake/s31_restart.cmake")
        message(FATAL_ERROR "Iris requires the pinned ESP-Mosaico Ideas checkout with S31 restart support")
    endif()
    set(ESP_IRIS_BUILD_PROFILE "usb" CACHE STRING "Iris dependency profile")
    list(APPEND EXTRA_COMPONENT_DIRS
        "${MOSAICO_IRIS_COMPONENT}"
        "${MOSAICO_VIBE_ROOT}/components/esp_mosaico_boot"
        "${MOSAICO_VIBE_ROOT}/components/esp_mosaico_app_recovery")
    list(APPEND SDKCONFIG_DEFAULTS "${CMAKE_CURRENT_LIST_DIR}/sdkconfig.defaults"
        "${MOSAICO_VIBE_ROOT}/components/esp_mosaico_app_recovery/sdkconfig.defaults"
        "${CMAKE_CURRENT_LIST_DIR}/sdkconfig.iris.defaults")
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
if(QUOTAFRAME_MOSAICO_IRIS)
    idf_build_set_property(DEPENDENCIES_LOCK "${CMAKE_CURRENT_LIST_DIR}/dependencies.iris.lock")
    # A distinct ESP application name also rejects Iris payloads on older BLE OTA receivers.
    project(mosaico_usage_panel_iris)
else()
    project(mosaico_usage_panel)
    if(CONFIG_MOSAICO_VIBE_MANAGED OR NOT CONFIG_PARTITION_TABLE_CUSTOM_FILENAME STREQUAL "partitions.csv"
       OR NOT CONFIG_ESP_DESKTOP_BUDDY_FOLDER_PUSH_MAX_TRANSFER_BYTES EQUAL 7340544)
        message(FATAL_ERROR "Use a separate sdkconfig for the standard 7 MiB QuotaFrame layout")
    endif()
    return()
endif()

if(CMAKE_CXX_COMPILER_VERSION VERSION_GREATER_EQUAL "16")
    # ESP-DL uses anonymous C++ types with default member initializers.
    idf_component_get_property(esp_dl_lib espressif__esp-dl COMPONENT_LIB)
    target_compile_options(${esp_dl_lib} PRIVATE
        "$<$<COMPILE_LANGUAGE:CXX>:-Wno-error=non-c-typedef-for-linkage>")
endif()

if(NOT CONFIG_MOSAICO_VIBE_MANAGED OR NOT CONFIG_ESP_IRIS_ENABLE OR
   NOT CONFIG_ESP_IRIS_TRANSPORT_USB OR CONFIG_ESP_IRIS_OTA OR CONFIG_ESP_IRIS_SYSTEM_UPDATE OR
   CONFIG_USB_HS_CONSOLE_USB_CDC_AUTO_INIT OR CONFIG_ESP_MOSAICO_APP_AUTO_ACCEPT)
    message(FATAL_ERROR "Iris requires its USB transport and application-driven health confirmation")
endif()

if(NOT CONFIG_PARTITION_TABLE_CUSTOM_FILENAME STREQUAL "partitions.iris.csv" OR
   NOT CONFIG_ESPTOOLPY_FLASHMODE_QIO OR
   NOT CONFIG_ESP_DESKTOP_BUDDY_FOLDER_PUSH_MAX_TRANSFER_BYTES EQUAL 7275008)
    message(FATAL_ERROR "Use a separate sdkconfig for the Iris layout and retained bootloader")
endif()

# The reviewed bootloader and Vibe Mode share a product ABI and QIO Flash mode.
set(MOSAICO_PREBUILT "${MOSAICO_UTILS_ROOT}/esp-mosaico-vibe-mode/firmware/vibe-mode/prebuilt/recovery")
file(READ "${MOSAICO_PREBUILT}/manifest.json" MOSAICO_BASE_MANIFEST)
foreach(image bootloader recovery)
    string(JSON image_file GET "${MOSAICO_BASE_MANIFEST}" images ${image} file)
    string(JSON expected_hash GET "${MOSAICO_BASE_MANIFEST}" images ${image} sha256)
    file(SHA256 "${MOSAICO_PREBUILT}/${image_file}" actual_hash)
    if(NOT actual_hash STREQUAL expected_hash)
        message(FATAL_ERROR "Official Mosaico ${image} hash mismatch")
    endif()
endforeach()
# Replace the generated loader in every native flash manifest with the reviewed one.
foreach(flash_target flash bootloader-flash)
    foreach(property FLASH_FILE FLASH_ENTRY IMAGES)
        get_property(images TARGET ${flash_target} PROPERTY ${property})
        if(property STREQUAL "FLASH_ENTRY")
            list(FILTER images EXCLUDE REGEX "^\"bootloader\"")
        elseif(property STREQUAL "FLASH_FILE")
            list(FILTER images EXCLUDE REGEX "^\"0x2000\"")
        else()
            list(FILTER images EXCLUDE REGEX "^0x2000 ")
        endif()
        set_property(TARGET ${flash_target} PROPERTY ${property} "${images}")
    endforeach()
    esptool_py_flash_target_image(${flash_target} bootloader "0x2000" "${MOSAICO_PREBUILT}/bootloader.bin")
endforeach()
set(MOSAICO_VIBE_IMAGE "${MOSAICO_PREBUILT}/vibe-mode.bin")
esptool_py_flash_target_image(flash vibe-mode "0x20000" "${MOSAICO_VIBE_IMAGE}")
